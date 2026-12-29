#!/usr/bin/env python3
"""Refuse to enter a tree while an agent this session dispatched is still running with a shell.

The rule, what counts as running, and the measurement behind both are
`plugins/mjolnir/config/schema.md § 10 -> What entering a tree does to the agents a session
dispatched`. None of it is restated here: this module performs that subsection's table, reading
the session's own transcript on the `PreToolUse` arm of the tool that enters a tree, and refusing
the entry while the reading names an agent.

What the module adds is how each row is read off a transcript line, which the surface does not
carry and which is stated at the function that reads it.

Usage:
    entering.py guard                       the `PreToolUse` arm, payload on stdin
    entering.py running --transcript PATH   the agents still running with a shell, as JSON
    entering.py --self-test                 plant each shape and assert the reading

Exit status: 0 the answer was produced (for `running`: no agent is running with a shell), 1
`running`: at least one is, 2 the transcript could not be read.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
PLUGIN_ROOT = HERE.parent
CARRIER = PLUGIN_ROOT / "hooks" / "hooks.json"
SURFACE = PLUGIN_ROOT / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own: the guard
# arm is a hook, and `running` is the same reading asked of a transcript by hand.
CARRIER_CLASS = "guard"

CITATION = "schema.md § 10 → What entering a tree does to the agents a session dispatched"
ANCHOR = "what-entering-a-tree-does-to-the-agents-a-session-dispatched"

# The tool that enters a tree is named once, in the carrier that loads the tree's rule on it.
from load_the_rules import ENTERING_TOOL  # noqa: E402

DISPATCHING_TOOLS = ("Agent", "Task")
RESUMING_TOOL = "SendMessage"
STOPPING_TOOL = "TaskStop"
NOTIFICATION_KIND = "task-notification"
QUEUED = "queued_command"
SHELL_TOOLS = ("Bash", "PowerShell")
PLUGIN_NAME = "mjolnir"

LAUNCHED_TEXT = "Async agent launched"
AGENT_ID = re.compile(r"agentId:\s*([A-Za-z0-9_-]+)")
NOTIFICATION = re.compile(r"<task-notification>(.*?)</task-notification>", re.DOTALL)
NOTIFIED_TOOL_USE = re.compile(r"<tool-use-id>\s*([^<\s]+)\s*</tool-use-id>")
NOTIFIED_TASK = re.compile(r"<task-id>\s*([^<\s]+)\s*</task-id>")


class Unreadable(Exception):
    """The transcript, or the payload naming it, could not be read."""


@dataclass
class Dispatch:
    tool_use_id: str
    description: str
    subagent_type: str
    agent_id: str = ""
    # ⚠️ Running until its result says otherwise: a call whose result is not in the file yet -- one
    # issued in the same turn as the entry, or not yet flushed -- is unknown, and unknown is not idle.
    running: bool = True
    answered: bool = False


def _block(loaded: object) -> dict[str, object]:
    """`loaded` where it is a mapping, else an empty one."""
    if isinstance(loaded, dict):
        pairs: dict[str, object] = loaded
        return pairs
    return {}


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _strings(value: object) -> list[str]:
    """Every string anywhere inside a parsed JSON value, in document order."""
    if isinstance(value, str):
        return [value]
    found: list[str] = []
    if isinstance(value, dict):
        mapping: dict[str, object] = value
        for inner in mapping.values():
            found.extend(_strings(inner))
    elif isinstance(value, list):
        items: list[object] = value
        for inner in items:
            found.extend(_strings(inner))
    return found


def _parts(record: dict[str, object]) -> list[dict[str, object]]:
    content = _block(record.get("message")).get("content")
    if not isinstance(content, list):
        return []
    items: list[object] = content
    return [_block(part) for part in items if isinstance(part, dict)]


def _launched(record: dict[str, object], part: dict[str, object]) -> tuple[bool, str]:
    """Whether a dispatch's result says it runs in the background, and the agent id it names."""
    structured = _block(record.get("toolUseResult"))
    agent_id = _text(structured.get("agentId"))
    texts = " ".join(_strings(part.get("content")))
    if not agent_id:
        match = AGENT_ID.search(texts)
        agent_id = match.group(1) if match else ""
    if structured:
        # ⛔ The structured half decides wherever the harness wrote one. A foreground agent's
        # report can quote the launch sentence, and read off the text it would never be cleared.
        return (structured.get("isAsync") is True
                or structured.get("status") == "async_launched"), agent_id
    return LAUNCHED_TEXT in texts, agent_id


def _notifications(record: dict[str, object]) -> list[str]:
    """The notification bodies a record carries, where the harness wrote it as a notification.

    ⛔ Only a record the harness itself delivered as one: a notification quoted in a file this
    session read, in a brief it wrote or in its own text is a copy, and read as the event it would
    clear an agent that is still running.
    """
    message = _block(record.get("message"))
    attachment = _block(record.get("attachment"))
    if _block(record.get("origin")).get("kind") == NOTIFICATION_KIND:
        candidates = _strings(message.get("content"))
    elif record.get("type") == "user" and isinstance(message.get("content"), str):
        candidates = [_text(message.get("content"))]
    elif attachment.get("type") == QUEUED:
        candidates = [_text(attachment.get("prompt"))]
    else:
        return []
    return [found.group(1) for text in candidates
            if text.lstrip().startswith("<" + NOTIFICATION_KIND + ">")
            for found in NOTIFICATION.finditer(text)]


def dispatches(lines: list[str]) -> list[Dispatch]:
    """Every agent the transcript dispatched, each marked running or not as of its last line."""
    by_use: dict[str, Dispatch] = {}
    order: list[Dispatch] = []
    for line in lines:
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        record = _block(loaded)
        if not record:
            continue
        for body_text in _notifications(record):
            use = NOTIFIED_TOOL_USE.search(body_text)
            task = NOTIFIED_TASK.search(body_text)
            for dispatch in order:
                if (use and dispatch.tool_use_id == use.group(1)) \
                        or (task and dispatch.agent_id and dispatch.agent_id == task.group(1)):
                    dispatch.running = False
                    dispatch.answered = True
        for part in _parts(record):
            kind = part.get("type")
            if kind == "tool_use" and part.get("name") in DISPATCHING_TOOLS:
                # ⚠️ One call can be written to the transcript more than once -- measured live, as
                # one agent named twice by a refusal -- so a call already read is not a second one.
                if _text(part.get("id")) in by_use:
                    continue
                arguments = _block(part.get("input"))
                dispatch = Dispatch(
                    tool_use_id=_text(part.get("id")),
                    description=_text(arguments.get("description")) or "(no description)",
                    subagent_type=_text(arguments.get("subagent_type")) or "general-purpose",
                )
                by_use[dispatch.tool_use_id] = dispatch
                order.append(dispatch)
            elif kind == "tool_use" and part.get("name") == STOPPING_TOOL:
                # A stop is the stop, whether or not the agent was still there to receive it: an
                # agent a resumed session's earlier process took with it never notifies, and
                # stopping it is the remedy the refusal names.
                stopped = _text(_block(part.get("input")).get("task_id"))
                for dispatch in order:
                    if stopped and stopped in (dispatch.agent_id, dispatch.tool_use_id):
                        dispatch.running = False
            elif kind == "tool_use" and part.get("name") == RESUMING_TOOL:
                addressed = _text(_block(part.get("input")).get("to"))
                for dispatch in order:
                    if addressed and dispatch.agent_id == addressed:
                        dispatch.running = True
            elif kind == "tool_result":
                found = by_use.get(_text(part.get("tool_use_id")))
                # ⚠️ The first result is the answer: one written again after the agent's
                # notification would otherwise set it running for good.
                if found is None or found.answered:
                    continue
                found.answered = True
                asynchronous, agent_id = _launched(record, part)
                found.agent_id = agent_id
                found.running = asynchronous
    return order


BACKGROUND_COMMAND = re.compile(r"background (?:with ID: |\(ID: )([A-Za-z0-9_-]+)")


def background_commands(lines: list[str]) -> list[str]:
    shells: set[str] = set()
    running: list[str] = []
    for record in records(lines):
        for body in _notifications(record):
            task = NOTIFIED_TASK.search(body)
            if task and task.group(1) in running:
                running.remove(task.group(1))
        for part in _parts(record):
            if part.get("type") == "tool_use":
                if part.get("name") == "Bash":
                    shells.add(_text(part.get("id")))
                stopped = _text(_block(part.get("input")).get("task_id"))
                if part.get("name") == STOPPING_TOOL and stopped in running:
                    running.remove(stopped)
            elif part.get("type") == "tool_result" and _text(part.get("tool_use_id")) in shells:
                shells.discard(_text(part.get("tool_use_id")))
                named = _text(_block(record.get("toolUseResult")).get("backgroundTaskId"))
                found = BACKGROUND_COMMAND.search(" ".join(_strings(part.get("content"))))
                started = named or (
                    found.group(1) if found and "toolUseResult" not in record else "")
                if started and started not in running:
                    running.append(started)
    return running


def calls(lines: list[str]) -> tuple[set[str], set[str]]:
    made: set[str] = set()
    answered: set[str] = set()
    for record in records(lines):
        for part in _parts(record):
            if part.get("type") == "tool_use":
                made.add(_text(part.get("id")))
            elif part.get("type") == "tool_result":
                answered.add(_text(part.get("tool_use_id")))
    return made - answered, answered


# --- the turn, read off the same records -------------------------------------
#
# What the `Stop` hook's entry arm reads (`check_reply_defers_nothing.entry_reading`): which tools
# the turn called and what each one's result said. It is drawn from the same records `dispatches`
# walks, so there is one walker of a transcript's tool parts rather than two.

# What a user record no person typed opens on, once the reminders appended to it are stripped: the
# harness's own echo of a local command. Measured on this repository's session transcripts.
_LOCAL_COMMAND = ("<local-command-stdout>", "<local-command-stderr>", "<local-command-caveat>")
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)


@dataclass
class Call:
    """One tool call the turn made, and its first result.

    ⚠️ `error` is the result's own flag, and None where no result is written. A shell call's flag
    is its last command's exit: measured on a live session, `cmd; echo "exit $?"` wrote a refused
    `claim.py take` as no error at all, so a reader of what a command did reads its `text`.
    """

    tool_use_id: str
    name: str
    arguments: dict[str, object]
    error: bool | None = None
    text: str = ""


def is_notification(record: dict[str, object]) -> bool:
    return record.get("type") == "user" and (
        bool(_notifications(record))
        or _block(record.get("origin")).get("kind") == NOTIFICATION_KIND)


def is_person_prompt(record: dict[str, object]) -> bool:
    """Whether this record is a prompt a person sent, which is what opens a turn.

    Not one: a record the harness marks `isMeta` (a skill's expanded body, a peer agent's message,
    measured both), a sidechain, a compaction summary, a tool result, a harness notification, a
    queued prompt (an `attachment` record, so never a `user` one), and the echo of a local command.
    A typed slash command is a prompt: its `<command-name>` record is what the person sent.
    """
    if record.get("type") != "user":
        return False
    if record.get("isMeta") or record.get("isSidechain") or record.get("isCompactSummary"):
        return False
    if any(part.get("type") == "tool_result" for part in _parts(record)):
        return False
    if is_notification(record):
        return False
    content = _block(record.get("message")).get("content")
    said = content if isinstance(content, str) else " ".join(_strings(content))
    return not _REMINDER.sub("", said).lstrip().startswith(_LOCAL_COMMAND)


def records(lines: list[str]) -> list[dict[str, object]]:
    """Every line that parses as a JSON object, in order; a line that does not is skipped."""
    out: list[dict[str, object]] = []
    for line in lines:
        try:
            loaded: object = json.loads(line)
        except ValueError:
            continue
        record = _block(loaded)
        if record:
            out.append(record)
    return out


def turn_records(read: list[dict[str, object]]) -> list[dict[str, object]]:
    """The records after the last prompt a person sent: the turn a `Stop` event ends.

    ⚠️ A transcript holding no prompt is one turn, whole. A prompt this does not recognise moves
    the boundary earlier, never later, which reads calls of an earlier turn as this one's.
    """
    last = max((i for i, record in enumerate(read) if is_person_prompt(record)), default=-1)
    return read[last + 1:]


def turn_opener(read: list[dict[str, object]]) -> str:
    """The prompt that opened the turn, by the harness's own `promptId`, else its record's `uuid`.

    A prompt naming neither is keyed on where it stands and what it holds, which every later stop
    of the same turn reads alike: a transcript only grows at its end. Empty where the transcript
    holds no prompt a person sent.
    """
    import hashlib  # noqa: PLC0415 -- only a prompt naming no id needs a digest

    found = [(i, record) for i, record in enumerate(read) if is_person_prompt(record)]
    if not found:
        return ""
    at, prompt = found[-1]
    named = _text(prompt.get("promptId")) or _text(prompt.get("uuid"))
    if named:
        return named
    digest = hashlib.sha256(json.dumps(prompt, sort_keys=True).encode("utf-8")).hexdigest()
    return f"prompt-{at}-{digest[:16]}"


def turn_calls(turn: list[dict[str, object]]) -> list[Call]:
    """Each tool call in `turn`, in order, paired with its first result by id.

    A call written to the transcript twice is one call, as `dispatches` reads it, and a result
    written again later answers nothing. A sidechain's calls are an agent's, not the session's.
    """
    by_use: dict[str, Call] = {}
    order: list[Call] = []
    answered: set[str] = set()
    for record in turn:
        if record.get("isSidechain"):
            continue
        for part in _parts(record):
            kind = part.get("type")
            if kind == "tool_use":
                use = _text(part.get("id"))
                if use in by_use:
                    continue
                call = Call(use, _text(part.get("name")), _block(part.get("input")))
                by_use[use] = call
                order.append(call)
            elif kind == "tool_result":
                use = _text(part.get("tool_use_id"))
                found = by_use.get(use)
                if found is None or use in answered:
                    continue
                answered.add(use)
                found.error = part.get("is_error") is True
                found.text = _result_text(part.get("content"))
    return order


def _result_text(content: object) -> str:
    """What a result says: its string, or its text parts joined; never a part's own keys."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    items: list[object] = content
    return "\n".join(_text(_block(part).get("text")) for part in items
                     if _block(part).get("type") == "text")


def _definition_tools(path: Path) -> list[str] | None:
    """The `tools:` a definition names, `[]` where it names none (it inherits all), None if absent.

    Read through the critic carrier's own frontmatter reader and never a second parser: a harness
    reads the frontmatter as YAML, and a line reader would miss a tool YAML admits.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    unread = ["(a definition this interpreter could not read)", SHELL_TOOLS[0]]
    try:
        # The one frontmatter reader, imported here so an entry with no definition to resolve
        # never needs the YAML parser it brings.
        import _frontmatter as agent_files
    except ImportError:
        return unread
    try:
        tools = agent_files.tools_of(agent_files.frontmatter(text))
    except agent_files.Unreadable:
        return unread
    return tools if tools is not None else []


def holds_shell(subagent_type: str, project_root: Path | None, home: Path) -> bool:
    """Whether an agent of this type can run a shell call; True wherever that is not established."""
    plugin, _, name = subagent_type.rpartition(":")
    candidates: list[Path] = []
    if plugin == PLUGIN_NAME:
        candidates.append(PLUGIN_ROOT / "agents" / f"{name}.md")
    elif not plugin:
        if project_root is not None:
            candidates.append(project_root / ".claude" / "agents" / f"{name}.md")
        candidates.append(home / ".claude" / "agents" / f"{name}.md")
    for candidate in candidates:
        tools = _definition_tools(candidate)
        if tools is None:
            continue
        if not tools or "*" in tools:
            return True
        return any(tool.split("(")[0] in SHELL_TOOLS for tool in tools)
    return True


def running(transcript: str, project_root: Path | None = None,
            home: Path | None = None) -> list[Dispatch]:
    """The agents the transcript dispatched that are still running and hold a shell."""
    try:
        lines = Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as error:
        raise Unreadable(f"the transcript {transcript} could not be read ({error})") from error
    where = home if home is not None else Path.home()
    return [d for d in dispatches(lines)
            if d.running and holds_shell(d.subagent_type, project_root, where)]


def _deny(reason: str) -> dict[str, object]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


HOLDER_CITATION = "schema.md § 10 → The session holding a claim"


def holder_answer(payload: dict[str, object]) -> dict[str, object]:
    """The `PreToolUse` answer on the holder: a refusal to enter a claimed tree this session does
    not hold, a note where it takes over a claim its holder ended or handed over, and nothing
    otherwise.

    ⛔ The payload's session is the asker, and a dispatched agent's payload carries its parent's,
    so an agent entering its parent's tree is the holder. A payload naming no session is refused
    on a tree whose claim names one: an unreadable identity is never the holder.
    """
    import holder  # noqa: PLC0415 -- the one reader of the holder record

    tool_input = _block(payload.get("tool_input"))
    path = _text(tool_input.get("path"))
    if not path:
        # ⚠️ An entry by name is read as the tree that name would enter where one stands there:
        # whether the harness enters an existing tree by name is unmeasured, and reading it costs
        # nothing where it does not.
        named = holder.tree_named(_text(payload.get("cwd")) or ".", _text(tool_input.get("name")))
        path = str(named) if named else ""
    if not path or not Path(path).is_dir():
        return {}
    # Entering is the deliberate way back, so a session that handed the claim over takes it back.
    reading = holder.verdict_for_tree(path, holder.identity(payload, env={}), take_back=True)
    if reading.refused:
        return _deny(f"Entering {path} is refused. {reading.line()} Only the session holding a "
                     f"claim enters its tree ({HOLDER_CITATION}); an auto-picked start that lost "
                     "the claim moves to its next candidate.")
    if reading.kind == holder.TAKEN_OVER:
        said = reading.line()
        return {"systemMessage": said,
                "hookSpecificOutput": {"hookEventName": "PreToolUse",
                                       "additionalContext": said}}
    return {}


def guard_answer(payload: dict[str, object], home: Path | None = None) -> dict[str, object]:
    """The `PreToolUse` answer: a refusal to enter a tree another session holds, or while a
    dispatched agent with a shell is running."""
    if payload.get("tool_name") != ENTERING_TOOL:
        return {}
    # ⛔ The agents first: the holder's reading may take an ended claim over, which is a write, and
    # an entry the agents' reading then refuses would leave this session holding a claim it was
    # never told it took.
    agents = _agents_answer(payload, home)
    if agents:
        return agents
    return holder_answer(payload)


def _agents_answer(payload: dict[str, object], home: Path | None = None) -> dict[str, object]:
    """The refusal while a dispatched agent with a shell is running, or nothing."""
    tree = _text(_block(payload.get("tool_input")).get("path")) or "a new tree"
    transcript = _text(payload.get("transcript_path"))
    cwd = _text(payload.get("cwd"))
    try:
        if not transcript:
            raise Unreadable("the payload names no transcript")
        live = running(transcript, Path(cwd) if cwd else None, home)
    except Unreadable as error:
        return _deny(f"Entering {tree} is refused: whether this session has agents still running "
                     f"could not be read, because {error}, and unreadable is not idle "
                     f"({CITATION}).")
    if not live:
        return {}
    named = "; ".join(f'"{d.description}" ({d.subagent_type}, dispatched by tool call '
                      f"{d.tool_use_id})" for d in live)
    return _deny(
        f"Entering {tree} now would cut the shell of {len(live)} agent(s) this session dispatched "
        f"and that are still running: {named}. From the entry on, every shell call they make "
        f"outside the tree is refused ({CITATION}). Wait for each one's completion notification "
        "and enter then, or stop it with TaskStop and name in the reply what it leaves "
        "unfinished. Do not enter by another route.")


class Readable(Protocol):
    def read(self) -> str: ...


def guard(source: Readable) -> str:
    try:
        loaded: object = json.loads(source.read())
    except ValueError as error:
        return json.dumps(_deny(f"Entering a tree is refused: the hook payload did not parse "
                                f"({error}), so whether agents are running could not be read "
                                f"({CITATION})."))
    answer = guard_answer(_block(loaded))
    return json.dumps(answer) if answer else ""


# --- self-test --------------------------------------------------------------


def _record(kind: str, content: object, structured: dict[str, object] | None = None) -> str:
    """One planted transcript line: a message of this kind carrying this content."""
    message: dict[str, object] = {"role": kind, "content": content}
    record: dict[str, object] = {"type": kind, "message": message}
    if structured is not None:
        record["toolUseResult"] = structured
    return json.dumps(record)


def _result_part(tool_use_id: str, text: str, is_error: bool = False) -> list[object]:
    inner: dict[str, object] = {"type": "text", "text": text}
    part: dict[str, object] = {"type": "tool_result", "tool_use_id": tool_use_id,
                               "content": [inner]}
    if is_error:
        part["is_error"] = True
    return [part]


def _result(tool_use_id: str, text: str, is_error: bool = False) -> str:
    """One planted tool result, as the harness writes it: a `user` record carrying the part."""
    return _record("user", _result_part(tool_use_id, text, is_error))


def _prompt(text: str = "start", prompt_id: str = "") -> str:
    """One planted prompt a person typed, with the fields a live one carries (measured)."""
    origin: dict[str, object] = {"kind": "human"}
    record: dict[str, object] = {"type": "user", "message": {"role": "user", "content": text},
                                 "origin": origin, "promptSource": "typed"}
    if prompt_id:
        record["promptId"] = prompt_id
    return json.dumps(record)


def _meta(text: str) -> str:
    """One planted user record no person typed: a skill's body, a peer agent's message."""
    record: dict[str, object] = {"type": "user", "isMeta": True,
                                 "message": {"role": "user", "content": text}}
    return json.dumps(record)


def _use(tool_use_id: str, name: str, arguments: dict[str, object]) -> str:
    part: dict[str, object] = {"type": "tool_use", "id": tool_use_id, "name": name,
                               "input": arguments}
    return _record("assistant", [part])


def _launch(tool_use_id: str, agent_id: str, structured: bool = True) -> str:
    text = (f"{LAUNCHED_TEXT} successfully.\nagentId: {agent_id} (internal ID)\n"
            "The agent is working in the background.")
    marked: dict[str, object] = {"status": "async_launched", "agentId": agent_id,
                                 "isAsync": True}
    return _record("user", _result_part(tool_use_id, text), marked if structured else None)


def _finished_inline(tool_use_id: str) -> str:
    done: dict[str, object] = {"status": "completed"}
    return _record("user", _result_part(tool_use_id, "the agent's report"), done)


def _notified(tool_use_id: str, agent_id: str, status: str, by_task_only: bool = False) -> str:
    use = "" if by_task_only else f"<tool-use-id>{tool_use_id}</tool-use-id>\n"
    body = (f"<task-notification>\n<task-id>{agent_id}</task-id>\n{use}"
            f"<status>{status}</status>\n<summary>Agent finished</summary>\n"
            "</task-notification>")
    return _record("user", body)


def _plugin_entry(carrier: Path) -> bool:
    """Whether the carrier registers this guard before the tool that enters a tree."""
    try:
        loaded: object = json.loads(carrier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    entries = _block(_block(loaded).get("hooks")).get("PreToolUse")
    if not isinstance(entries, list):
        return False
    items: list[object] = entries
    for entry in items:
        block = _block(entry)
        if block.get("matcher") != ENTERING_TOOL:
            continue
        hooks = block.get("hooks")
        if not isinstance(hooks, list):
            continue
        listed: list[object] = hooks
        for hook in listed:
            arguments = _block(hook).get("args")
            if isinstance(arguments, list):
                words: list[object] = arguments
                if any(isinstance(w, str) and w.endswith("/entering.py") for w in words) \
                        and "guard" in words:
                    return True
    return False


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        home = root / "home"
        project = root / "project"
        (project / ".claude" / "agents").mkdir(parents=True)
        (home / ".claude" / "agents").mkdir(parents=True)
        (project / ".claude" / "agents" / "reader.md").write_text(
            "---\nname: reader\ntools: Read, Grep\n---\nbody\n", encoding="utf-8")
        (home / ".claude" / "agents" / "inherits.md").write_text(
            "---\nname: inherits\n---\nbody\n", encoding="utf-8")

        def answer(lines: list[str], tool: str = ENTERING_TOOL) -> dict[str, object]:
            transcript = root / "t.jsonl"
            transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return guard_answer({"tool_name": tool, "transcript_path": str(transcript),
                                 "cwd": str(project), "tool_input": {"path": "/x/tree"}},
                                home=home)

        def refused(result: dict[str, object]) -> bool:
            return _block(result.get("hookSpecificOutput")).get("permissionDecision") == "deny"

        def reason(result: dict[str, object]) -> str:
            return _text(_block(result.get("hookSpecificOutput")).get("permissionDecisionReason"))

        qa = _use("toolu_a", "Agent", {"description": "QA staging pages",
                                       "subagent_type": "general-purpose", "prompt": "p",
                                       "run_in_background": True})

        print("Planted entries made while an agent is running, each of which must be refused:")
        result = answer([qa, _launch("toolu_a", "a1")])
        check("a background agent with no notification refuses the entry", refused(result),
              json.dumps(result))
        check("and the refusal names the agent and the tree", "QA staging pages" in reason(result)
              and "/x/tree" in reason(result) and "toolu_a" in reason(result), reason(result))
        result = answer([qa, qa, _launch("toolu_a", "a1")])
        check("a dispatch written twice to the transcript is named once",
              refused(result) and reason(result).count("QA staging pages") == 1
              and "1 agent(s)" in reason(result), reason(result))
        result = answer([qa])
        check("a dispatch whose result is not written yet is counted (unknown is not idle)",
              refused(result), json.dumps(result))
        quoted = ("<task-notification><task-id>a1</task-id><tool-use-id>toolu_a</tool-use-id>"
                  "<status>completed</status></task-notification>")
        result = answer([qa, _launch("toolu_a", "a1"),
                         _use("toolu_q", "Read", {"file_path": "/x"}),
                         _record("user", _result_part("toolu_q", "file text: " + quoted))])
        check("a notification quoted in a file the session read clears nothing", refused(result),
              json.dumps(result))
        result = answer([qa, _launch("toolu_a", "a1"),
                         _use("toolu_w", "Agent", {"description": "brief quoting", "prompt": quoted,
                                                   "subagent_type": "mjolnir:critic"})])
        check("nor one quoted in a brief the session wrote", refused(result), json.dumps(result))
        result = answer([qa, _launch("toolu_a", "a1"), _notified("toolu_a", "a1", "completed"),
                         _launch("toolu_a", "a1")])
        check("a launch result written again after the notification does not restart the agent",
              result == {}, json.dumps(result))
        result = answer([qa, _launch("toolu_a", "a1", structured=False)])
        check("the launch read from the result's text alone still refuses", refused(result),
              json.dumps(result))
        result = answer([qa, _launch("toolu_a", "a1"), _notified("toolu_a", "a1", "completed"),
                         _use("toolu_m", RESUMING_TOOL, {"to": "a1", "message": "more"})])
        check("an agent resumed by SendMessage after it stopped refuses again", refused(result),
              json.dumps(result))
        unknown = _use("toolu_u", "Agent", {"description": "elsewhere", "prompt": "p",
                                            "subagent_type": "other-plugin:thing"})
        result = answer([unknown, _launch("toolu_u", "u1")])
        check("a type no definition resolves is counted as holding a shell", refused(result),
              json.dumps(result))
        (project / ".claude" / "agents" / "broken.md").write_text(
            "---\ntools: [Read\n---\nbody\n", encoding="utf-8")
        broken = _use("toolu_b", "Agent", {"description": "broken", "prompt": "p",
                                           "subagent_type": "broken"})
        result = answer([broken, _launch("toolu_b", "b1")])
        check("a definition whose frontmatter does not parse is counted", refused(result),
              json.dumps(result))
        inherits = _use("toolu_i", "Agent", {"description": "inheriting", "prompt": "p",
                                             "subagent_type": "inherits"})
        result = answer([inherits, _launch("toolu_i", "i1")])
        check("a definition naming no tools inherits the shell and is counted", refused(result),
              json.dumps(result))
        researcher = _use("toolu_r", "Agent", {"description": "code slice", "prompt": "p",
                                               "subagent_type": "mjolnir:researcher"})
        result = answer([researcher, _launch("toolu_r", "r1")])
        check("this plugin's researcher holds Bash and is counted", refused(result),
              json.dumps(result))
        result = guard_answer({"tool_name": ENTERING_TOOL, "cwd": str(project),
                               "transcript_path": str(root / "absent.jsonl"),
                               "tool_input": {"path": "/x/tree"}}, home=home)
        check("a transcript that cannot be read refuses (unreadable is not idle)",
              refused(result), json.dumps(result))
        check("a payload that does not parse refuses", "deny" in guard(io.StringIO("{not json")))

        print("\nEntries with nothing running, each of which must pass:")
        check("no dispatch at all", answer([]) == {})
        for status in ("completed", "failed", "killed"):
            check(f"a notification with status {status} stops the agent",
                  answer([qa, _launch("toolu_a", "a1"), _notified("toolu_a", "a1", status)]) == {})
        check("a notification naming only the agent id stops it",
              answer([qa, _launch("toolu_a", "a1"),
                      _notified("toolu_a", "a1", "completed", by_task_only=True)]) == {})
        check("an agent that ran in the foreground and returned is not running",
              answer([qa, _finished_inline("toolu_a")]) == {})
        check("a foreground report quoting the launch sentence is read off its structured half",
              answer([qa, _record("user", _result_part("toolu_a", f"{LAUNCHED_TEXT} quoted"),
                                  {"status": "completed"})]) == {})
        check("an agent stopped with TaskStop is not running, notification or none",
              answer([qa, _launch("toolu_a", "a1"),
                      _use("toolu_s", STOPPING_TOOL, {"task_id": "a1"})]) == {})
        critic = _use("toolu_c", "Agent", {"description": "diff review", "prompt": "p",
                                           "subagent_type": "mjolnir:critic"})
        check("this plugin's critic holds no shell and loses nothing",
              answer([critic, _launch("toolu_c", "c1")]) == {})
        reader = _use("toolu_p", "Agent", {"description": "project reader", "prompt": "p",
                                           "subagent_type": "reader"})
        check("a project definition naming no shell tool loses nothing",
              answer([reader, _launch("toolu_p", "p1")]) == {})
        check("a tool other than the one that enters a tree is never answered",
              answer([qa, _launch("toolu_a", "a1")], tool="Bash") == {})
        result = answer([qa, _launch("toolu_a", "a1"), researcher, _launch("toolu_r", "r1"),
                         _notified("toolu_a", "a1", "completed")])
        check("of two agents, the one still running is the one named",
              refused(result) and "code slice" in reason(result)
              and "QA staging pages" not in reason(result), reason(result))

    print("\nEntering a claimed tree, by the session holding the claim and by another:")
    import _test_fixtures as fixtures  # noqa: PLC0415
    import holder  # noqa: PLC0415 -- the suite's

    with tempfile.TemporaryDirectory() as scratch:
        main, tree = fixtures.plant_repository(Path(scratch))
        holder.record(tree, "session-a")
        quiet = Path(scratch) / "quiet.jsonl"
        quiet.write_text("", encoding="utf-8")
        busy = Path(scratch) / "busy.jsonl"
        busy.write_text("\n".join([
            _use("toolu_a", "Agent", {"description": "QA staging pages",
                                      "subagent_type": "general-purpose", "prompt": "p"}),
            _launch("toolu_a", "a1")]) + "\n", encoding="utf-8")

        def enter(session: str | None, **tool_input: str) -> dict[str, object]:
            payload: dict[str, object] = {"tool_name": ENTERING_TOOL, "cwd": str(main),
                                          "tool_input": tool_input or {"path": str(tree)}}
            if session is not None:
                payload["session_id"] = session
            return holder_answer(payload)

        def whole(session: str, transcript: Path) -> dict[str, object]:
            return guard_answer({"tool_name": ENTERING_TOOL, "session_id": session,
                                 "cwd": str(main), "transcript_path": str(transcript),
                                 "tool_input": {"path": str(tree)}}, home=Path(scratch))

        def denied(result: dict[str, object]) -> bool:
            return _block(result.get("hookSpecificOutput")).get("permissionDecision") == "deny"

        refused_b = enter("session-b")
        check("another session's entry into the tree session A holds is refused",
              denied(refused_b), json.dumps(refused_b))
        check("and the refusal names another session and the tree",
              "another session" in json.dumps(refused_b) and str(tree) in
              json.dumps(refused_b), json.dumps(refused_b))
        check("session A's own entry passes", enter("session-a") == {})
        check("a payload naming no session is refused (never read as the holder)",
              denied(enter(None)))
        refused_whole = whole("session-b", quiet)
        check("the whole guard, with no agent running, refuses B on the holder",
              denied(refused_whole) and "another session" in json.dumps(refused_whole),
              json.dumps(refused_whole))
        named = main / ".claude" / "worktrees" / "9-y"
        subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(named), "-b",
                        "feature/9-y"], capture_output=True, check=False)
        holder.record(named, "session-a")
        check("an entry naming the tree by name rather than path is read against its holder",
              denied(enter("session-b", name="9-y")))
        holder.mark_ended("session-a", str(main))
        blocked = whole("session-b", busy)
        record = holder.read_record(holder.record_path(tree) or Path("/x")) or {}
        check("⛔ an entry the agents' reading refuses takes nothing over, even from an ended "
              "holder", denied(blocked) and record.get("session") == "session-a", str(record))
        taken = enter("session-b")
        check("once A ended, B's entry takes the claim over and says so in context",
              not denied(taken) and holder.TOOK_OVER in json.dumps(taken)
              and "additionalContext" in json.dumps(taken), json.dumps(taken))
        check("after which A is the one refused", denied(enter("session-a")))
        holder.hand_over(main, "7", "session-b")
        given = (holder.record_path(tree) or Path("/x")).read_bytes()
        check("⛔ an entry refused for running agents leaves a claim handed over as it was",
              denied(whole("session-a", busy))
              and (holder.record_path(tree) or Path("/x")).read_bytes() == given)
        back = enter("session-b")
        check("the session that handed a claim over takes it back by entering the tree again",
              not denied(back) and "took back" in json.dumps(back), json.dumps(back))
        holder.hand_over(main, "7", "session-b")
        taken = enter("session-a")
        check("⛔ and another session entering takes it over with no question, saying so",
              not denied(taken) and holder.TOOK_OVER in json.dumps(taken)
              and "handed it over" in json.dumps(taken), json.dumps(taken))

    print("\nThe turn a Stop event ends, read off the same records:")
    earlier = [_prompt("first"), _use("t-old", "Bash", {"command": "ls"}), _result("t-old", "a")]
    notified = _record("user", "<task-notification>\n<task-id>x</task-id>\n</task-notification>")
    queued_attachment: dict[str, object] = {"type": QUEUED, "prompt": "later"}
    queued_record: dict[str, object] = {"type": "attachment", "attachment": queued_attachment}
    queued = json.dumps(queued_record)
    echo = _record("user", "<system-reminder>r</system-reminder><local-command-stdout>x"
                           "</local-command-stdout>")
    now = [_use("t-1", "Bash", {"command": "claim.py take"}),
           _result("t-1", "claimed `feature/7`"),
           _meta("Base directory for this skill"), notified, queued, echo,
           _use("t-2", "Skill", {"skill": "mjolnir:implement"}),
           _use("t-2", "Skill", {"skill": "mjolnir:implement"}),
           _result("t-2", "Launching skill: mjolnir:implement"),
           _result("t-2", "written again", is_error=True),
           _use("t-3", "EnterWorktree", {"path": "/x"}),
           _result("t-3", "refused", is_error=True),
           _use("t-4", "Edit", {})]
    calls = turn_calls(turn_records(records([*earlier, _prompt("start"), *now, "not json"])))
    check("the turn is the calls after the last person prompt, an earlier turn's excluded",
          [c.tool_use_id for c in calls] == ["t-1", "t-2", "t-3", "t-4"],
          str([c.tool_use_id for c in calls]))
    check("a skill body, a notification, a queued prompt and a command echo open no turn",
          calls[0].name == "Bash", str([c.name for c in calls]))
    check("a call written twice is one, and its first result is its answer",
          calls[1].error is False and calls[1].text == "Launching skill: mjolnir:implement",
          str((calls[1].error, calls[1].text)))
    check("an error result is read as one", calls[2].error is True, str(calls[2].error))
    check("a call with no result written has no answer", calls[3].error is None, str(calls[3].error))
    check("a typed slash command is a prompt and opens a turn",
          turn_calls(turn_records(records([*now, _prompt("<command-name>/mjolnir:start"
                                                         "</command-name>")]))) == [])
    check("the turn's opener is the last person prompt's promptId",
          turn_opener(records([_prompt("a", "p-1"), _meta("m"), _prompt("b", "p-2"), notified]))
          == "p-2")
    check("and empty where the transcript holds no prompt", turn_opener(records(now)) == "")
    unnamed = records([_prompt("start"), *now])
    check("a prompt naming no id is keyed alike on every later stop of its turn",
          turn_opener(unnamed).startswith("prompt-0-")
          and turn_opener(unnamed) == turn_opener([*unnamed, *records([notified])]),
          turn_opener(unnamed))
    check("a transcript holding no prompt is one turn, whole",
          len(turn_calls(turn_records(records(now)))) == 4)
    side_use: dict[str, object] = {"type": "tool_use", "id": "s", "name": "Edit", "input": {}}
    side_message: dict[str, object] = {"role": "assistant", "content": [side_use]}
    side_record: dict[str, object] = {"type": "assistant", "isSidechain": True,
                                      "message": side_message}
    side = json.dumps(side_record)
    check("a sidechain's call is an agent's and not the turn's",
          turn_calls(turn_records(records([_prompt(), side]))) == [])

    print("\nThe carrier and the surface:")
    check("hooks.json registers `entering.py guard` on PreToolUse matched on the entering tool",
          _plugin_entry(CARRIER), str(CARRIER))
    planted = Path(tempfile.mkdtemp()) / "hooks.json"
    hook: dict[str, object] = {"type": "command", "command": "python3",
                               "args": ["x/entering.py", "guard"]}
    entry: dict[str, object] = {"matcher": "Bash", "hooks": [hook]}
    events: dict[str, object] = {"PreToolUse": [entry]}
    document: dict[str, object] = {"hooks": events}
    planted.write_text(json.dumps(document), encoding="utf-8")
    check("and the same entry under another matcher is not read as registered",
          not _plugin_entry(planted))
    try:
        surface = _surface_text()
    except OSError:
        surface = ""
    headings = [re.sub(r"[^\w\s-]", "", line.lstrip("#").strip().lower().replace("`", ""))
                .replace(" ", "-") for line in surface.splitlines() if line.startswith("### ")]
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})",
          ANCHOR in headings)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument; each subcommand sets its own."""

    self_test: bool = False
    command: str | None = None
    transcript: str = ""
    project_root: str | None = None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("guard", help="the PreToolUse arm, payload on stdin")
    listing = sub.add_parser("running", help="the agents still running with a shell")
    listing.add_argument("--transcript", required=True)
    listing.add_argument("--project-root", default=None)
    arguments = parser.parse_args(argv, namespace=_Arguments())
    if arguments.self_test:
        return self_test()
    command = arguments.command or ""
    if command == "guard":
        said = guard(sys.stdin)
        if said:
            print(said)
        return 0
    if command == "running":
        root = arguments.project_root
        try:
            live = running(arguments.transcript, Path(root) if root else None)
        except Unreadable as error:
            print(str(error), file=sys.stderr)
            return 2
        listed: list[dict[str, str]] = [{"description": d.description,
                                         "subagent_type": d.subagent_type,
                                         "tool_use_id": d.tool_use_id} for d in live]
        print(json.dumps(listed, indent=2))
        return 1 if live else 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
