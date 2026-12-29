#!/usr/bin/env python3
"""Read a project's session transcripts and print numbers: what its sessions spent and wrote.

The rule it serves is `schema.md § 11 → A token item is held until its after figure is read`: one
command and one definition give the figure an item is filed on and the figure read after it lands.

⛔ **It prints numbers and nothing a transcript says.** A transcript holds prompts, replies,
commands, paths and tool results. What leaves here is counts, sizes, times the caller stated,
session identifiers, harness versions, effort levels, and the names of the tools, models and agents
the harness, its vendor and this toolkit publish; any other name is counted under `other`. A
transcript that could not be read is named by its identifier with one of the fixed reasons in
`REASONS`, and an exception prints its type's name alone.

⛔ **It counts requests, never records.** The harness writes one request as several assistant
records, each repeating the same usage, so requests are grouped by the message's id.

⛔ **An unread transcript is never a small one**: it is listed, and no figure counts it.

What a figure is read over:
    a session   a main transcript of the root, or of a directory under it, whose first request is
                stamped from `since` up to `until`. One begun earlier with a request in the range is
                counted and gives no figure
    a step      a request that calls a tool. It carries text where any of its text parts says
                anything; the reply that ends a turn calls no tool, so it is no step
    a hand read a call that opens this toolkit's own text: a file read, or a shell reader such as
                `cat`, naming a role's file, its references or a part of the surface under a
                directory named `mjolnir`. A copy inside a work tree is the text under work and is
                not counted, nor is a write. Alone is a hand read whose request made no other
                call, so the whole window was sent again for it
    a role run  a role of this toolkit entered, by the session or typed by the person
    a single    a request that makes exactly one tool call. Its share is over every request, the
                replies that end a turn included
    a lone read a single whose call only reads, straight after another such request. Its share is
                of the window tokens every request was sent with. ⚠️ An upper bound on what
                reading together would save: some of them need the answer before them, and no
                transcript says which. A shell command reads only where every part of it is in the
                lists below, so one of a kind they do not name is counted as writing
    a skill     in force from the request after the one that entered it by a call, or from the first
                request after the person typed it, until the next skill of this toolkit is entered
                or the session ends. The request making the call counts under the skill before it.
                Two entered in one request are two runs, and the last is in force. A call that was
                refused enters nothing, and another plugin's skill or a compaction changes nothing.
                Requests before any skill are under `none`, and a skill this plugin does not ship is
                under `other`. ⚠️ The last skill of a session also collects what is talked about
                after it, so each row says how much came after a later prompt of the person's
                A subagent's requests are under the skill it entered itself, and before it enters
                one under the skill in force at the call that started it, which the harness names
                beside the transcript. One whose call is in no transcript that was read is under
                `not_linked`. `runs` counts the skills a session entered, `runs_in_agents` those a
                subagent entered itself, and `agent_runs` the subagents with a request under the
                skill. `window_tokens_with_agents` is the session's and its agents' together
    a question  one of the questions an answered `AskUserQuestion` call put. ⚠️ A lower bound: a
                question written in a reply is not seen
    a copy      a session whose first request another transcript already holds, as a branched
                session is written. Its own new requests count; it gives no per-session figure

    a subagent  a transcript of a subagent one of those sessions dispatched, a workflow's
                included. `subagents` alone counts its requests, by the agent's type and the model,
                each request once however many files hold it. The type is the one the harness wrote
                beside the transcript: an agent this toolkit or the harness ships is named, any
                other is under `other`, and one with no type there is under `unread`. ⚠️ Its window
                tokens divided by the issues landed in the range, counted at the tracker, are what
                a range is compared on: this command reads no tracker

What `openings` counts, one reply for each turn of a session that entered a role:
    a turn      from a prompt the person typed or a background task's notification to the next one
    a reply     the last request of the turn that carries text, by its own text
    its start   the latest before the reply of a typed prompt, a notification and a compaction, one
                inside the turn included
    a header    the reply's first line, its markup taken off, is the first line name of the table a
                reply opens with (`schema.md § 8`) and a colon
    a group     `restoring_no_issue` where the restoring role is in force and the session held no
                claim then, having taken none or given it up; `side_question` where the person typed it, it is no slash command
                and every call of the turn only reads; `counted` for every other. ⚠️ The second is a
                mechanical stand-in for the rule's own words, applied alike to every range, so two
                ranges are compared on the pooled share of `counted` and never on one against the
                rule

Output tokens are not reported: the count the harness writes on a step is a placeholder.

Usage:
    session_figures.py read --root DIR [--root DIR ...] --since TIME [--until TIME]
                            [--at-least N] [--store DIR]
                                each `--root` a checkout of one project; a time carries its zone
    session_figures.py openings     with the arguments of `read`: how many replies open with the
                                header, by group and by what started the turn
    session_figures.py --self-test

Exit status: 0 every transcript in range was read, 1 there is no figure, no session of the range
having been read, 2 the call was refused, 3 fewer sessions than `--at-least`, 4 the figures leave
out a transcript that was not read, 5 the reading stopped on an error. 3 is answered over 1 and 4,
and wherever a transcript was not read it is listed, a subagent's under its session.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import posixpath
import re
import shlex
import statistics
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NoReturn

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402 -- the path is set above
import entering  # noqa: E402 -- the one walker of a transcript's tool calls
import holder  # noqa: E402
import levels  # noqa: E402 -- the effort words a record may carry
import load  # noqa: E402 -- where the harness keeps a session
import load_the_rules  # noqa: E402
import _read_only_commands as read_only  # noqa: E402 -- the toolkit's and git's commands that write nothing
from _hand_backs import SYNTHETIC  # noqa: E402
import window  # noqa: E402 -- what a request is, and what its window sums

UNOPENED = "it could not be opened"
NOT_TEXT = "it is not UTF-8"
TORN = "a line of it does not parse"
NO_ID = "a request in it carries no identifier"
NO_TIME = "a request in it carries no time"
NO_COUNT = "a request in it carries a usage that is no token count"
NO_SESSION = "the transcript of its session was not read"
REASONS = (UNOPENED, NOT_TEXT, TORN, NO_ID, NO_TIME, NO_COUNT)

SESSION_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
UNNAMED = "(a file whose name is no session identifier)"
# The tools the harness itself ships. ⛔ Named one by one and never by a shape: a call carries the
# name the model wrote, so a private or an invented name can have any shape these have.
TOOLS = frozenset((
    "Agent", "AskUserQuestion", "Bash", "BashOutput", "CronCreate", "CronDelete", "CronList",
    "Edit", "EnterPlanMode", "EnterWorktree", "ExitPlanMode", "ExitWorktree", "Glob", "Grep",
    "KillShell", "LS", "LSP", "ListAgents", "ListMcpResourcesTool", "Monitor", "MultiEdit",
    "NotebookEdit", "NotebookRead", "PowerShell", "Read", "ReadMcpResourceTool", "RemoteTrigger",
    "ReportFindings", "ScheduleWakeup", "SendMessage", "Skill", "SlashCommand",
    "StructuredOutput", "SubagentHandback", "Task", "TaskCreate", "TaskGet", "TaskList",
    "TaskOutput", "TaskStop", "TaskUpdate", "TodoWrite", "ToolSearch", "WebFetch", "WebSearch",
    "Workflow", "Write"))
# The harness's tools that change nothing, and the shell's. ⛔ A list of what reads and never of
# what writes: a command nobody listed is taken as writing, so it can only lower the figure.
READ_TOOLS = frozenset(("Glob", "Grep", "LS", "NotebookRead", "Read", "ToolSearch", "WebFetch",
                        "WebSearch"))
SHELL_READS = frozenset(("cat", "cd", "column", "cut", "date", "diff", "du", "echo", "file", "grep",
                         "head", "jq", "ls", "nl", "printf", "pwd", "rg", "sort", "stat", "tail",
                         "test", "tr", "true", "uniq", "wc", "which"))
# Git's own beside the ones a worker may run, which leave these out because each refreshes the
# index or asks the remote. Neither changes what a reading is counted for.
GIT_ALSO_READS = frozenset(("diff", "ls-remote", "status"))
DISCARDED = ("/dev/null", "1", "2")
MCP = "mcp"
# The plugin's own directory, or one version of it in a harness's plugin cache: a project's own
# skills and its own `config/schema/` stand under neither.
TOOLKIT_TEXT = re.compile(r"/mjolnir/(?:[^/.][^/]*/)?"
                          r"(?:skills/[a-z-]+/(?:references\b|SKILL\.md)|config/schema(?:/|$))")
IN_A_TREE = re.compile(r"/worktrees/")
# A move, or a reader with what it is given, in the order the command makes them.
SHELL_STEP = re.compile(
    r"(?:^|[;&|\n(]|\bdo\b|\bthen\b)\s*(?:cd\s+(?P<to>\"[^\"]*\"|'[^']*'|[^\s;&|)]+)"
    r"|(?P<reader>cat|sed|head|tail|grep|rg|awk|nl|less)\s"
    r"(?P<given>(?:\"[^\"]*\"|'[^']*'|[^;&|\n])*))")
SHELL_OUTPUT = re.compile(r"[0-9]*>{1,2}\s*\S+")
SED_IN_PLACE = re.compile(r"(?:^|\s)(?:-[a-zA-Z]*i|--in-place)")
# The readers handed something to look for or to run before their files, each with the options whose
# value is the next word, and the options that hand it instead. A path looked for is not opened.
TAKES_A_PATTERN: dict[str, tuple[str, ...]] = {
    "awk": ("-F", "-v"), "grep": ("-A", "-B", "-C", "-m"),
    "rg": ("-A", "-B", "-C", "-g", "-m", "-t"), "sed": ()}
GIVES_THE_PATTERN = ("-e", "-f", "--expression", "--file", "--regexp")
TYPED_ROLE = re.compile(r"<command-name>/?mjolnir:([a-z-]+)</command-name>")
SKILLS = HERE.parent / "skills"
PREFIX = "mjolnir:"
RESTORES = "load"
SLASH = "<command-name>"
FENCED = re.compile(r"\s*(?:`{3,}|~{3,})")
TAKES_A_CLAIM = re.compile(r"claim\.py\S*\s+take\b|holder\.py\S*\s+adopt\b")
GIVES_A_CLAIM_UP = re.compile(r"claim\.py\S*\s+release\b|holder\.py\S*\s+hand-over\b")
CLAIMED = re.compile(rf"^(?:claimed `|{re.escape(holder.TOOK_OVER)})", re.M)
GIVEN_UP = re.compile(r"^(?:released\b|handed over:)", re.M)
HOOK_TOLD = "hook_additional_context"
TYPED, NOTIFICATION, COMPACTION = "typed", "notification", "compaction"
STARTS = (TYPED, NOTIFICATION, COMPACTION)
RESTORING, SIDE, COUNTED = "restoring_no_issue", "side_question", "counted"
NO_SKILL = "none"
NOT_LINKED = "not_linked"
ASKS = "AskUserQuestion"
FAMILY = "(?:fable|haiku|opus|sonnet)"
MODEL = re.compile(rf"claude-(?:{FAMILY}(?:-[0-9]+){{1,3}}|[0-9](?:-[0-9])?-{FAMILY}(?:-[0-9]+)?)")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
OTHER = "other"
UNREAD = "unread"
HARNESS_AGENTS = frozenset(("claude", "claude-code-guide", "Explore", "fork", "general-purpose",
                            "Plan", "statusline-setup", "workflow-subagent"))
PLUGIN = "mjolnir:"

READ_ALL, NOTHING, REFUSED, TOO_FEW, SOME_UNREAD, STOPPED = range(6)


class Refused(Exception):
    """The call was refused, in a sentence that repeats nothing it was given."""


@dataclass
class Request:
    """One request, over every record it was written as."""

    id: str
    at: datetime
    window: int
    model: str
    effort: str = UNREAD
    text: bool = False
    # Each call it makes, by the call's identifier, and whether that call only reads.
    calls: dict[str, bool] = field(default_factory=dict)
    disagrees: bool = False
    skill: str = NO_SKILL
    after_prompt: bool = False
    asked: int = 0
    not_answered: int = 0

    @property
    def tool(self) -> bool:
        return bool(self.calls)

    @property
    def single(self) -> bool:
        return len(self.calls) == 1

    @property
    def lone_read(self) -> bool:
        return self.single and all(self.calls.values())


@dataclass
class Run:
    skill: str
    entered: str
    opening: int
    windows: list[int] = field(default_factory=list)

    @property
    def compacted(self) -> bool:
        return any(after < before
                   for before, after in zip([self.opening, *self.windows], self.windows))


@dataclass
class Reply:
    request: str
    started: str
    group: str
    claimed: bool
    said: str


@dataclass
class ToolResult:
    """One tool result's size, and the request that made the call."""

    request: str
    tool: str
    characters: int


@dataclass
class Transcript:
    """What one transcript answers, in numbers, or the fixed reason it answers nothing."""

    session: str
    path: Path
    cwd: str | None = None
    unread: str | None = None
    requests: list[Request] = field(default_factory=list)
    results: list[ToolResult] = field(default_factory=list)
    hand_reads: list[str] = field(default_factory=list)
    alone: list[str] = field(default_factory=list)
    role_runs: list[str] = field(default_factory=list)
    runs: list[Run] = field(default_factory=list)
    versions: set[str] = field(default_factory=set)
    replies: list[Reply] = field(default_factory=list)
    agent: str | None = None
    started_by: str | None = None
    linked: str = NOT_LINKED


# --- one transcript ------------------------------------------------------------


def moment(value: object) -> datetime | None:
    """The time `value` states with its zone, or None where it states none."""
    if not isinstance(value, str):
        return None
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    return at if at.tzinfo is not None else None


def _parts(record: reader.Block) -> list[reader.Block]:
    return reader.as_blocks(reader.as_block(record.get("message")).get("content"))


def tool_name(name: str) -> str:
    """The name a tool's results are counted under: its own only where the harness ships it."""
    if name.startswith("mcp__"):
        return MCP
    return name if name in TOOLS else OTHER


def _placed(word: str, where: str) -> str:
    """A path as the call meant it: from the directory it stood in, unless it says its own root."""
    plain = word.strip("'\"()")
    return plain if plain.startswith("~") else posixpath.normpath(posixpath.join("/", where, plain))


def _files_given(by: str, given: str) -> list[str]:
    """The words a reader opens, out of what it was given: no option, and no pattern or script."""
    try:
        words = shlex.split(given)
    except ValueError:
        words = given.split()
    due, skip = by in TAKES_A_PATTERN, False
    files: list[str] = []
    for word in words:
        if skip:
            skip = False
        elif word.startswith("-"):
            gives = by in TAKES_A_PATTERN and word.startswith(GIVES_THE_PATTERN)
            due = due and not gives
            skip = word in TAKES_A_PATTERN.get(by, ()) or gives and word in GIVES_THE_PATTERN
        elif due:
            due = False
        else:
            files.append(word)
    return files


def _handed_to_readers(command: str, where: str) -> list[str]:
    """Every word a shell command hands to a reader, placed; what it writes to is left out."""
    named: list[str] = []
    for step in SHELL_STEP.finditer(command):
        if step.lastgroup == "to":
            where = _placed(str(step["to"]), where)
            continue
        given = str(step["given"])
        by = str(step["reader"])
        if by != "sed" or SED_IN_PLACE.search(given) is None:
            named += [_placed(word, where)
                      for word in _files_given(by, SHELL_OUTPUT.sub(" ", given))]
    return named


def reads_toolkit_text(name: str, given: dict[str, object], where: str = "") -> bool:
    """Whether one call made in `where` opens this toolkit's own text, outside a work tree.

    ⚠️ Lexical over a shell command: a reader whose path is held in a variable is not seen.
    """
    if name == "Read":
        named = [_placed(str(given.get("file_path") or ""), where)]
    elif name == "Bash":
        named = _handed_to_readers(str(given.get("command") or ""), where)
    else:
        return False
    return any(TOOLKIT_TEXT.search(one) and not IN_A_TREE.search(one) for one in named)


def _typed_role(record: reader.Block) -> str | None:
    if record.get("type") != "user" or record.get("isMeta") is True:
        return None
    said = reader.as_block(record.get("message")).get("content")
    texts = [said] if isinstance(said, str) else [str(one.get("text") or "")
                                                  for one in _parts(record)]
    found = [TYPED_ROLE.search(one) for one in texts]
    return next((one[1] for one in found if one is not None), None)


def header_name() -> str:
    names = load_the_rules.line_names(load_the_rules.POSITION_PART.read_text(encoding="utf-8"))
    if not names:
        raise Refused("the table a reply opens with was not found")
    return names[0]


def shipped_skills(where: Path = SKILLS) -> list[str]:
    return sorted(one.parent.name for one in where.glob("*/SKILL.md"))


def attribute(kept: Sequence[dict[str, object]], requests: dict[str, Request],
              calls: Sequence[entering.Call]) -> list[Run]:
    entered = {call.tool_use_id: str(call.arguments.get("skill") or "").removeprefix(PREFIX)
               for call in calls if call.name == "Skill" and call.error is False
               and str(call.arguments.get("skill") or "").startswith(PREFIX)}
    runs: list[Run] = []
    waiting: list[tuple[str, str]] = []
    seen: set[str] = set()
    typed: list[str] = []
    prompted, before = False, 0
    for pairs in kept:
        record = reader.as_block(reader.as_value(pairs))
        name = _typed_role(record)
        if name is not None:
            typed.append(name)
        elif entering.is_person_prompt(pairs):
            prompted = True
        message = reader.as_block(record.get("message"))
        request = requests.get(str(message.get("id"))) if window.is_request(record) else None
        if request is None:
            continue
        if request.id not in seen:
            seen.add(request.id)
            opened = [*waiting, *((name, request.id) for name in typed)]
            if opened:
                runs += [Run(skill, at, before or request.window) for skill, at in opened]
                prompted = prompted and not typed
            waiting, typed, before = [], [], request.window
            if runs:
                request.skill, request.after_prompt = runs[-1].skill, prompted
                runs[-1].windows.append(request.window)
        for part in _parts(record):
            called = entered.pop(str(part.get("id")), None)
            if called is not None:
                waiting.append((called, request.id))
                prompted = False
    return runs + [Run(skill, at, before) for skill, at in waiting]


def _prompt_text(record: reader.Block) -> str:
    said = reader.as_block(record.get("message")).get("content")
    return said if isinstance(said, str) else " ".join(str(one.get("text") or "")
                                                      for one in _parts(record))


def opens_with_the_header(said: str, name: str) -> bool:
    lines = [line for line in said.splitlines() if line.strip() and not FENCED.match(line)]
    return bool(lines and re.match(rf"[\s>*_`#-]*{re.escape(name)}[*_`]*\s*:", lines[0]))


def _answered_as(call: entering.Call, command: re.Pattern[str], said: re.Pattern[str]) -> bool:
    return call.name == "Bash" and said.search(call.text) is not None \
        and command.search(str(call.arguments.get("command") or "")) is not None


def _took_over(record: reader.Block) -> bool:
    told = reader.as_block(record.get("attachment"))
    said = told.get("content")
    return told.get("type") == HOOK_TOLD and any(
        str(one).startswith(holder.TOOK_OVER)
        for one in (said if isinstance(said, list) else [said]))


def replies_in(kept: Sequence[dict[str, object]], requests: dict[str, Request],
               calls: Sequence[entering.Call]) -> list[Reply]:
    claims = {call.tool_use_id for call in calls
              if _answered_as(call, TAKES_A_CLAIM, CLAIMED)}
    given_up = {call.tool_use_id for call in calls
                if _answered_as(call, GIVES_A_CLAIM_UP, GIVEN_UP)}
    found: list[Reply] = []
    started, typed, claimed, holds = "", False, False, False
    turn: dict[str, str] = {}

    def close() -> None:
        spoken = [one for one, said in turn.items() if said.strip()]
        if not spoken or not started:
            return
        last = spoken[-1]
        if requests[last].skill == RESTORES and not at_hold[last]:
            group = RESTORING
        elif typed and at_start[last] == TYPED and all(
                all(requests[one].calls.values()) for one in turn):
            group = SIDE
        else:
            group = COUNTED
        found.append(Reply(last, at_start[last], group, at_claim[last], turn[last]))

    at_start: dict[str, str] = {}
    at_claim: dict[str, bool] = {}
    at_hold: dict[str, bool] = {}
    for pairs in kept:
        record = reader.as_block(reader.as_value(pairs))
        if record.get("isCompactSummary") is True:
            started = COMPACTION if started else ""
            continue
        prompt = entering.is_person_prompt(pairs)
        if prompt or entering.is_notification(pairs):
            close()
            turn = {}
            started = TYPED if prompt else NOTIFICATION
            typed = prompt and SLASH not in _prompt_text(record)
            continue
        if _took_over(record):
            claimed = holds = True
            continue
        identifier = str(reader.as_block(record.get("message")).get("id"))
        if not window.is_request(record) or identifier not in requests:
            continue
        for part in _parts(record):
            if part.get("type") == "text":
                turn[identifier] = turn.get(identifier, "") + str(part.get("text") or "") + "\n"
            if part.get("id") in claims:
                claimed = holds = True
            elif part.get("id") in given_up:
                holds = False
        turn.setdefault(identifier, "")
        at_start[identifier], at_claim[identifier] = started, claimed
        at_hold[identifier] = holds
    close()
    return found


def _count_questions(requests: dict[str, Request], calls: Sequence[entering.Call],
                     made_in: dict[str, str]) -> None:
    for call in calls:
        request = requests.get(made_in.get(call.tool_use_id, ""))
        if call.name != ASKS or request is None:
            continue
        put = call.arguments.get("questions")
        if call.error is False and isinstance(put, list):
            request.asked += len(reader.as_list(reader.as_value(put)))
        else:
            request.not_answered += 1


def _command_reads(words: list[str]) -> bool:
    """Whether one command of a shell call is one the lists name as writing nothing."""
    name = words[0].rsplit("/", 1)[-1]
    # A substitution runs a command of its own, quoted or not.
    if any("`" in word or "$(" in word for word in words):
        return False
    # `sort` and `git diff` write a file they are handed as an option.
    if any(word.startswith("--output") for word in words):
        return False
    if name == "sort" and any(word.startswith("-") and "o" in word for word in words[1:]):
        return False
    if name == "sed":
        # `w` and `e` in a script write a file and run a command, so a script holding either letter
        # is taken as writing whatever it means there.
        script = next((word for word in words[1:] if not word.startswith("-")), "")
        options = {word for word in words[1:] if word.startswith("-")}
        return "-n" in options and options <= {"-n", "-E", "-r"} and not set("wWe") & set(script)
    if name == "git":
        rest = words[3:] if words[1:2] == ["-C"] else words[1:]
        return bool(rest) and (rest[0] in GIT_ALSO_READS or read_only.git_reason(rest) is None)
    if name in read_only.INTERPRETERS and len(words) > 1:
        script, rest = words[1].rsplit("/", 1)[-1], words[2:]
        if script == "surface.py":
            return True
        return read_only.script_reason(script, rest) is None
    return name in SHELL_READS


def shell_reads(command: str) -> bool:
    """Whether every part of a shell command only reads, and it redirects into no file."""
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:
        return False
    parts: list[list[str]] = [[]]
    at = 0
    while at < len(words):
        word = words[at]
        if word and not word.strip(";|&"):
            parts.append([])
        elif word in (">", ">>", ">&", "&>"):
            if words[at + 1:at + 2] not in [[each] for each in DISCARDED]:
                return False
            at += 1
        elif word and not word.strip("();<>|&"):
            return False
        else:
            parts[-1].append(word)
        at += 1
    commands = [part for part in parts if part]
    return bool(commands) and all(_command_reads(part) for part in commands)


def _reads(part: reader.Block) -> bool:
    """Whether a tool call changes nothing, by the lists above."""
    name = part.get("name")
    if name == "Bash":
        command = reader.as_block(part.get("input")).get("command")
        return isinstance(command, str) and shell_reads(command)
    return name in READ_TOOLS


def _take(record: reader.Block, into: dict[str, Request], calls: dict[str, str]) -> str | None:
    """Add one assistant record to the request it belongs to; the reason where it cannot be."""
    message = reader.as_block(record.get("message"))
    identifier = message.get("id")
    if not isinstance(identifier, str) or not identifier:
        return NO_ID
    at = moment(record.get("timestamp"))
    if at is None:
        return NO_TIME
    size = window.window_of(reader.as_block(message.get("usage")))
    if isinstance(size, str):
        return NO_COUNT
    model = message.get("model")
    named = model if isinstance(model, str) and MODEL.fullmatch(model) else OTHER
    beside = record.get("effort")
    effort = UNREAD if beside is None else beside if beside in levels.EFFORTS else OTHER
    request = into.setdefault(identifier, Request(identifier, at, size, named, str(effort)))
    if request.window != size:
        request.window, request.disagrees = size, True
    for part in _parts(record):
        said = part.get("text")
        if part.get("type") == "text" and isinstance(said, str) and said.strip():
            request.text = True
        elif part.get("type") == "tool_use":
            use = part.get("id")
            named_call = use if isinstance(use, str) else f"unnamed {len(request.calls)}"
            request.calls[named_call] = _reads(part)
            if isinstance(use, str):
                calls.setdefault(use, identifier)
    return None


def agent_type(path: Path) -> str:
    try:
        loaded: object = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return UNREAD
    named = reader.as_block(reader.as_value(loaded)).get("agentType")
    if not isinstance(named, str) or not named:
        return UNREAD
    shipped = {PLUGIN + one for one in reader.shipped_agents()}
    return named if named in HARNESS_AGENTS or named in shipped else OTHER


def started_by(path: Path) -> str | None:
    try:
        loaded: object = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    use = reader.as_block(reader.as_value(loaded)).get("toolUseId")
    return use if isinstance(use, str) else None


def read_one(path: Path, until: datetime, agent: str | None = None) -> Transcript:
    """One transcript up to the first record stamped at or after `until`.

    ⛔ The reading stops there and before any later line is parsed, so what a live session appends
    after `until` changes no figure. After a line that makes the transcript unread, only its
    working directory is still looked for, since that says whose transcript went unread.
    """
    found = Transcript(path.stem if SESSION_ID.fullmatch(path.stem) else UNNAMED, path,
                       agent=agent)
    requests: dict[str, Request] = {}
    calls: dict[str, str] = {}
    stood: dict[str, str] = {}
    kept: list[dict[str, object]] = []
    typed = 0
    try:
        with path.open("rb") as handle:
            for raw in handle:
                if found.unread and found.cwd is not None:
                    break
                try:
                    line = raw.decode("utf-8").strip()
                    if not line:
                        continue
                    loaded: object = json.loads(line)
                except UnicodeDecodeError:
                    found.unread = found.unread or NOT_TEXT
                    continue
                except (ValueError, RecursionError):
                    found.unread = found.unread or TORN
                    continue
                if not isinstance(loaded, dict):
                    found.unread = found.unread or TORN
                    continue
                pairs: dict[str, object] = loaded
                record = reader.as_block(reader.as_value(pairs))
                at = moment(record.get("timestamp"))
                if at is not None and at >= until:
                    break
                where = record.get("cwd")
                if found.cwd is None and isinstance(where, str) and where:
                    found.cwd = where
                if found.unread or agent is None and record.get("isSidechain") is True:
                    continue
                kept.append(pairs)
                typed += _typed_role(record) is not None
                if window.is_request(record):
                    here = where if isinstance(where, str) else ""
                    for part in _parts(record):
                        stood.setdefault(str(part.get("id")), here)
                    found.unread = _take(record, requests, calls)
                    if typed and not found.unread:
                        found.role_runs.extend([list(requests)[-1]] * typed)
                        typed = 0
                    version = record.get("version")
                    found.versions.add(version if isinstance(version, str)
                                       and VERSION.fullmatch(version) else OTHER)
    except OSError:
        found.unread = UNOPENED
    if found.unread:
        return Transcript(found.session, path, cwd=found.cwd, unread=found.unread, agent=agent)
    found.requests = list(requests.values())
    if agent is not None:
        own = [{**pairs, "isSidechain": False} for pairs in kept]
        found.runs = attribute(own, requests, entering.turn_calls(own))
        return found
    # `error` is None where the call has no result in the transcript, so nothing was sent back.
    made = entering.turn_calls(kept)
    found.results = [ToolResult(calls.get(call.tool_use_id, ""), tool_name(call.name),
                                len(call.text))
                     for call in made if call.error is not None]
    in_request = Counter(calls.values())
    found.hand_reads = [calls.get(call.tool_use_id, "") for call in made
                        if reads_toolkit_text(call.name, call.arguments,
                                              stood.get(call.tool_use_id, ""))]
    found.alone = [one for one in found.hand_reads if in_request[one] == 1]
    found.role_runs += [calls.get(call.tool_use_id, "") for call in made if call.name == "Skill"
                        and str(call.arguments.get("skill") or "").startswith("mjolnir:")]
    found.runs = attribute(kept, requests, made)
    _count_questions(requests, made, calls)
    if found.runs or found.role_runs:
        found.replies = replies_in(kept, requests, made)
    return found


# --- which transcripts, and which of their requests ----------------------------


@dataclass
class Selection:
    """The sessions of a range, split by what each one may answer."""

    sessions: list[Transcript] = field(default_factory=list)
    copies: list[Transcript] = field(default_factory=list)
    unread: list[Transcript] = field(default_factory=list)
    begun_before: int = 0
    subagents: list[Transcript] = field(default_factory=list)
    subagents_unread: list[Transcript] = field(default_factory=list)


def _under(cwd: str, roots: Sequence[str]) -> bool:
    real = os.path.realpath(cwd)
    return any(real == root or real.startswith(root.rstrip(os.sep) + os.sep) for root in roots)


def _candidates(roots: Sequence[str], store: str | None) -> list[Path]:
    """Every store directory whose name opens on a root's own, a removed tree's included.

    ⚠️ A sibling checkout's name can open on it too, so the transcript's own recorded working
    directory is what decides, in `select`.
    """
    named = [load.store_dir_for(root, store) for root in roots]
    found = [one for one in named if one is not None]
    if not found or not found[0].parent.is_dir():
        raise Refused("no session store is there to read")
    prefixes = tuple(one.name for one in found)
    return sorted(one for one in found[0].parent.iterdir()
                  if one.is_dir() and one.name.startswith(prefixes))


def _opening(one: Transcript) -> tuple[datetime, str]:
    """What transcripts are taken in the order of: the first request's time, then the session."""
    return one.requests[0].at, one.session


def select(roots: Sequence[str], since: datetime, until: datetime,
           store: str | None = None) -> Selection:
    """The range's sessions, each request counted in the first transcript that holds it.

    ⛔ A transcript with no request before `until` is in no count at all: it may be a session
    begun since, and counting it would change what a past range prints.
    """
    real = [os.path.realpath(root) for root in roots]
    chosen = Selection()
    opened: list[Transcript] = []
    for directory in _candidates(real, store):
        for path in sorted(directory.glob("*.jsonl")):
            with contextlib.suppress(OSError):
                if path.stat().st_mtime < since.timestamp():
                    continue
            one = read_one(path, until)
            if one.cwd is not None and not _under(one.cwd, real):
                continue
            if one.unread:
                chosen.unread.append(one)
            elif one.requests:
                opened.append(one)
    counted: set[str] = set()
    for one in sorted(opened, key=_opening):
        copy = one.requests[0].id in counted
        fresh = [request for request in one.requests if request.id not in counted]
        counted.update(request.id for request in fresh)
        if one.requests[0].at < since:
            chosen.begun_before += any(request.at >= since for request in one.requests)
            continue
        if copy:
            new = {request.id for request in fresh}
            one.requests = fresh
            one.results = [each for each in one.results if each.request in new]
            one.hand_reads = [each for each in one.hand_reads if each in new]
            one.alone = [each for each in one.alone if each in new]
            one.role_runs = [each for each in one.role_runs if each in new]
            one.runs = [each for each in one.runs if each.entered in new]
            one.replies = [each for each in one.replies if each.request in new]
            chosen.copies.append(one)
        else:
            chosen.sessions.append(one)
    agents: list[Transcript] = []
    for one in (*chosen.sessions, *chosen.copies, *chosen.unread):
        for path in sorted((one.path.with_suffix("") / "subagents").rglob("agent-*.jsonl")):
            each = read_one(path, until, agent_type(path))
            each.session, each.started_by = one.session, started_by(path)
            if one.unread and each.requests:
                each.unread = NO_SESSION
            if each.unread:
                chosen.subagents_unread.append(each)
            elif each.requests:
                agents.append(each)
    in_force = {use: request.skill for one in opened for request in one.requests
                for use in request.calls}
    for each in sorted(agents, key=_opening):
        each.linked = in_force.get(each.started_by or "", NOT_LINKED)
        for request in each.requests:
            if request.skill == NO_SKILL:
                request.skill = each.linked
            for use in request.calls:
                in_force.setdefault(use, request.skill)
        each.requests = [request for request in each.requests if request.id not in counted]
        new = {request.id for request in each.requests}
        each.runs = [run for run in each.runs if run.entered in new]
        counted.update(new)
        if each.requests:
            chosen.subagents.append(each)
    for each in chosen.subagents_unread:
        each.linked = in_force.get(each.started_by or "", NOT_LINKED)
    return chosen


# --- the figures ---------------------------------------------------------------


def _spread(values: Sequence[float]) -> reader.Block:
    if not values:
        return {"median": None, "mean": None, "max": None}
    return {"median": round(statistics.median(values), 1),
            "mean": round(statistics.fmean(values), 1), "max": max(values)}


def _percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _share(requests: Sequence[Request]) -> float | None:
    steps = [one for one in requests if one.tool]
    return 100 * sum(one.text for one in steps) / len(steps) if steps else None


def _single_by_model(requests: Sequence[Request]) -> reader.Block:
    """The pooled single-call share of each model, since two ranges may differ in their models."""
    table: reader.Block = {}
    for model in sorted({one.model for one in requests}):
        of = [one for one in requests if one.model == model]
        table[model] = _percent(sum(one.single for one in of), len(of))
    return table


def _lone_reads(requests: Sequence[Request]) -> list[Request]:
    """One session's requests holding a single read, straight after another such request."""
    return [one for before, one in zip(requests, requests[1:]) if before.lone_read and one.lone_read]


def _largest(pair: tuple[str, list[int]]) -> tuple[int, str]:
    """The order tools are listed in: the most characters first, then the name."""
    return -sum(pair[1]), pair[0]


def _by_tool(results: Sequence[ToolResult]) -> reader.Block:
    sizes: dict[str, list[int]] = {}
    for one in results:
        sizes.setdefault(one.tool, []).append(one.characters)
    table: reader.Block = {}
    for name, each in sorted(sizes.items(), key=_largest):
        row: reader.Block = {"results": len(each), "characters": sum(each),
                             "median": round(statistics.median(each), 1), "max": max(each),
                             "with_no_text": sum(1 for size in each if not size)}
        table[name] = row
    return table


def _hand_reads(read: Sequence[Transcript]) -> reader.Block:
    """How often the toolkit's own text was opened by hand, pooled over the role runs."""
    by_hand = sum(len(one.hand_reads) for one in read)
    alone = sum(len(one.alone) for one in read)
    runs = sum(len(one.role_runs) for one in read)
    return {"hand_reads": by_hand, "alone": alone, "role_runs": runs,
            "hand_reads_per_role_run": round(by_hand / runs, 2) if runs else None,
            "alone_per_role_run": round(alone / runs, 2) if runs else None}


def _by_skill(chosen: Selection, skills: Sequence[str]) -> reader.Block:
    def row_of(name: str) -> str:
        return name if name in skills or name in (NO_SKILL, NOT_LINKED) else OTHER

    read = [*chosen.sessions, *chosen.copies]
    table: reader.Block = {}
    for skill in (*skills, OTHER, NO_SKILL, NOT_LINKED):
        requests = [each for one in read for each in one.requests if row_of(each.skill) == skill]
        runs = [each for one in read for each in one.runs if row_of(each.skill) == skill]
        ran = [each for each in runs if each.windows]
        whole = [each for each in ran if not each.compacted]
        asked = sum(each.asked for each in requests)
        sent = sum(each.window for each in requests)
        held = [[each.window for each in one.requests if row_of(each.skill) == skill]
                for one in chosen.subagents]
        by_agents = sum(sum(each) for each in held)
        row: reader.Block = {
            "runs": len(runs),
            "sessions": sum(any(row_of(each.skill) == skill for each in one.requests)
                            for one in read),
            "requests": len(requests),
            "window_tokens": sent,
            "window_tokens_after_a_later_prompt": sum(each.window for each in requests
                                                      if each.after_prompt),
            "opening_window": _spread([each.opening for each in ran]),
            "window_added": _spread([each.windows[-1] - each.opening for each in whole]),
            "runs_compacted": len(ran) - len(whole),
            "questions": asked,
            "questions_per_run": round(asked / len(runs), 2) if runs else None,
            "calls_not_answered": sum(each.not_answered for each in requests),
            "runs_in_agents": sum(row_of(each.skill) == skill for one in chosen.subagents
                                  for each in one.runs),
            "agent_runs": sum(bool(each) for each in held),
            "agent_requests": sum(len(each) for each in held),
            "agent_window_tokens": by_agents,
            "agents_unread": sum(row_of(one.linked) == skill for one in chosen.subagents_unread),
            "window_tokens_with_agents": sent + by_agents}
        table[skill] = row
    return table


def _by_agent(chosen: Selection) -> reader.Block:
    table: dict[tuple[str, str], list[tuple[Transcript, Request]]] = {}
    for one in chosen.subagents:
        for request in one.requests:
            table.setdefault((one.agent or UNREAD, request.model), []).append((one, request))
    rows: list[reader.Value] = []
    for (agent, model), held in sorted(table.items()):
        efforts: reader.Block = dict(sorted(Counter(each.effort for _one, each in held).items()))
        sent = sum(each.window for _one, each in held)
        row: reader.Block = {
            "agent": agent, "model": model, "requests_by_effort": efforts,
            "transcripts": len({one.path for one, _each in held}), "requests": len(held),
            "window_tokens": sent}
        rows.append(row)
    unread: list[reader.Value] = []
    for one in chosen.subagents_unread:
        gone: reader.Block = {"session": one.session, "agent": one.agent, "why": one.unread}
        unread.append(gone)
    requests = [each for one in chosen.subagents for each in one.requests]
    return {"transcripts": len(chosen.subagents), "requests": len(requests),
            "window_tokens": sum(each.window for each in requests),
            "requests_whose_records_disagree": sum(each.disagrees for each in requests),
            "by_agent_and_model": rows, "unread": unread}


def figures(chosen: Selection, roots: int, since: datetime, until: datetime) -> reader.Block:
    """Everything printed: each figure beside the sessions and the requests behind it."""
    read = [*chosen.sessions, *chosen.copies]
    requests = [request for one in read for request in one.requests]
    steps = [one for one in requests if one.tool]
    texts = sum(one.text for one in steps)
    first = [one.requests[0].window for one in chosen.sessions]
    peak = [max(request.window for request in one.requests) for one in chosen.sessions]
    shares = [share for one in chosen.sessions
              if (share := _share(one.requests)) is not None]
    singles = [100 * sum(each.single for each in one.requests) / len(one.requests)
               for one in chosen.sessions]
    single = sum(one.single for one in requests)
    lone = [request for one in read for request in _lone_reads(one.requests)]
    sent, alone = sum(one.window for one in requests), sum(one.window for one in lone)
    average = round(statistics.fmean([one.window for one in requests]), 1) if requests else None
    pooled = _percent(texts, len(steps))
    models: reader.Block = dict(sorted(Counter(one.model for one in requests).items()))
    versions: list[reader.Value] = list(sorted({each for one in read for each in one.versions}))
    unread: list[reader.Value] = []
    for one in chosen.unread:
        row: reader.Block = {"session": one.session, "why": one.unread}
        unread.append(row)
    growth = _spread([top - start for top, start in zip(peak, first, strict=True)])
    subagents = _by_agent(chosen)
    span = f"{since.isoformat()} to {until.isoformat()}"
    return {
        "roots": roots, "since": since.isoformat(), "until": until.isoformat(),
        "sessions": len(chosen.sessions), "requests": len(requests),
        "sessions_begun_before": chosen.begun_before,
        "copies": len(chosen.copies),
        "first_request_window": _spread(first),
        "peak_window": _spread(peak),
        "window_growth": growth,
        "average_window_per_request": average,
        "steps_with_text": {
            "steps": len(steps), "with_text": texts, "pooled_percent": pooled,
            "sessions": len(shares),
            "median_session_percent": round(statistics.median(shares), 1) if shares else None},
        "toolkit_text": _hand_reads(read),
        "questions": sum(one.asked for one in requests),
        "by_skill": _by_skill(chosen, shipped_skills()),
        "single_call_requests": {
            "requests": len(requests), "single": single,
            "pooled_percent": _percent(single, len(requests)), "sessions": len(singles),
            "median_session_percent": round(statistics.median(singles), 1) if singles else None,
            "pooled_percent_by_model": _single_by_model(requests)},
        "lone_consecutive_reads": {
            "requests": len(lone), "window_tokens": alone, "of_window_tokens": sent,
            "pooled_percent": _percent(alone, sent)},
        "tool_results": _by_tool([each for one in read for each in one.results]),
        "subagents": subagents,
        "requests_by_model": models, "harness_versions": versions,
        "requests_whose_records_disagree": sum(one.disagrees for one in requests),
        "unread": unread,
        "summary": f"{len(chosen.sessions)} sessions, {len(requests)} requests, {span}: "
                   f"{pooled} % of {len(steps)} steps carry text; first window median "
                   f"{_spread(first)['median']}, growth median {growth['median']}, average "
                   f"window per request {average}; {_percent(single, len(requests))} % of requests "
                   f"make one call, {_percent(alone, sent)} % of window tokens are lone "
                   f"consecutive reads; subagents sent {subagents['window_tokens']} window tokens "
                   f"over {subagents['requests']} requests; "
                   f"{len(chosen.unread) + len(chosen.subagents_unread)} unread",
    }


def _opened(replies: Sequence[Reply], name: str) -> reader.Block:
    opened = sum(opens_with_the_header(one.said, name) for one in replies)
    return {"replies": len(replies), "with_header": opened,
            "percent": _percent(opened, len(replies))}


def openings(chosen: Selection, roots: int, since: datetime, until: datetime) -> reader.Block:
    name = header_name()
    read = [*chosen.sessions, *chosen.copies]
    replies = [reply for one in read for reply in one.replies]
    groups: reader.Block = {}
    for group in (COUNTED, SIDE, RESTORING):
        held = [one for one in replies if one.group == group]
        row: reader.Block = {start: _opened([one for one in held if one.started == start], name)
                             for start in STARTS}
        groups[group] = {**_opened(held, name), "by_start": row}
    counted = [one for one in replies if one.group == COUNTED]
    unread: list[reader.Value] = []
    for each in chosen.unread:
        why: reader.Block = {"session": each.session, "why": each.unread}
        unread.append(why)
    pooled = _opened(counted, name)
    return {
        "roots": roots, "since": since.isoformat(), "until": until.isoformat(),
        "sessions": len(chosen.sessions), "copies": len(chosen.copies),
        "sessions_with_a_reply": sum(bool(one.replies) for one in read),
        "all": {**_opened(replies, name), "by_start": {
            start: _opened([one for one in replies if one.started == start], name)
            for start in STARTS}},
        "groups": groups,
        "counted_by_claim": {
            "claim_taken": _opened([one for one in counted if one.claimed], name),
            "no_claim": _opened([one for one in counted if not one.claimed], name)},
        "unread": unread,
        "summary": f"{pooled['with_header']} of {pooled['replies']} counted replies open with the "
                   f"header, {pooled['percent']} %; {len(unread)} unread",
    }


# --- the command ---------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    """⛔ A usage error in a fixed sentence: argparse's own repeats the argument it refused."""

    def error(self, message: str) -> NoReturn:
        raise Refused("the arguments are not this command's; --help prints its usage")


class _Arguments(argparse.Namespace):
    self_test: bool = False
    arm: str | None = None
    root: list[str] = []
    since: str = ""
    until: str | None = None
    at_least: str = "0"
    store: str | None = None


def _read(args: _Arguments, now: datetime) -> int:
    since = moment(args.since)
    until = moment(args.until) if args.until is not None else now
    if since is None or until is None:
        raise Refused("a time is not an ISO 8601 one carrying its zone")
    if until > now:
        raise Refused("`--until` is later than now, so a second run would read more")
    if since >= until:
        raise Refused("`--since` is not before `--until`")
    if not args.at_least.isdecimal():
        raise Refused("`--at-least` is no count")
    chosen = select(args.root, since, until, args.store)
    print(json.dumps((openings if args.arm == "openings" else figures)(
        chosen, len(args.root), since, until), indent=2))
    if len(chosen.sessions) < int(args.at_least):
        return TOO_FEW
    if not chosen.sessions and not chosen.copies:
        print("No figure: no session of these roots that began in the range was read.",
              file=sys.stderr)
        return NOTHING
    return SOME_UNREAD if chosen.unread or chosen.subagents_unread else READ_ALL


def main(argv: Sequence[str], now: datetime | None = None) -> int:
    """⛔ Every failure leaves as a fixed sentence or an exception's type name, nothing else."""
    try:
        parser = _Parser(description="Read a project's session transcripts and print numbers.")
        parser.add_argument("--self-test", action="store_true")
        sub = parser.add_subparsers(dest="arm")
        for arm in ("read", "openings"):
            reading = sub.add_parser(arm)
            reading.add_argument("--root", action="append", required=True)
            reading.add_argument("--since", required=True)
            reading.add_argument("--until")
            reading.add_argument("--at-least", default="0")
            reading.add_argument("--store")
        args = parser.parse_args(argv, namespace=_Arguments())
        if args.self_test:
            return self_test()
        if args.arm is None:
            raise Refused("no arm was named; --help prints the usage")
        return _read(args, now or datetime.now(timezone.utc))
    except Refused as refusal:
        print(f"Refused: {refusal}.", file=sys.stderr)
        return REFUSED
    except Exception as error:  # noqa: BLE001 -- its text may quote the transcript
        print(f"No figure: the reading stopped on {type(error).__name__}.", file=sys.stderr)
        return STOPPED


# --- the suite -----------------------------------------------------------------

SINCE = datetime(2026, 1, 10, tzinfo=timezone.utc)
UNTIL = datetime(2026, 1, 20, tzinfo=timezone.utc)
NOW = datetime(2026, 2, 1, tzinfo=timezone.utc)
MARK = "zq_marker held_back"


def _named(number: int) -> str:
    return f"00000000-0000-4000-8000-{number:012d}"


def _text(said: str) -> reader.Block:
    return {"type": "text", "text": said}


def _call(use: str, name: str, **arguments: reader.Value) -> reader.Block:
    return {"type": "tool_use", "id": use, "name": name, "input": dict(arguments)}


class _Store:
    """A store of fixture transcripts, for one project whose checkout is `root`."""

    def __init__(self, under: Path) -> None:
        self.root = under / "work" / "project"
        self.store = under / "store"
        self.root.mkdir(parents=True)
        self.store.mkdir()

    def write(self, stem: str, *records: reader.Block | str, cwd: Path | None = None,
              at: Path | None = None) -> Path:
        where = cwd or self.root
        directory = load.store_dir_for(at or where, self.store)
        assert directory is not None
        directory.mkdir(exist_ok=True)
        lines: list[str] = []
        for one in records:
            if isinstance(one, str):
                lines.append(one)
                continue
            placed: reader.Block = {"cwd": str(where)}
            placed.update(one)
            lines.append(json.dumps(placed))
        path = directory / f"{stem}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def command(self, *more: str, until: datetime = UNTIL) -> list[str]:
        return ["read", "--root", str(self.root), "--store", str(self.store),
                "--since", SINCE.isoformat(), "--until", until.isoformat(), *more]


def _asked(identifier: str, size: int, minute: int, *parts: reader.Block,
           day: datetime = SINCE + timedelta(days=1), model: str = "claude-opus-5-5"
           ) -> reader.Block:
    """One assistant record; the window is split over the three parts so a part dropped shows."""
    usage: reader.Block = {"input_tokens": 1, "cache_read_input_tokens": size - 11,
                           "cache_creation_input_tokens": 10, "output_tokens": 7}
    content: list[reader.Value] = list(parts)
    message: reader.Block = {"id": identifier, "model": model, "usage": usage, "content": content}
    return {"type": "assistant", "version": "2.1.0", "message": message,
            "timestamp": (day + timedelta(minutes=minute)).isoformat()}


def _answered(use: str, said: str, minute: int, day: datetime = SINCE + timedelta(days=1)
              ) -> reader.Block:
    part: reader.Block = {"type": "tool_result", "tool_use_id": use, "content": said}
    content: list[reader.Value] = [part]
    message: reader.Block = {"role": "user", "content": content}
    return {"type": "user", "message": message,
            "timestamp": (day + timedelta(minutes=minute)).isoformat()}


def _session_a() -> list[reader.Block]:
    thinking: reader.Block = {"type": "thinking", "thinking": "hm"}
    return [_asked("a1", 100, 0, thinking), _asked("a1", 100, 0, _text("I will read it.")),
            _asked("a1", 100, 0, _call("ua1", "Read", file_path="f")),
            _answered("ua1", "x" * 40, 1),
            _asked("a2", 150, 2, _call("ua2", "Bash", command="ls")),
            _answered("ua2", "y" * 10, 3),
            _asked("a3", 180, 4, _text("Done."))]


def _failed(use: str, minute: int) -> reader.Block:
    record = _answered(use, "refused", minute)
    part = reader.as_blocks(reader.as_block(record["message"])["content"])[0]
    part["is_error"] = True
    return record


def _said(what: str, minute: int) -> reader.Block:
    message: reader.Block = {"role": "user", "content": what}
    return {"type": "user", "message": message,
            "timestamp": (SINCE + timedelta(days=1, minutes=minute)).isoformat()}


def _put(use: str, *questions: str) -> reader.Block:
    each: list[reader.Value] = []
    for one in questions:
        option: reader.Block = {"label": MARK, "description": MARK}
        options: list[reader.Value] = [option]
        row: reader.Block = {"question": one, "header": MARK, "options": options}
        each.append(row)
    return _call(use, ASKS, questions=each)


def _skilled() -> list[reader.Block]:
    return [_asked("w1", 100, 0),
            _said("<command-name>/mjolnir:start</command-name>", 1),
            _asked("w2", 110, 2, _put("q1", "one", "two")), _answered("q1", "ok", 3),
            _asked("w3", 120, 4, _put("q2", "three")), _failed("q2", 5),
            _asked("w4", 130, 6, _call("c1", "Skill", skill="mjolnir:implement")),
            _answered("c1", "on", 7),
            _asked("w5", 160, 8, _put("q3", "four")),
            _said("go on", 9),
            _asked("w6", 170, 10, _call("c2", "Skill", skill="other:thing")),
            _answered("c2", "on", 11),
            _asked("w7", 90, 12, _call("c3", "Skill", skill="mjolnir:start")), _failed("c3", 13),
            _asked("w8", 95, 14, _call("c4", "Skill", skill="mjolnir:review"),
                   _call("c5", "Skill", skill="mjolnir:save")),
            _answered("c4", "on", 15), _answered("c5", "on", 16),
            _asked("w9", 125, 17, _text("Done."))]


def _calls_belong_to_the_new_skill(chosen: Selection) -> dict[str, int]:
    held: Counter[str] = Counter()
    for one in chosen.sessions:
        at = {run.entered: run.skill for run in one.runs}
        for request in one.requests:
            held[at.get(request.id, request.skill)] += request.window
    return dict(held)


def _session_b() -> list[reader.Block]:
    return [_asked("b1", 200, 10, _text("Listing."), _call("ub1", "Bash", command="ls")),
            _answered("ub1", "z" * 30, 11),
            _asked("b2", 240, 12, _text("Done."))]


def _ran(argv: Sequence[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv, NOW)
    return code, out.getvalue(), err.getvalue()


def _printed(out: str) -> reader.Block:
    loaded: object = json.loads(out)
    return reader.as_block(reader.as_value(loaded))


def _counts_records(chosen: Selection, store: _Store) -> int:
    """The planted counter: it totals assistant records, as a script reading usage by line does."""
    total = 0
    for path in store.store.glob("*/*.jsonl"):
        total += sum('"assistant"' in line for line in path.read_text("utf-8").splitlines())
    return total if chosen.sessions else 0


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    def fresh() -> _Store:
        return _Store(Path(tempfile.mkdtemp()))

    print("the figures, against values worked out by hand:")
    # Session A: windows 100, 150, 180. Session B: windows 200, 240.
    #   first  100, 200          median 150, mean 150, max 200
    #   peak   180, 240          median 210, mean 210, max 240
    #   growth  80,  40          median  60, mean  60, max  80
    #   average per request      (100 + 150 + 180 + 200 + 240) / 5 = 870 / 5 = 174
    #   steps  a1 (text), a2 (none), b1 (text): 2 of 3 = 66.7 %; per session 50 % and 100 %,
    #          median 75 %. a3 and b2 call no tool, so they are replies and no steps.
    #   single   a1, a2, b1: 3 of 5 = 60 %; per session 2 of 3 and 1 of 2, median 58.3 %
    #   lone     a2 straight after a1, both reads: 150 of 870 = 17.2 %. b1 follows no request
    #   results  Bash 10 and 30: 2 results, 40 characters, median 20, max 30; Read one of 40
    store = fresh()
    store.write(_named(1), *_session_a())
    store.write(_named(2), *_session_b(), cwd=store.root / ".claude" / "trees" / "gone")
    code, out, err = _ran(store.command())
    got = _printed(out)
    check("every transcript read exits 0 and says nothing on stderr", code == READ_ALL and not err,
          f"{code} {err}")
    check("two sessions, one in a tree that is gone, and five requests",
          got["sessions"] == 2 and got["requests"] == 5, out)
    check("the window of the first request",
          got["first_request_window"] == {"median": 150, "mean": 150, "max": 200}, out)
    check("the peak window", got["peak_window"] == {"median": 210, "mean": 210, "max": 240}, out)
    check("how the window grew",
          got["window_growth"] == {"median": 60, "mean": 60, "max": 80}, out)
    check("the average window a request was sent with",
          got["average_window_per_request"] == 174, out)
    check("the share of steps carrying text, pooled and per session",
          got["steps_with_text"] == {"steps": 3, "with_text": 2, "pooled_percent": 66.7,
                                     "sessions": 2, "median_session_percent": 75}, out)
    check("the share of requests making one call, pooled and per session",
          got["single_call_requests"] == {"requests": 5, "single": 3, "pooled_percent": 60,
                                          "sessions": 2, "median_session_percent": 58.3,
                                          "pooled_percent_by_model": {"claude-opus-5-5": 60}}, out)
    check("the share of window tokens in lone consecutive reads",
          got["lone_consecutive_reads"] == {"requests": 1, "window_tokens": 150,
                                            "of_window_tokens": 870, "pooled_percent": 17.2}, out)
    check("tool-result sizes by tool", got["tool_results"] == {
        "Bash": {"results": 2, "characters": 40, "median": 20, "max": 30, "with_no_text": 0},
        "Read": {"results": 1, "characters": 40, "median": 40, "max": 40, "with_no_text": 0}}, out)
    check("requests by model, and the harness versions",
          got["requests_by_model"] == {"claude-opus-5-5": 5}
          and got["harness_versions"] == ["2.1.0"], out)
    chosen = select([str(store.root)], SINCE, UNTIL, str(store.store))
    check("⛔ planted: a counter of records gives 7 where the requests are 5",
          _counts_records(chosen, store) == 7 and got["requests"] == 5)
    check("⛔ run twice over one range, it prints the same bytes",
          _ran(store.command())[1] == out)

    failures += _skill_cases()
    failures += _agent_skill_cases()
    failures += _opening_cases()

    print("\nrequests by the calls they make:")
    apart = fresh()
    apart.write(_named(1),
                _asked("k1", 100, 0, _call("uk1", "Read", file_path="f")),
                _asked("k1", 100, 0, _call("uk2", "Grep", pattern="p")),
                _asked("k2", 100, 1, _call("uk3", "Read", file_path="g")),
                _asked("k3", 100, 2, _call("uk4", "Bash", command="rm f")),
                _asked("k4", 100, 3, _call("uk5", "Read", file_path="h")))
    shaped = _printed(_ran(apart.command())[1])
    check("⛔ two calls over two records of one request are one request and no single call",
          reader.as_block(shaped["single_call_requests"])["single"] == 3, repr(shaped))
    check("a read after a request of two calls, or after a write, is no lone consecutive one",
          reader.as_block(shaped["lone_consecutive_reads"])["requests"] == 0, repr(shaped))
    for command, held in (
            ("cat a | head -3; git -C /r status 2>/dev/null", True),
            ("grep -n 'a > b; rm c' f 2>&1", True), ("sed -n 1,5p f", True),
            ('python3 "/p/scripts/port.py" --invoke read_item --argument 1', True),
            ("python3 /p/scripts/boundary.py env\nls", True),
            ("sed -i s/a/b/ f", False), ("cat a > b", False), ("ls && rm a", False),
            ("git commit -m x", False), ("python3 other.py", False), ("echo 'torn", False),
            ("python3 /p/scripts/port.py --invoke comment --argument 1", False),
            ("python3 /p/scripts/port.py --advance-to in_progress --argument 1", False),
            ("python3 /p/scripts/port.py", True), ("git log --output=x", False),
            ("echo `rm a`", False), ('echo "$(rm a)"', False), ("sort -o a b", False),
            ("sort -rn b", True), ("git diff --output=x", False), ("sed -E -n 'w out' f", False),
            ("cat <<'EOF'", False), ("", False)):
        check(f"{'reads' if held else '⛔ does not read'}: {command!r}", shell_reads(command) is held)

    print("\nthe range:")
    store.write(_named(1), *_session_a(), _asked("a9", 900, 0, _text("later"), day=UNTIL),
                "{ torn after until")
    check("⛔ what a session appends at or after `until`, torn lines included, changes nothing",
          _ran(store.command())[1] == out)
    early, late = SINCE - timedelta(minutes=1), UNTIL
    store.write(_named(3), _asked("c1", 500, 0, day=early), _asked("c2", 600, 0, day=SINCE))
    edged = _printed(_ran(store.command())[1])
    check("a session begun before `since` is counted and gives no figure",
          edged["sessions"] == 2 and edged["requests"] == 5
          and edged["sessions_begun_before"] == 1, repr(edged))
    out = _ran(store.command())[1]
    store.write(_named(4), _asked("d1", 500, 0, day=late))
    older = store.write(_named(7), _asked("g1", 500, 0, day=early), _asked("g2", 600, 0, day=late))
    spawned = older.with_name(_named(1)) / "subagents"
    spawned.mkdir(parents=True)
    (spawned / "agent-9.jsonl").write_text(json.dumps(_asked("h1", 5, 0, day=late)) + "\n", "utf-8")
    check("⛔ a session begun at `until`, an older one resumed after it, and a subagent begun after "
          "it change nothing a past range prints", _ran(store.command())[1] == out)
    store.write(_named(5), _asked("e1", 500, 0, day=SINCE))
    check("one begun at `since` is in the range",
          _printed(_ran(store.command())[1])["sessions"] == 3)
    old = store.write(_named(6), "{ torn, and last written before the range")
    os.utime(old, (early.timestamp(), early.timestamp()))
    check("a file last written before `since` is not opened",
          _ran(store.command())[0] == READ_ALL)

    print("\nwhose transcript it is, and what is counted once:")
    store = fresh()
    sibling = store.root.parent / "project-other"
    store.write(_named(1), *_session_a())
    store.write(_named(2), *_session_b(), cwd=sibling)
    got = _printed(_ran(store.command())[1])
    check("⛔ a sibling checkout whose name opens on the root's is not read as the root's",
          got["sessions"] == 1 and got["requests"] == 3, repr(got))
    store.write(_named(3), *_session_a(), _asked("n1", 220, 30, _text("On."),
                                                 _call("un1", "Read", file_path="g")),
                _answered("un1", "w" * 5, 31))
    got = _printed(_ran(store.command())[1])
    check("⛔ a branched copy counts its new request alone and gives no per-session figure",
          got["sessions"] == 1 and got["copies"] == 1 and got["requests"] == 4
          and got["first_request_window"] == {"median": 100, "mean": 100, "max": 100}
          and reader.as_block(reader.as_block(got["tool_results"])["Read"])["characters"] == 45,
          repr(got))
    print("\nthe toolkit's own text, opened by hand:")
    by_hand = fresh()
    base = "/p/mjolnir/skills/start"
    where, tree = f"{base}/references", "/w/.claude/worktrees/items/9/skills/start/SKILL.md"
    role = _call("r1", "Skill", skill="mjolnir:start")
    typed: reader.Block = {
        "type": "user", "timestamp": (SINCE + timedelta(days=1)).isoformat(),
        "message": {"role": "user", "content": "<command-name>/mjolnir:save</command-name>"}}
    asked = [
        typed, _asked("r1", 100, 0, role),
        _asked("r2", 100, 1, _call("r2", "Read", file_path=f"{where}/a.md")),
        _asked("r3", 100, 2, _call("r3", "Read", file_path=f"{where}/b.md"),
               _call("r4", "Bash", command="git status")),
        _asked("r4", 100, 3, _call("r5", "Bash", command=f"cd {where} && cat a.md")),
        _asked("r5", 100, 4, _call("r6", "Bash", command=f"sed -n 1,9p '{base}/SKILL.md'")),
        _asked("r6", 100, 5, _call("r7", "Read", file_path=tree)),
        _asked("r7", 100, 6, _call("r8", "Bash", command=f"git diff -- {where}/a.md")),
        _asked("r8", 100, 7, _call("r9", "Skill", skill="other:start")),
        _asked("r9", 100, 8, _call("r10", "Bash", command=(
            "cd /p/mjolnir; grep x config/schema/03-the-loop.md")))]
    by_hand.write(_named(1), *asked)
    got = _printed(_ran(by_hand.command())[1])
    check("⛔ five hand reads, four alone, over two role runs: not a tree's copy, a diff or another "
          "plugin's role", got["toolkit_text"] == {
              "hand_reads": 5, "alone": 4, "role_runs": 2, "hand_reads_per_role_run": 2.5,
              "alone_per_role_run": 2}, repr(got["toolkit_text"]))
    in_tree = "/w/.claude/worktrees/items/9"
    part = "plugins/mjolnir/config/schema/03-the-loop.md"
    for what, name, given, where_from, counted in (
            ("the plugin cache's copy", "Read",
             "/c/mjolnir/mjolnir/0.2.0/skills/start/SKILL.md", "", True),
            ("a relative path from the checkout", "Bash", f"cat {part}", "/w/mjolnir", True),
            ("a project's own skill", "Read", "/w/app/.claude/skills/deploy/SKILL.md", "", False),
            ("a project's own schema", "Read", "/w/app/config/schema/tables.rb", "", False),
            ("a move into a tree", "Bash", f"cd {in_tree} && cat {part}", "/w/mjolnir", False),
            ("a relative path from a tree", "Bash", f"cat {part}", in_tree, False),
            ("a search for either of two words", "Bash", f"grep 'a\\|b' {base}/SKILL.md", "", True),
            ("a toolkit path searched for elsewhere", "Bash",
             "grep -rn skills/finish/references/a.md docs", "/w/mjolnir", False),
            ("a toolkit path searched for by option", "Bash",
             "grep -A 3 -e skills/finish/SKILL.md docs", "/w/mjolnir", False),
            ("a file searched after options with values", "Bash",
             f"grep -v -m 1 -A 3 word {base}/SKILL.md", "", True),
            ("an edit in place", "Bash", f"sed -i s/a/b/ {base}/SKILL.md", "", False),
            ("a file written", "Bash", f"cat > {base}/SKILL.md", "", False),
            ("a read written elsewhere", "Bash", f"cat {base}/SKILL.md > /tmp/x", "", True)):
        key = "file_path" if name == "Read" else "command"
        check(f"{what} is {'a hand read' if counted else 'no hand read'}",
              reads_toolkit_text(name, {key: given}, where_from) is counted, given)
    by_hand.write(_named(2), *asked, _asked("n1", 100, 30, _call(
        "n1", "Read", file_path=f"{where}/a.md")))
    got = reader.as_block(_printed(_ran(by_hand.command())[1])["toolkit_text"])
    check("and a branched copy adds its new read alone",
          got["hand_reads"] == 6 and got["role_runs"] == 2, repr(got))
    check("no role run gives no figure per run", reader.as_block(_printed(_ran(
        store.command())[1])["toolkit_text"])["alone_per_role_run"] is None)
    side = {**_asked("s1", 999, 5, _call("us1", "Bash")), "isSidechain": True}
    synthetic = _asked("s2", 11, 6, _text("API error"), model=SYNTHETIC)
    store.write(_named(1), *_session_a(), side, synthetic)
    got = _printed(_ran(store.command())[1])
    check("a session's inline side records and a synthetic one are no request",
          got["requests"] == 4, repr(got))
    failures += _subagent_cases()
    store = fresh()
    store.write(_named(1), _asked("a1", 100, 0), _asked("a1", 130, 0))
    got = _printed(_ran(store.command())[1])
    check("a request whose records disagree is one request, at its last window, and is said",
          got["requests"] == 1 and got["requests_whose_records_disagree"] == 1
          and got["average_window_per_request"] == 130, repr(got))

    print("\nwhat could not be read:")
    no_id, no_time, no_count = _asked("", 90, 0), _asked("x", 90, 0), _asked("x", 90, 0)
    del no_time["timestamp"]
    reader.as_block(no_count["message"])["usage"] = {"input_tokens": MARK}
    shapes: list[tuple[str, Callable[[_Store], object]]] = [
        (TORN, lambda one: one.write(_named(9), *_session_b(), '{"type":"assist')),
        (NOT_TEXT, lambda one: one.write(_named(9), *_session_b()).write_bytes(b"\xff\xfe\n")),
        (UNOPENED, lambda one: (one.write(_named(8), *_session_a()).parent
                                / f"{_named(9)}.jsonl").symlink_to(one.root / "nowhere")),
        (NO_ID, lambda one: one.write(_named(9), *_session_b(), no_id)),
        (NO_TIME, lambda one: one.write(_named(9), *_session_b(), no_time)),
        (NO_COUNT, lambda one: one.write(_named(9), *_session_b(), no_count)),
    ]
    check("every fixed reason has a case", {why for why, _plant in shapes} == set(REASONS))
    for why, plant in shapes:
        store = fresh()
        plant(store)
        store.write(_named(8), *_session_a())
        code, out, err = _ran(store.command())
        got = _printed(out)
        check(f"⛔ `{why}`: named by its identifier alone, and in no figure",
              code == SOME_UNREAD and not err
              and got["unread"] == [{"session": _named(9), "why": why}]
              and got["sessions"] == 1 and got["requests"] == 3
              and sum(int(str(reader.as_block(row)["requests"])) for row in
                      reader.as_block(got["by_skill"]).values()) == 3
              and got["average_window_per_request"] == round(430 / 3, 1), f"{code} {out}")
    check("a torn transcript of a sibling checkout is not this project's",
          _torn_sibling(fresh()) == READ_ALL)

    print("\n⛔ nothing a transcript says is printed:")
    store = fresh()
    prompt: reader.Block = {"type": "user", "message": {"role": "user", "content": MARK},
                            "timestamp": (SINCE + timedelta(days=1)).isoformat()}
    spoken: list[reader.Block] = [
        prompt, {**_asked("m1", 100, 0, {"type": "thinking", "thinking": MARK}, _text(MARK),
                          _call("um1", "Bash", command=MARK), model=MARK), "version": MARK},
        _answered("um1", MARK, 1), _asked("m2", 120, 2, _call("um2", "Read", file_path=MARK)),
        _answered("um2", MARK, 3), _asked("m3", 130, 4, _call("um3", MARK)),
        _answered("um3", MARK, 5), _asked("m4", 130, 6, _call("um4", "mcp__" + MARK + "__do")),
        _answered("um4", MARK, 7), _asked("m5", 130, 8, _call("um5", "ZqPrivateTool"),
                                          model="claude-zqprivate-1"),
        _answered("um5", MARK, 9),
        _said("<command-name>/mjolnir:zq-typed</command-name>", 10),
        _asked("m6", 130, 11, _put("um6", MARK, MARK)), _answered("um6", MARK, 12),
        _asked("m7", 130, 13, _call("um7", "Skill", skill="mjolnir:" + MARK)),
        _answered("um7", MARK, 14), _asked("m8", 130, 15, _put("um8", MARK))]
    marked = store.root / MARK
    store.write(_named(1), *spoken, cwd=marked)
    code, out, err = _ran(store.command())
    got = _printed(out)
    check("on success", code == READ_ALL and "zq" not in (out + err).lower(), out)
    check("a tool, a model and a version nobody publishes are counted under `other`",
          set(reader.as_block(got["tool_results"])) == {"Bash", "Read", "Skill", ASKS, OTHER, MCP}
          and reader.as_block(got["requests_by_model"])[OTHER] == 2
          and OTHER in reader.as_texts(got["harness_versions"]), out)
    unnamed = reader.as_block(reader.as_block(got["by_skill"])[OTHER])
    check("⛔ and so is a skill nobody ships, typed or called, with its questions as a number",
          [unnamed["runs"], unnamed["requests"], unnamed["questions"],
           unnamed["calls_not_answered"]] == [2, 3, 2, 1], out)
    store.write(MARK, *spoken, no_count, cwd=marked)
    store.write(_named(2), *spoken, '{"type": "' + MARK, cwd=marked)
    code, out, err = _ran(store.command())
    check("on a parse failure, a bad usage value and a file named by it",
          code == SOME_UNREAD and "zq" not in out + err
          and {"session": UNNAMED, "why": NO_COUNT} in reader.as_blocks(_printed(out)["unread"]),
          f"{code} {out} {err}")
    for label, argv in (("an argument it does not take", ["read", MARK]),
                        ("an option it does not take", ["--" + MARK]),
                        ("a time that is none", store.command("--since", MARK)),
                        ("a count that is none", store.command("--at-least", MARK)),
                        ("a store that is not there", store.command("--store", "/" + MARK))):
        code, out, err = _ran(argv)
        check(f"on {label}, which is refused", code == REFUSED and "zq" not in out + err
              and not out, f"{code} {out} {err}")
    real = window.window_of

    def raises(_usage: reader.Block) -> int | str:
        raise RuntimeError(MARK)

    try:
        setattr(window, "window_of", raises)
        code, out, err = _ran(store.command())
    finally:
        setattr(window, "window_of", real)
    check("on an exception, which prints its type's name and has an exit of its own",
          code == STOPPED and not out
          and "RuntimeError" in err and "zq" not in err, f"{code} {err}")

    print("\nthe answers that give no figure, or not enough:")
    store = fresh()
    store.write(_named(1), _asked("z1", 100, 0, day=UNTIL))
    check("no session in the range exits 1", _ran(store.command())[0] == NOTHING)
    torn_alone = fresh()
    torn_alone.write(_named(1), "{ torn")
    code, out, _err = _ran(torn_alone.command())
    check("⛔ and so does a range whose every transcript was not read, each one listed",
          code == NOTHING and len(reader.as_list(_printed(out)["unread"])) == 1
          and _ran(torn_alone.command("--at-least", "1"))[0] == TOO_FEW, f"{code} {out}")
    store.write(_named(2), *_session_a())
    check("fewer sessions than asked for exits 3, with the figures",
          _ran(store.command("--at-least", "2"))[0] == TOO_FEW
          and _printed(_ran(store.command("--at-least", "2"))[1])["sessions"] == 1
          and _ran(store.command("--at-least", "1"))[0] == READ_ALL)
    store.write(_named(3), "{ torn")
    code, out, _err = _ran(store.command("--at-least", "2"))
    check("and is answered over 4, the unread still listed",
          code == TOO_FEW and len(reader.as_list(_printed(out)["unread"])) == 1)
    check("a time with no zone, one later than now, and a range that is none are refused",
          [_ran(store.command("--since", "2026-01-10T00:00:00"))[0],
           _ran(store.command(until=NOW + timedelta(seconds=1)))[0],
           _ran(store.command(until=SINCE))[0]] == [REFUSED] * 3)

    print()
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


def _spawn(session: Path, stem: str, agent: str | None, *records: reader.Block | str,
           under: str = "") -> Path:
    directory = session.with_suffix("") / "subagents" / under
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"agent-{stem}.jsonl"
    side_chain: reader.Block = {"isSidechain": True}
    path.write_text("".join(
        (one if isinstance(one, str) else json.dumps(side_chain | one)) + "\n"
        for one in records), encoding="utf-8")
    if agent is not None:
        meta: reader.Block = {"agentType": agent}
        path.with_suffix(".meta.json").write_text(json.dumps(meta), "utf-8")
    return path


def _skill_cases() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + (f" -- {why}" if why and not held else ""))
        failures += not held

    print("\nby the skill in force:")
    skills = _Store(Path(tempfile.mkdtemp()))
    skills.write(_named(1), *_skilled())
    got = _printed(_ran(skills.command())[1])
    rows = {name: reader.as_block(row) for name, row in reader.as_block(got["by_skill"]).items()}

    def held(skill: str, *names: str) -> list[reader.Value]:
        return [rows[skill][name] for name in names]

    counted = ("runs", "sessions", "requests", "window_tokens")
    check("⛔ the request that calls a skill counts under the one before it, and what precedes any "
          "skill under `none`", held("start", *counted) == [1, 1, 3, 360]
          and held(NO_SKILL, *counted) == [0, 1, 1, 100], repr(rows))
    check("⛔ another plugin's skill, a refused call and a fallen window change nothing",
          held("implement", *counted) == [1, 1, 4, 515], repr(rows["implement"]))
    check("two skills entered in one request are two runs, and the last is in force",
          held("review", *counted) == [1, 0, 0, 0] and held("save", *counted) == [1, 1, 1, 125],
          repr(rows))
    check("what came after a later prompt of the person's is said, and a typed skill is none",
          held("implement", "window_tokens_after_a_later_prompt") == [355]
          and held("start", "window_tokens_after_a_later_prompt") == [0]
          and held("save", "window_tokens_after_a_later_prompt") == [0], repr(rows))
    check("what a run adds is read from the window before it, and never over a fallen window",
          reader.as_block(rows["start"]["window_added"])["median"] == 30
          and reader.as_block(rows["save"]["window_added"])["median"] == 30
          and reader.as_block(rows["implement"]["window_added"])["median"] is None
          and held("implement", "runs_compacted") == [1], repr(rows))
    check("⛔ two questions in one answered call are two; a refused call and one with no result put "
          "none and are said",
          held("start", "questions", "questions_per_run", "calls_not_answered") == [2, 2, 1]
          and held("implement", "questions", "calls_not_answered") == [0, 1]
          and got["questions"] == 2, repr(rows))
    check("⛔ the rows sum to every request and every window token",
          sum(int(str(row["requests"])) for row in rows.values()) == got["requests"]
          and sum(int(str(row["window_tokens"])) for row in rows.values()) == 1100, repr(rows))
    chosen = select([str(skills.root)], SINCE, UNTIL, str(skills.store))
    check("⛔ planted: a counter giving the calling request to the new skill is not the figure",
          _calls_belong_to_the_new_skill(chosen).get("implement") == 550)
    skills.write(_named(2), *_skilled(), _asked("w10", 140, 30, _call(
        "c6", "Skill", skill="mjolnir:save")), _answered("c6", "on", 31), _asked("w11", 150, 32))
    copied = reader.as_block(reader.as_block(
        _printed(_ran(skills.command())[1])["by_skill"])["save"])
    check("⛔ a branched copy adds its fresh requests and runs alone",
          [copied["runs"], copied["requests"], copied["window_tokens"]] == [2, 3, 415],
          repr(copied))
    shelf = Path(tempfile.mkdtemp())
    for name in ("start", "zq-new"):
        (shelf / name).mkdir()
        (shelf / name / "SKILL.md").write_text("x", encoding="utf-8")
    (shelf / "no-role").mkdir()
    planted = _by_skill(chosen, shipped_skills(shelf))
    check("⛔ a skill added to the plugin has a row with no run, and one not shipped is `other`",
          list(planted) == ["start", "zq-new", OTHER, NO_SKILL, NOT_LINKED]
          and reader.as_block(planted["zq-new"])["runs"] == 0
          and reader.as_block(planted[OTHER])["requests"] == 5, repr(planted))
    check("and the table lists every skill this plugin ships", list(rows) == [
        *shipped_skills(), OTHER, NO_SKILL, NOT_LINKED] and "start" in rows, repr(list(rows)))
    return failures


def _notified(minute: int) -> reader.Block:
    record = _said("<task-notification><task-id>t1</task-id></task-notification>", minute)
    record["origin"] = {"kind": "task-notification"}
    return record


def _compacted(minute: int) -> reader.Block:
    return {**_said("This session is being continued", minute), "isCompactSummary": True}


def _opening_session(name: str) -> list[reader.Block]:
    take = "python3 scripts/claim.py take --item 7"
    return [
        _said("<command-name>/mjolnir:load</command-name>", 0),
        _asked("o1", 100, 1, _call("u1", "Bash", command="python3 scripts/load.py")),
        _answered("u1", "none", 2),
        _asked("o2", 100, 3, _text("Nothing is in flight.")),
        _said("<command-name>/mjolnir:start</command-name>", 4),
        _asked("o3", 100, 5, _text("Taking it."), _call("u2", "Bash", command=take)),
        _answered("u2", "claimed `feature/7-probe`: published", 6),
        _asked("o4", 100, 7, _text(f"{name}: \"a title\"\nmore")),
        _notified(8),
        _asked("o5", 100, 9, _text(f"- **{name}:** \"a title\"")),
        _said("what does this file say?", 10),
        _asked("o6", 100, 11, _call("u3", "Read", file_path="f")), _answered("u3", "it", 12),
        _asked("o7", 100, 13, _text("It says so.")),
        _said("fix it", 14),
        _asked("o8", 100, 15, _call("u4", "Edit", file_path="f")), _answered("u4", "ok", 16),
        _asked("o9", 100, 17, _text(f"**{name}**: \"a title\"")),
        _notified(18),
        _asked("p1", 100, 19, _call("u5", "Edit", file_path="f")), _answered("u5", "ok", 20),
        _compacted(21),
        _asked("p2", 100, 22, _text(f"```\n{name}: \"a title\"\n```")),
        _notified(23),
        _asked("p3", 100, 24, _text(f"{name} goes on, and {name}: comes late.")),
    ]


def _told_by_a_hook(said: str, minute: int) -> reader.Block:
    content: list[reader.Value] = [said]
    told: reader.Block = {"type": HOOK_TOLD, "hookEvent": "PreToolUse", "content": content}
    return {"type": "attachment", "attachment": told,
            "timestamp": (SINCE + timedelta(days=1, minutes=minute)).isoformat()}


def _restoring_session(name: str) -> list[reader.Block]:
    release = "python3 scripts/claim.py release --branch feature/7-probe"
    return [
        _said("<command-name>/mjolnir:load</command-name>", 0),
        _asked("r1", 100, 1, _call("v1", "EnterWorktree", path="/w")),
        _told_by_a_hook(f"{holder.TOOK_OVER} this session took over item 7's claim", 2),
        _answered("v1", "entered", 3),
        _asked("r2", 100, 4, _text(f"{name}: \"a title\"")),
        _said("give it up", 5),
        _asked("r3", 100, 6, _call("v2", "Bash", command=release)),
        _answered("v2", "released `feature/7-probe`: no tree.", 7),
        _asked("r4", 100, 8, _text(f"{name}: \"a title\"")),
        _said("<command-name>/mjolnir:load</command-name>", 9),
        _asked("r5", 100, 10, _text("Nothing is in flight.")),
    ]


def _opening_cases() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + (f" -- {why}" if why and not held else ""))
        failures += not held

    print("\nwhat a reply opens with:")
    name = header_name()
    store = _Store(Path(tempfile.mkdtemp()))
    store.write(_named(1), *_opening_session(name))
    store.write(_named(2), *_session_a())
    command = ["openings", *store.command()[1:]]
    code, out, err = _ran(command)
    got = _printed(out)
    groups = reader.as_block(got.get("groups"))

    def row(of: reader.Value, *path: str) -> tuple[reader.Value, reader.Value]:
        at = reader.as_block(of)
        for one in path:
            at = reader.as_block(at.get(one))
        return at.get("with_header"), at.get("replies")

    check("each reply is counted once, and a session that entered no role gives none",
          code == READ_ALL and row(got, "all") == (4, 7)
          and got["sessions_with_a_reply"] == 1, out + err)
    check("restoring with no claim and a side question are counted apart",
          row(groups, RESTORING) == (0, 1) and row(groups, SIDE) == (0, 1)
          and row(groups, COUNTED) == (4, 5), out)
    check("a typed prompt, a notification and a compaction inside a turn each start their own",
          [row(groups, COUNTED, "by_start", one) for one in STARTS] == [(2, 2), (1, 2), (1, 1)],
          out)
    check("the claim splits the counted replies", row(got, "counted_by_claim", "claim_taken")
          == (4, 5) and row(got, "counted_by_claim", "no_claim") == (0, 0), out)
    forms = (f"{name}: x", f"- {name}: x", f"**{name}:** x", f"* **{name}**: x",
             f"```\n{name}: x\n```", f"\n`{name}`: x")
    others = (f"{name} x", f"The {name}: x", f"Done.\n{name}: x", "", f"{name}er: x")
    check("a header is read plain, bulleted, bold and in a code block, and nowhere else",
          all(opens_with_the_header(one, name) for one in forms)
          and not any(opens_with_the_header(one, name) for one in others))
    check("nothing a transcript says is printed", "a title" not in out and "file say" not in out)

    again = _Store(Path(tempfile.mkdtemp()))
    again.write(_named(3), *_restoring_session(name))
    code, out, err = _ran(["openings", *again.command()[1:]])
    groups = reader.as_block(_printed(out).get("groups"))
    check("a claim taken over on entering its tree is held, and one given up is not",
          code == READ_ALL and row(groups, COUNTED) == (1, 1)
          and row(groups, RESTORING) == (1, 2), out + err)

    part = load_the_rules.POSITION_PART
    load_the_rules.POSITION_PART = again.store / "gone.md"
    try:
        figures_read, _, _ = _ran(again.command())
        openings_read, _, _ = _ran(["openings", *again.command()[1:]])
    finally:
        load_the_rules.POSITION_PART = part
    check("a table that cannot be read stops `openings` and not `read`",
          figures_read == READ_ALL and openings_read == STOPPED,
          f"{figures_read} {openings_read}")
    return failures


def _agent_skill_cases() -> int:
    store = _Store(Path(tempfile.mkdtemp()))
    session = store.write(
        _named(1), _asked("s1", 100, 0, _call("g0", "Agent", prompt=MARK)),
        _said("<command-name>/mjolnir:implement</command-name>", 1),
        _asked("s2", 110, 2, _call("g1", "Agent", prompt=MARK)))

    def started(stem: str, use: str | None, *records: reader.Block | str) -> None:
        path = _spawn(session, stem, "general-purpose", *records)
        if use is not None:
            beside: reader.Block = {
                "agentType": "general-purpose", "toolUseId": use, "description": MARK}
            path.with_suffix(".meta.json").write_text(json.dumps(beside), "utf-8")

    started("a", "g0", _said(MARK, 1), _asked("t1", 15, 1))
    started("b", "g1", _said(MARK, 3), _asked("t2", 20, 3, _call("g2", "Agent", prompt=MARK)),
            _asked("t3", 30, 4, _call("g3", "Skill", skill="mjolnir:review")),
            _answered("g3", MARK, 5), _asked("t4", 40, 6, _text(MARK)))
    started("c", "g2", _asked("t5", 15, 7))
    started("d", MARK, _asked("t6", 17, 8))
    started("e", "g1", _asked("t7", 500, 9), "{ torn " + MARK)
    started("f", None, "{ torn")
    _code, out, err = _ran(store.command())
    got = _printed(out)
    rows = {name: reader.as_block(row) for name, row in reader.as_block(got["by_skill"]).items()}
    names = ("agent_runs", "agent_requests", "agent_window_tokens", "agents_unread",
             "window_tokens_with_agents")
    failures = 0

    def check(label: str, held: bool) -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {out}"))
        failures += not held

    print("\nthe agents, by the skill that started them:")
    for skill, values in ((NO_SKILL, [1, 1, 15, 0, 115]), ("implement", [2, 3, 65, 1, 175]),
                          ("review", [1, 1, 40, 0, 40]), (NOT_LINKED, [1, 1, 17, 1, 17])):
        check(f"⛔ under `{skill}`", [rows[skill][name] for name in names] == values)
    check("⛔ and the rows sum to what the subagents and the sessions sent",
          sum(int(str(row["agent_window_tokens"])) for row in rows.values())
          == reader.as_block(got["subagents"])["window_tokens"] == 137
          and sum(int(str(row["window_tokens_with_agents"])) for row in rows.values()) == 347)
    check("⛔ and nothing an agent was told or said is printed", "zq" not in (out + err).lower())
    check("a skill an agent entered is a run in an agent, and none of the session's",
          [rows["review"][name] for name in ("runs", "runs_in_agents")] == [0, 1]
          and [rows["implement"][name] for name in ("runs", "runs_in_agents")] == [1, 0])
    forked = _Store(Path(tempfile.mkdtemp()))
    opening = _asked("s1", 100, 0, _call("g0", "Agent", prompt=MARK))
    session = forked.write(
        _named(1), opening, _said("<command-name>/mjolnir:implement</command-name>", 1),
        _asked("s2", 110, 2, _call("g1", "Agent", prompt=MARK)))
    started("a", "g1", opening, _asked("t1", 120, 3))
    started("b", "g0", _asked("t2", 15, 4))
    out = _ran(forked.command())[1]
    rows = {name: reader.as_block(row) for name, row in
            reader.as_block(_printed(out)["by_skill"]).items()}
    check("⛔ a request a fork copied keeps the skill its session sent it under",
          [rows[skill]["agent_window_tokens"] for skill in (NO_SKILL, "implement")] == [15, 120])
    return failures


def _subagent_cases() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        failures += not held

    def spent(store: _Store) -> tuple[int, reader.Block, str]:
        code, out, err = _ran(store.command())
        return code, reader.as_block(_printed(out)["subagents"]), out + err

    def at(effort: str, record: reader.Block) -> reader.Block:
        return {**record, "effort": effort}

    print("\nwhat the subagents spent:")
    store = _Store(Path(tempfile.mkdtemp()))
    session = store.write(_named(1), *_session_a())
    alone = _printed(_ran(store.command())[1])
    _spawn(session, "c", "mjolnir:critic", at("medium", _asked("q1", 50, 1)),
           at("medium", _asked("q2", 70, 2)))
    _spawn(session, "p", "mjolnir:planner", at("high", _asked("p1", 30, 3)),
           at("high", _asked("p1", 30, 3, _text("On."))),
           at("high", _asked("p2", 40, 4, model="claude-sonnet-5-6")))
    _spawn(session, "w", "general-purpose", _asked("w1", 15, 5), under="workflows/wf_1")
    code, got, out = spent(store)
    opus, sonnet = "claude-opus-5-5", "claude-sonnet-5-6"
    check("⛔ by agent and model, a request of two records counted once and a workflow's agent read",
          code == READ_ALL and got == {
              "transcripts": 3, "requests": 5, "window_tokens": 205, "unread": [],
              "requests_whose_records_disagree": 0,
              "by_agent_and_model": [
                  {"agent": "general-purpose", "model": opus, "requests_by_effort": {"unread": 1},
                   "transcripts": 1, "requests": 1, "window_tokens": 15},
                  {"agent": "mjolnir:critic", "model": opus, "requests_by_effort": {"medium": 2},
                   "transcripts": 1, "requests": 2, "window_tokens": 120},
                  {"agent": "mjolnir:planner", "model": opus, "requests_by_effort": {"high": 1},
                   "transcripts": 1, "requests": 1, "window_tokens": 30},
                  {"agent": "mjolnir:planner", "model": sonnet, "requests_by_effort": {"high": 1},
                   "transcripts": 1, "requests": 1, "window_tokens": 40}]}, out)
    beside = _printed(_ran(store.command())[1])
    check("⛔ and no figure of the sessions themselves moves",
          all(beside[key] == alone[key] for key in alone
              if key not in ("subagents", "summary", "by_skill")), repr(beside))
    mine = ("runs", "requests", "window_tokens", "questions")
    check("⛔ nor does a skill's own row, beside what its subagents were sent",
          [[reader.as_block(row)[name] for name in mine]
           for row in reader.as_block(beside["by_skill"]).values()]
          == [[reader.as_block(row)[name] for name in mine]
              for row in reader.as_block(alone["by_skill"]).values()], repr(beside))
    planted = read_one(session.with_suffix("") / "subagents" / "agent-c.jsonl", UNTIL)
    check("⛔ planted: the same file read as a session's holds no request and says nothing",
          not planted.requests and planted.unread is None)
    _spawn(session, "f", "fork", *_session_a(), _asked("f1", 200, 6))
    _spawn(session, "late", "mjolnir:critic", _asked("l1", 900, 0, day=UNTIL))
    code, got, out = spent(store)
    check("⛔ a fork counts its own request alone, and an agent begun at `until` is in no count",
          got["transcripts"] == 4 and got["window_tokens"] == 405, out)
    _spawn(session, "o", "zq-private", _asked("o1", 11, 7))
    _spawn(session, "n", None, _asked("n1", 12, 8))
    _spawn(session, "t", "mjolnir:critic", _asked("t1", 500, 9), '{"type": "' + MARK)
    code, got, out = spent(store)
    named = {str(row["agent"]): row["window_tokens"]
             for row in reader.as_blocks(got["by_agent_and_model"])}
    check("⛔ a type somebody chose is under `other`, one nothing states under `unread`",
          named[OTHER] == 11 and named[UNREAD] == 12 and "zq" not in out.lower(), out)
    check("⛔ a torn one exits 4, listed under its session, and in no figure",
          code == SOME_UNREAD and got["window_tokens"] == 428
          and got["unread"] == [{"session": _named(1), "agent": "mjolnir:critic", "why": TORN}],
          f"{code} {out}")

    store = _Store(Path(tempfile.mkdtemp()))
    session = store.write(_named(1), *_session_a())
    copy = store.write(_named(2), *_session_a(), _asked("n1", 220, 30))
    shared = _asked("s1", 60, 5)
    _spawn(session, "s", "mjolnir:critic", shared, _asked("d1", 100, 6), _asked("d1", 130, 6))
    _spawn(copy, "s", "mjolnir:critic", shared, _asked("s2", 17, 40))
    code, got, out = spent(store)
    check("⛔ a request two subagents' files hold is counted once, and one whose records disagree "
          "is counted at its last window and said",
          got["requests"] == 3 and got["window_tokens"] == 207
          and got["requests_whose_records_disagree"] == 1, out)
    torn = store.write(_named(3), *_session_b(), "{ torn")
    _spawn(torn, "x", "mjolnir:critic", _asked("x1", 500, 13))
    code, got, out = spent(store)
    check("⛔ a subagent whose session was not read is listed, never left out in silence",
          code == SOME_UNREAD and got["window_tokens"] == 207 and got["unread"] == [
              {"session": _named(3), "agent": "mjolnir:critic", "why": NO_SESSION}],
          f"{code} {out}")
    return failures


def _torn_sibling(store: _Store) -> int:
    """A torn transcript whose recorded directory is a sibling's, beside one of the root's."""
    store.write(_named(1), *_session_a())
    store.write(_named(2), "{ torn", *_session_b(), cwd=store.root.parent / "project-other")
    return _ran(store.command())[0]


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
