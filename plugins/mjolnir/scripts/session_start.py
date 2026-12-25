#!/usr/bin/env python3
"""Read what a session of a project starts with, and which of it no stored transcript shows called.

The rule is `schema.md § What a project is asked -> What a session starts with, shown beside the
configuration`. Every connector, other MCP server and plugin enabled for the person is text each
request of a session carries again. Setup and the adoption check both print this module's reading;
setup alone writes, through `configure.py session-start --switch-off <id>`, and only what the
person accepted by its exact id.

⛔ **Never "unused".** The reading rests on the transcripts one machine still stores, so it says no
call was found in N sessions since a date. No stored session is `unread`, a transcript that could
not be opened withholds every proposal, and a part whose use no transcript attributes to its
plugin -- a hook above all -- is listed as not readable and never proposed.

⛔ **Only names and counts leave a transcript.** A call's arguments and its result are neither
returned nor printed: an argument is compared with the names of what is enabled, and dropped.

⛔ **The one file written is the person's own**, the main checkout's `.claude/settings.local.json`,
and never where git tracks it. Every other settings file is read alone.

Usage:
    configure.py session-start [--switch-off ID]...     the reading, or the write after a yes
    session_start.py --self-test
"""

from __future__ import annotations

import contextlib
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import TypedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402 -- the path is set above
import day_log  # noqa: E402
import documents  # noqa: E402
import load  # noqa: E402

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "utility"

CITATION = ("schema § What a project is asked → What a session starts with, shown beside the "
            "configuration")

LOCAL_SETTINGS = os.path.join(".claude", "settings.local.json")
PROJECT_SETTINGS = os.path.join(".claude", "settings.json")
MCP_FILE = ".mcp.json"
STATE_FILE = ".claude.json"

# The harness's own setting names, each written to `LOCAL_SETTINGS`, and the one version of the
# harness every one of them was tried on. ⛔ The one table of them: a harness that renames one is
# answered here, and a reading taken under another version says so beside the proposal.
CONNECTORS_OFF = "disableClaudeAiConnectors"
SERVERS_OFF = "deniedMcpServers"
PLUGINS_ON = "enabledPlugins"
TRIED_ON = "2.1.355"

# This toolkit's own plugins, which the role printing this is running from.
OWN_PLUGINS = ("mjolnir@mjolnir", "mjolnir-orchestration@mjolnir")

# How the harness names an account's connector, as a server and inside a tool's name.
CONNECTOR_NAME = "claude.ai "
CONNECTOR_PREFIX = "claude_ai_"
PLUGIN_PREFIX = "plugin_"
TOOL = "mcp__"

ALL_CONNECTORS = "connectors"
SERVER_ID = "server:"
PLUGIN_ID = "plugin:"

# How many of the newest sessions say what is enabled. More than one, since a session that ended
# before its servers connected lists none of them.
LISTINGS_READ = 5

# A line carrying none of these holds no call, so it is never parsed.
CALL_MARKS = (b"mcp__", b"attributionPlugin", b"attributionMcpServer", b'"Skill"',
              b"subagent_type", b"<command-name>", b"McpResource")
LISTING_MARKS = (b"deferred_tools_delta", b"mcp_instructions_delta", b"skill_listing",
                 b"agent_listing_delta")
COMMAND = re.compile(r"<command-name>\s*/?([^<\n]{1,200}?)\s*</command-name>")

# What a plugin may ship whose use a transcript attributes to it. ⛔ A manifest key outside this
# list is a part nobody has classified, so the plugin holding it is not readable.
ATTRIBUTED_KEYS = frozenset({
    "$schema", "name", "displayName", "version", "description", "author", "homepage",
    "repository", "license", "keywords", "category", "tags", "skills", "commands", "agents",
    "mcpServers"})
UNATTRIBUTED_PARTS = {"hooks": "hooks", "output-styles": "an output style",
                      "monitors": "a monitor", "bin": "a bin directory",
                      "themes": "a theme", ".lsp.json": "a language server",
                      "settings.json": "default settings"}
UNATTRIBUTED_KEYS = ("hooks", "lspServers", "outputStyles", "monitors", "themes")

CALENDARS = "day_log.evidence.calendars"
CALENDAR_WORDS = ("calendar", "event")

CALLED = "called"
UNCALLED = "uncalled"
HELD = "held"
NOT_READABLE = "not_readable"

READ = "read"
UNREAD = "unread"
WITHHELD = "withheld"


class Thing(TypedDict):
    """One plugin, connector or other server a session here starts with."""

    id: str
    kind: str
    name: str
    verdict: str
    calls: int
    tokens: int | None
    why: str


class Proposal(TypedDict):
    """One switch the person may accept, by its id, and what it writes."""

    id: str
    names: list[str]
    tokens: int | None
    setting: config.Block


class Reading(TypedDict):
    """What a session of this project starts with, against what its transcripts show called."""

    state: str
    why: list[str]
    file: str
    sessions: int
    since: str | None
    version: str | None
    tried_on: str
    servers_read: bool
    things: list[Thing]
    proposals: list[Proposal]
    notes: list[str]


class Written(TypedDict):
    """What the write did: the ids it switched off, or why it wrote nothing."""

    holds: bool
    file: str
    changed: list[str]
    standing: list[str]
    refused: str | None


class Refused(Exception):
    """A file this module reads did not have the shape it reads for."""


# --- the settings -----------------------------------------------------------


def _git(root: str, *arguments: str) -> tuple[int, str]:
    try:
        ran = subprocess.run(["git", "-C", root, *arguments], capture_output=True, text=True,
                             check=False)
    except OSError:
        return 1, ""
    return ran.returncode, ran.stdout.strip()


def main_checkout(root: str) -> str:
    """The checkout whose local settings a session in `root` reads.

    The harness reads a linked worktree's local settings from the main checkout, so that is the
    answer for one; every other directory answers for itself.
    """
    here = os.path.realpath(root)
    code, top = _git(root, "rev-parse", "--show-toplevel")
    _, own = _git(root, "rev-parse", "--path-format=absolute", "--git-dir")
    shared = config.common_directory(root)
    if code or shared is None or os.path.realpath(top) != here:
        return here
    if os.path.realpath(own) == shared or os.path.basename(shared) != ".git":
        return here
    return os.path.dirname(shared)


def settings_file(root: str) -> str:
    return os.path.join(main_checkout(root), LOCAL_SETTINGS)


def _json_file(path: str) -> config.Block | None:
    """A JSON object's file, None where there is none, and `Refused` where it is anything else."""
    if not os.path.lexists(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
        value = config.as_value(loaded)
    except (OSError, ValueError) as error:
        raise Refused(f"{path} could not be read ({type(error).__name__})") from error
    if not isinstance(value, dict):
        raise Refused(f"{path} holds no object")
    return value


def harness_home() -> str | None:
    found = load.harness_dir()
    return str(found) if found is not None else None


def state_file(home: str) -> str:
    """The harness's own state file: inside a relocated directory, else beside the default one."""
    if (os.environ.get(load.CONFIG_DIR) or "").strip():
        return os.path.join(home, STATE_FILE)
    return os.path.join(os.path.dirname(home.rstrip(os.sep)), STATE_FILE)


@dataclass
class Settings:
    """What every settings file says is on, and what one already switches off."""

    plugins: dict[str, bool] = field(default_factory=dict)
    connectors_off: bool = False
    denied: set[str] = field(default_factory=set)
    named: set[str] = field(default_factory=set)
    local: config.Block = field(default_factory=dict)
    unread: list[str] = field(default_factory=list)


def read_settings(root: str) -> Settings:
    """User, project, a local file left in the tree, then the main checkout's own, last winning."""
    found = Settings()
    home = harness_home()
    local = settings_file(root)
    left = os.path.join(os.path.realpath(root), LOCAL_SETTINGS)
    paths = [os.path.join(home, "settings.json")] if home else []
    paths += [os.path.join(root, PROJECT_SETTINGS)] + ([left] if left != local else []) + [local]
    project_servers = False
    for path in paths:
        try:
            stated = _json_file(path) or {}
        except Refused as error:
            found.unread.append(str(error))
            continue
        for name, on in config.as_block(stated.get(PLUGINS_ON)).items():
            if isinstance(on, bool):
                found.plugins[name] = on
        found.connectors_off = found.connectors_off or stated.get(CONNECTORS_OFF) is True
        found.denied |= {config.as_text(one.get("serverName"))
                         for one in config.as_blocks(stated.get(SERVERS_OFF))} - {""}
        found.denied |= set(config.as_texts(stated.get("disabledMcpjsonServers")))
        project_servers = project_servers or stated.get("enableAllProjectMcpServers") is True
        found.named |= set(config.as_texts(stated.get("enabledMcpjsonServers")))
        if path == local:
            found.local = stated
    try:
        state = (_json_file(state_file(home)) or {}) if home else {}
        projects = config.as_block(state.get("projects"))
        found.named |= set(config.as_block(state.get("mcpServers")))
        for place in {os.path.realpath(root), os.path.abspath(root), main_checkout(root)}:
            here = config.as_block(projects.get(place))
            found.named |= set(config.as_block(here.get("mcpServers")))
            found.named |= set(config.as_texts(here.get("enabledMcpjsonServers")))
            for key in ("disabledMcpServers", "disabledMcpjsonServers"):
                found.denied |= set(config.as_texts(here.get(key)))
        shared = _json_file(os.path.join(root, MCP_FILE)) or {}
        if project_servers:
            found.named |= set(config.as_block(shared.get("mcpServers")))
    except Refused as error:
        found.unread.append(str(error))
    return found


def as_prefix(name: str) -> str:
    """A server's display name as the harness spells it inside a tool's name."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


# --- the transcripts --------------------------------------------------------


@dataclass
class Listing:
    """What one stored session was handed at its start."""

    when: dt.datetime | None = None
    servers_said: bool = False
    tools: dict[str, list[str]] = field(default_factory=dict)
    display: set[str] = field(default_factory=set)
    instructions: dict[str, int] = field(default_factory=dict)
    skills: dict[str, int] = field(default_factory=dict)
    agents: dict[str, int] = field(default_factory=dict)


@dataclass
class Calls:
    """Every call the stored transcripts carry, by name alone, and what the reading rests on."""

    tools: Counter[str] = field(default_factory=lambda: Counter[str]())
    named: Counter[str] = field(default_factory=lambda: Counter[str]())
    plugins: Counter[str] = field(default_factory=lambda: Counter[str]())
    servers: Counter[str] = field(default_factory=lambda: Counter[str]())
    sessions: int = 0
    since: str | None = None
    unopened: int = 0


def _record(raw: bytes) -> config.Block:
    """One transcript line, empty where it is torn: a live transcript ends in half a line."""
    try:
        loaded: object = json.loads(raw)
        return config.as_block(config.as_value(loaded))
    except ValueError:
        return {}


def _when(record: config.Block) -> dt.datetime | None:
    try:
        moment = dt.datetime.fromisoformat(
            config.as_text(record.get("timestamp")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=dt.timezone.utc)


def _first_directory(store: str) -> tuple[str | None, int]:
    """The first working directory a store's transcripts record, and how many would not open."""
    unopened = 0
    top, side = day_log.transcripts((store,))
    for path in [*top, *side]:
        try:
            with open(path, "rb") as handle:
                for raw in handle:
                    if b'"cwd"' in raw:
                        where = config.as_text(_record(raw).get("cwd"))
                        if where:
                            return where, unopened
        except OSError:
            unopened += 1
    return None, unopened


def _under(path: str, place: str) -> bool:
    return path == place or path.startswith(place.rstrip(os.sep) + os.sep)


def stores_for(root: str, tree_dir: str | None) -> tuple[tuple[str, ...], int]:
    """Every session store of this project's checkouts, a tree since removed included.

    With them, how many transcripts would not open in a store nothing else could place: whether
    those were this project's is unknown, so they count as unread.

    ⛔ A removed tree's store is refused by the day log's own reading, and a call made only there
    would then read as never made. Its transcripts record where they ran, which tells it apart
    from a sibling project whose name merely starts the same.
    """
    kept, refused = day_log.session_stores((root,))
    places = set(day_log.working_copies(root))
    if tree_dir:
        stated = os.path.expanduser(tree_dir)
        trees = {os.path.normpath(os.path.join(place, stated)) for place in places}
        places |= trees
        # Trees kept beside the checkout share no name with it, so no glob above reaches one.
        refused += tuple(sorted({
            found for tree in trees for found in glob.glob(
                glob.escape(day_log.store_of(tree)) + "-*")
            if os.path.isdir(found) and found not in kept and found not in refused}))
    own, unplaced = list(kept), 0
    for store in refused:
        ran_in, unopened = _first_directory(store)
        if ran_in is None:
            unplaced += unopened
        elif any(_under(ran_in, place) for place in places):
            own.append(store)
    return tuple(own), unplaced


def _count_calls(record: config.Block, calls: Calls) -> None:
    """Add one record's calls. ⛔ An argument is read for a name alone, and no result is read."""
    plugin = config.as_text(record.get("attributionPlugin"))
    server = config.as_text(record.get("attributionMcpServer"))
    if plugin:
        calls.plugins[plugin] += 1
    if server:
        calls.servers[as_prefix(server)] += 1
    content = config.as_block(record.get("message")).get("content")
    if record.get("type") == "user":
        texts = [content] if isinstance(content, str) else [
            config.as_text(part.get("text")) for part in config.as_blocks(content)]
        for text in texts:
            if isinstance(text, str):
                typed: list[str] = COMMAND.findall(text)
                calls.named.update(typed)
        return
    if record.get("type") != "assistant":
        return
    for part in config.as_blocks(content):
        if part.get("type") != "tool_use":
            continue
        name = config.as_text(part.get("name"))
        given = config.as_block(part.get("input"))
        if name.startswith(TOOL):
            calls.tools[name] += 1
        elif name == "Skill":
            calls.named[config.as_text(given.get("skill"))] += 1
        elif "McpResource" in name:
            calls.servers[as_prefix(config.as_text(given.get("server")))] += 1
        if config.as_text(given.get("subagent_type")):
            calls.named[config.as_text(given.get("subagent_type"))] += 1


def read_calls(stores: tuple[str, ...]) -> tuple[Calls, list[str]]:
    """Every call in these stores, subagents' own transcripts included, and the sessions' files."""
    calls = Calls()
    top, side = day_log.transcripts(stores)
    sessions: list[str] = []
    for path in [*top, *side]:
        counted = path in side
        try:
            with open(path, "rb") as handle:
                for raw in handle:
                    marked = any(mark in raw for mark in CALL_MARKS)
                    if not marked and (counted or b'"assistant"' not in raw):
                        continue
                    record = _record(raw)
                    if not counted and record.get("type") == "assistant":
                        counted = True
                        sessions.append(path)
                        stamp = config.as_text(record.get("timestamp"))
                        if stamp and (calls.since is None or stamp < calls.since):
                            calls.since = stamp
                    if marked:
                        _count_calls(record, calls)
        except OSError:
            calls.unopened += 1
    calls.sessions = len(sessions)
    return calls, sessions


def _server_of(tool: str, known: set[str]) -> str:
    """The server a tool belongs to: the longest known one that fits, else up to the last `__`.

    A name's own punctuation is respelled as `_`, so a server's prefix may itself hold `__`.
    """
    fits = [one for one in known if tool.startswith(f"{TOOL}{one}__")]
    return max(fits, key=len) if fits else tool[len(TOOL):].rsplit("__", 1)[0]


def _entries(content: str) -> Iterator[tuple[str, int]]:
    """Each `- <plugin>:<skill>: …` entry of a skill listing, and its length."""
    entries: list[str] = re.split(r"\n(?=- )", content)
    for entry in entries:
        found = re.match(r"- ([^\s:]+:[^\s:]+)", entry)
        if found:
            yield str(found.group(1)), len(entry)


def read_listing(path: str) -> tuple[Listing, str | None]:
    """What one session was handed, and the harness version that wrote it."""
    listing, version = Listing(), None
    tools: list[str] = []
    with open(path, "rb") as handle:
        for raw in handle:
            listed = any(mark in raw for mark in LISTING_MARKS)
            if not listed and (version is not None or b'"version"' not in raw):
                continue
            record = _record(raw)
            version = version or config.as_text(record.get("version")) or None
            given = config.as_block(record.get("attachment"))
            kind = given.get("type")
            if kind == "deferred_tools_delta":
                listing.when = listing.when or _when(record)
                listing.servers_said = True
                tools += [tool for tool in config.as_texts(given.get("addedNames"))
                          if tool.startswith(TOOL)]
                for key in ("pendingMcpServers", "needsAuthMcpServers", "failedMcpServers"):
                    listing.display |= set(config.as_texts(given.get(key)))
            elif kind == "mcp_instructions_delta":
                names = config.as_texts(given.get("addedNames"))
                listing.display |= set(names)
                for name, block in zip(names, config.as_texts(given.get("addedBlocks"))):
                    listing.instructions[as_prefix(name)] = len(block)
            elif kind == "skill_listing":
                listing.when = listing.when or _when(record)
                listing.skills.update(_entries(config.as_text(given.get("content"))))
            elif kind == "agent_listing_delta":
                listing.agents.update(
                    (name, len(text)) for name, text in zip(
                        config.as_texts(given.get("addedTypes")),
                        config.as_texts(given.get("addedLines"))) if ":" in name)
    known = {as_prefix(name) for name in listing.display}
    for tool in tools:
        listing.tools.setdefault(_server_of(tool, known), []).append(tool)
    return listing, version


# --- the reading ------------------------------------------------------------


def _tokens(characters: int) -> int | None:
    """The floor a listed text costs, at the estimate the always-loaded total is counted with."""
    return characters // documents.PROPOSED_CHARS_PER_TOKEN or None


def _server_cost(prefix: str, listings: list[Listing]) -> int:
    for one in listings:
        if prefix in one.tools or prefix in one.instructions:
            return (sum(len(tool) for tool in one.tools.get(prefix, []))
                    + one.instructions.get(prefix, 0))
    return 0


def _needs_a_calendar(root: str) -> tuple[bool, str | None, str | None]:
    """Whether a configured role reads a calendar, the project's `tree_dir`, the reader's stop."""
    loaded, stop = config.read_or_why(root)
    if loaded is None:
        return False, None, stop or None
    try:
        needed = bool(loaded.get(CALENDARS))
        where = loaded.get("branch_model.tree_dir")
    except config.ConfigError as error:
        return False, None, config.refusal_text(error)
    return needed, where if isinstance(where, str) else None, None


def _says_calendar(names: list[str]) -> bool:
    return any(word in name.lower() for name in names for word in CALENDAR_WORDS)


def _installed(plugin: str, home: str | None) -> list[str]:
    """Where a plugin is installed, as the harness records it."""
    if home is None:
        return []
    recorded = _json_file(os.path.join(home, "plugins", "installed_plugins.json")) or {}
    places = [config.as_text(one.get("installPath")) for one in config.as_blocks(
        config.as_block(recorded.get("plugins")).get(plugin))]
    return [place for place in places if os.path.isdir(place)]


def _shipped_servers(plugin: str, home: str | None) -> bool:
    """Whether a plugin ships an MCP server, listed by a recent session or not."""
    return any(os.path.exists(os.path.join(place, MCP_FILE)) or "mcpServers" in (
        _json_file(os.path.join(place, ".claude-plugin", "plugin.json")) or {})
        for place in _installed(plugin, home))


def _unattributed(plugin: str, home: str | None) -> str | None:
    """The part of a plugin whose use no transcript would attribute to it, or None."""
    if home is None:
        return "where it is installed could not be read"
    try:
        places = _installed(plugin, home)
        if not places:
            return "where it is installed could not be read"
        for place in places:
            for part, said in UNATTRIBUTED_PARTS.items():
                if os.path.exists(os.path.join(place, part)):
                    return f"it ships {said}, whose use no transcript attributes to a plugin"
            manifest = _json_file(os.path.join(place, ".claude-plugin", "plugin.json")) or {}
            unknown = sorted(set(manifest) - ATTRIBUTED_KEYS)
            if unknown:
                return (f"its manifest states `{unknown[0]}`, whose use no transcript is known to "
                        "attribute to a plugin")
        name, _, market = plugin.partition("@")
        known = _json_file(os.path.join(home, "plugins", "known_marketplaces.json")) or {}
        served = config.as_text(config.as_block(known.get(market)).get("installLocation"))
        offered = _json_file(os.path.join(served, ".claude-plugin", "marketplace.json")) or {} \
            if served else {}
        for one in config.as_blocks(offered.get("plugins")):
            stated = [key for key in UNATTRIBUTED_KEYS if key in one]
            if one.get("name") == name and stated:
                return (f"its marketplace states `{stated[0]}` for it, whose use no transcript "
                        "attributes to a plugin")
    except Refused as error:
        return str(error)
    return None


def _plugin_calls(plugin: str, calls: Calls, listings: list[Listing]) -> int:
    name = plugin.partition("@")[0]
    short = {one.partition(":")[2] for listing in listings
             for one in [*listing.skills, *listing.agents] if one.partition(":")[0] == name}
    inside = f"{PLUGIN_PREFIX}{as_prefix(name)}_"
    return (calls.plugins[name] + calls.plugins[plugin]
            + sum(count for said, count in calls.named.items()
                  if said.partition(":")[0] == name or said in short)
            + sum(count for tool, count in calls.tools.items()
                  if tool.startswith(TOOL + inside))
            + sum(count for server, count in calls.servers.items() if server.startswith(inside)))


def _server_calls(prefix: str, display: str | None, calls: Calls, known: set[str]) -> int:
    """The calls to one server. ⛔ A tool is its longest known server's, as a listing reads it."""
    typed = {prefix, display or prefix}
    return (calls.servers[prefix]
            + sum(count for tool, count in calls.tools.items()
                  if _server_of(tool, known) == prefix)
            + sum(count for said, count in calls.named.items()
                  if said.partition(":")[0] in typed
                  or (said.startswith(TOOL) and _server_of(said, known) == prefix)))


def _connector_called(calls: Calls) -> bool:
    """Whether any account connector was called at all, one no recent session listed included."""
    return any(name.removeprefix(TOOL).startswith(CONNECTOR_PREFIX)
               for name in [*calls.tools, *calls.servers, *calls.named])


def _things(settings: Settings, calls: Calls, listings: list[Listing],
            calendar: bool) -> list[Thing]:
    """Each enabled plugin and server, with what the transcripts show of it."""
    home = harness_home()
    things: list[Thing] = []
    enabled = sorted(name for name, on in settings.plugins.items()
                     if on and name not in OWN_PLUGINS)
    inside = tuple(f"{PLUGIN_PREFIX}{as_prefix(name.partition('@')[0])}_"
                   for name in settings.plugins)
    prefixes = {prefix for one in listings for prefix in one.tools}
    shown = {name for one in listings for name in one.display} | settings.named
    prefixes |= {as_prefix(name) for name in shown}
    denied = {as_prefix(name) for name in settings.denied}
    tools = {prefix: sorted({tool for one in listings for tool in one.tools.get(prefix, [])})
             for prefix in prefixes}
    live = {prefix for prefix in prefixes if prefix not in denied
            and not (settings.connectors_off and prefix.startswith(CONNECTOR_PREFIX))}
    recognised = any(_says_calendar([prefix, *tools[prefix]]) for prefix in live)

    def may_answer_a_calendar(prefix: str) -> str:
        """Why this server is held back for a calendar the project names, empty where it is not."""
        if not calendar:
            return ""
        if not recognised:
            return f"`{CALENDARS}` names a calendar, and which server answers it could not be told"
        if _says_calendar([prefix, *tools[prefix]]) or not tools[prefix]:
            return f"`{CALENDARS}` names a calendar it may answer"
        return ""

    for plugin in enabled:
        name = plugin.partition("@")[0]
        own = f"{PLUGIN_PREFIX}{as_prefix(name)}_"
        servers = sorted(prefix for prefix in prefixes if prefix.startswith(own))
        listed = next((one for one in listings
                       if any(key.partition(":")[0] == name for key in [*one.skills, *one.agents])),
                      Listing())
        size = sum(length for key, length in [*listed.skills.items(), *listed.agents.items()]
                   if key.partition(":")[0] == name)
        size += sum(_server_cost(prefix, listings) for prefix in servers)
        count = _plugin_calls(plugin, calls, listings)
        unknown = None if count else _unattributed(plugin, home)
        verdict, why = (CALLED, "") if count else (UNCALLED, "")
        if unknown:
            verdict, why = NOT_READABLE, unknown
        elif not count and calendar:
            held = [said for said in map(may_answer_a_calendar, servers) if said]
            parts = [key for one in listings for key in [*one.skills, *one.agents]
                     if key.partition(":")[0] == name]
            if held:
                verdict, why = HELD, held[0]
            elif _says_calendar([plugin, *parts]) or (
                    not servers and _shipped_servers(plugin, home)):
                verdict, why = HELD, f"`{CALENDARS}` names a calendar it may answer"
        things.append({"id": PLUGIN_ID + plugin, "kind": "plugin", "name": plugin,
                       "verdict": verdict, "calls": count, "tokens": _tokens(size), "why": why})

    for prefix in sorted(prefixes):
        connector = prefix.startswith(CONNECTOR_PREFIX)
        if prefix.startswith(inside) or prefix not in live:
            continue
        spelled = sorted(name for name in shown if as_prefix(name) == prefix)
        display = spelled[0] if len(spelled) == 1 else None
        count = _server_calls(prefix, display, calls, prefixes)
        verdict, why = (CALLED, "") if count else (UNCALLED, "")
        if not count and may_answer_a_calendar(prefix):
            verdict, why = HELD, may_answer_a_calendar(prefix)
        elif not count and display is None:
            why = "its exact name was not read, so no setting can name it alone"
        things.append({"id": SERVER_ID + (display or prefix),
                       "kind": "connector" if connector else "server",
                       "name": display or prefix, "verdict": verdict, "calls": count,
                       "tokens": _tokens(_server_cost(prefix, listings)), "why": why})
    return things


def setting_of(identifier: str) -> config.Block | None:
    """What an id writes, or None where no setting switches it off."""
    if identifier == ALL_CONNECTORS:
        return {CONNECTORS_OFF: True}
    if identifier.startswith(SERVER_ID):
        return {SERVERS_OFF: [{"serverName": identifier[len(SERVER_ID):]}]}
    if identifier.startswith(PLUGIN_ID):
        return {PLUGINS_ON: {identifier[len(PLUGIN_ID):]: False}}
    return None


def _proposals(things: list[Thing], connector_called: bool) -> list[Proposal]:
    """The switches put to the person, every account connector at once first where all qualify.

    ⛔ None qualifies as *every* one while a stored call names any connector: the one switch turns
    off those no recent session listed too.
    """
    found: list[Proposal] = []
    connectors = [one for one in things if one["kind"] == "connector"]
    if len(connectors) > 1 and not connector_called and all(
            one["verdict"] == UNCALLED for one in connectors):
        known = [one["tokens"] for one in connectors if one["tokens"] is not None]
        found.append({"id": ALL_CONNECTORS, "names": [one["name"] for one in connectors],
                      "tokens": sum(known) or None, "setting": {CONNECTORS_OFF: True}})
    for one in things:
        setting = setting_of(one["id"])
        if one["verdict"] == UNCALLED and not one["why"] and setting is not None:
            found.append({"id": one["id"], "names": [one["name"]], "tokens": one["tokens"],
                          "setting": setting})
    return found


def _not_taken(settings: Settings, listings: list[Listing], path: str) -> list[str]:
    """Each thing the local file switches off that a session started since still listed."""
    try:
        changed = dt.datetime.fromtimestamp(os.path.getmtime(path), dt.timezone.utc)
    except OSError:
        return []
    since = [one for one in listings if one.when is not None and one.when > changed]
    prefixes = {prefix for one in since for prefix in one.tools}
    skilled = {key.partition(":")[0] for one in since for key in [*one.skills, *one.agents]}
    stated = settings.local
    found: list[str] = []
    if stated.get(CONNECTORS_OFF) is True and any(
            prefix.startswith(CONNECTOR_PREFIX) for prefix in prefixes):
        found.append(f"`{CONNECTORS_OFF}`")
    found += [f"`{SERVERS_OFF}` for {config.as_text(one.get('serverName'))}"
              for one in config.as_blocks(stated.get(SERVERS_OFF))
              if as_prefix(config.as_text(one.get("serverName"))) in prefixes]
    found += [f"`{PLUGINS_ON}` for {name}"
              for name, on in config.as_block(stated.get(PLUGINS_ON)).items()
              if on is False and name.partition("@")[0] in skilled]
    return found


def _tracked(path: str) -> bool:
    where = os.path.dirname(path)
    return os.path.isdir(where) and _git(
        where, "ls-files", "--error-unmatch", "--", os.path.basename(path))[0] == 0


def _unwritable(path: str) -> str | None:
    """Why the person's local settings file is not one this may write, or None."""
    if os.path.islink(path):
        return f"{path} is a symbolic link"
    if _tracked(path):
        return f"git tracks {path}, and a tracked file is never the place for a person's own switch"
    return None


def read(root: str) -> Reading:
    """What a session of the project at `root` starts with, and what no transcript shows called."""
    path = settings_file(root)
    answer: Reading = {"state": UNREAD, "why": [], "file": path, "sessions": 0, "since": None,
                       "version": None, "tried_on": TRIED_ON, "servers_read": False, "things": [],
                       "proposals": [], "notes": []}
    settings = read_settings(root)
    calendar, tree_dir, stop = _needs_a_calendar(root)
    try:
        stores, unplaced = stores_for(os.path.abspath(root), tree_dir)
        calls, sessions = read_calls(stores)
        calls.unopened += unplaced
    except day_log.Unavailable as error:
        answer["why"].append(str(error))
        return answer
    answer["sessions"], answer["since"] = calls.sessions, calls.since
    withheld = list(settings.unread)
    if calls.unopened:
        withheld.append(f"{calls.unopened} transcript(s) could not be opened")
    if not sessions:
        answer["why"] = withheld or ["no stored transcript of this project was found"]
        return answer
    if stop:
        withheld.append("the project's configuration did not resolve, so what a configured role "
                        f"needs is unknown: {stop}")

    newest = sorted(sessions, key=os.path.getmtime, reverse=True)[:LISTINGS_READ]
    listings: list[Listing] = []
    for one in newest:
        listing, version = read_listing(one)
        listings.append(listing)
        answer["version"] = answer["version"] or version
    answer["servers_read"] = any(one.servers_said for one in listings)
    things = _things(settings, calls, listings, calendar)
    answer["things"] = things
    answer["notes"] += [
        f"{said} is stated in {path}, and a session started since still lists it: the setting did "
        "not take" for said in _not_taken(settings, listings, path)]
    answer["state"], answer["why"] = (WITHHELD, withheld) if withheld else (READ, [])
    if withheld:
        return answer
    proposals = _proposals(things, _connector_called(calls))
    refused = _unwritable(path) if proposals else None
    if refused:
        answer["notes"].append(f"no setting is proposed: {refused}")
        return answer
    answer["proposals"] = proposals
    if proposals:
        if answer["version"] != TRIED_ON:
            answer["notes"].append(
                f"these settings were tried on version {TRIED_ON} of the harness, and the newest "
                f"session here ran {answer['version'] or 'a version it does not state'}")
        inside = _git(main_checkout(root), "rev-parse", "--is-inside-work-tree")[0] == 0
        if inside and _git(main_checkout(root), "check-ignore", "-q", LOCAL_SETTINGS)[0] != 0:
            answer["notes"].append(f"{path} is not ignored by git, so keep it out of a commit")
    return answer


def _cost(tokens: int | None) -> str:
    return f"at least ~{tokens} tokens" if tokens is not None else "cost not readable here"


def lines(reading: Reading) -> list[str]:
    """The reading as a role prints it, the same lines from setup and from the adoption check."""
    if reading["state"] == UNREAD:
        return [f"unread — {'; '.join(reading['why'])}; nothing is proposed"]
    since = (reading["since"] or "")[:10] or "an unstated date"
    basis = f"no call found in {reading['sessions']} session(s) since {since}"
    uncalled = [one for one in reading["things"] if one["verdict"] != CALLED]
    said = [f"{len(reading['things'])} plugin(s) and server(s) enabled, {len(uncalled)} with no "
            f"call found in {reading['sessions']} session(s) since {since}"]
    if not reading["servers_read"]:
        said = [f"which servers are enabled went unread: none of the newest {LISTINGS_READ} "
                f"sessions stored what it was handed. Of the {len(reading['things'])} plugin(s) "
                f"and server(s) read elsewhere, {len(uncalled)} have no call found in "
                f"{reading['sessions']} session(s) since {since}"]
    for one in uncalled:
        tail = f"; {one['why']}" if one["why"] else ""
        what = "its use is not readable" if one["verdict"] == NOT_READABLE else basis
        kept = "; not proposed" if one["verdict"] == HELD else ""
        said.append(f"{one['kind']} {one['name']} — {what}, {_cost(one['tokens'])}{tail}{kept}")
    for put in reading["proposals"]:
        more = (" (one added to the account later is off here too)"
                if put["id"] == ALL_CONNECTORS else "")
        said.append(f"may be switched off as `{put['id']}`: "
                    f"{json.dumps(put['setting'], ensure_ascii=False)}{more}")
    if reading["proposals"]:
        said.append(f"each goes into {reading['file']}, on the person's yes alone")
    if reading["state"] == WITHHELD:
        said.append(f"nothing is proposed: {'; '.join(reading['why'])}")
    return said + reading["notes"]


# --- the write --------------------------------------------------------------


def _merged(stated: config.Block, identifiers: list[str]) -> tuple[config.Block, list[str]]:
    """The settings with these ids switched off, and the ids that changed something."""
    merged, changed = dict(stated), list[str]()
    for identifier in identifiers:
        setting = setting_of(identifier) or {}
        before = json.dumps(merged)
        if CONNECTORS_OFF in setting:
            merged[CONNECTORS_OFF] = True
        for entry in config.as_blocks(setting.get(SERVERS_OFF)):
            listed = merged.get(SERVERS_OFF, [])
            if not isinstance(listed, list):
                raise Refused(f"`{SERVERS_OFF}` is not a list there")
            if entry not in listed:
                merged[SERVERS_OFF] = [*listed, entry]
        for name in config.as_block(setting.get(PLUGINS_ON)):
            plugins = merged.get(PLUGINS_ON, {})
            if not isinstance(plugins, dict):
                raise Refused(f"`{PLUGINS_ON}` is not a mapping there")
            merged[PLUGINS_ON] = {**plugins, name: False}
        if json.dumps(merged) != before:
            changed.append(identifier)
    return merged, changed


def _bytes_of(path: str) -> bytes | None:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except FileNotFoundError:
        return None


def _replace(path: str, seen: bytes | None, merged: config.Block) -> None:
    """Put `merged` at `path` whole, and only over the bytes that were read.

    ⚠️ The comparison narrows the moment in which the harness could write the same file, and does
    not close it: nothing locks that file.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    indent = re.search(rb"\n( +)\S", seen or b"")
    text = json.dumps(merged, indent=len(indent.group(1)) if indent else 2, ensure_ascii=False)
    handle, draft = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".settings.local.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text + "\n")
            out.flush()
            os.fsync(out.fileno())
        if seen is not None:
            os.chmod(draft, os.stat(path).st_mode & 0o777)
        if _bytes_of(path) != seen:
            raise Refused(f"{path} changed while it was being read")
        os.replace(draft, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(draft)


def switch_off(root: str, identifiers: list[str]) -> Written:
    """Switch off exactly these ids in the person's local settings, or write nothing at all.

    ⛔ The proposals are computed again here: an id that is not one of them at this moment, and is
    not already switched off, refuses the whole write.
    """
    reading = read(root)
    path = reading["file"]
    answer: Written = {"holds": False, "file": path, "changed": [], "standing": [],
                       "refused": None}
    try:
        refused = _unwritable(path)
        if refused:
            raise Refused(refused)
        seen = _bytes_of(path)
        stated = _json_file(path) or {}
        proposed = {one["id"] for one in reading["proposals"]}
        standing = [one for one in identifiers
                    if setting_of(one) is not None and not _merged(stated, [one])[1]]
        strange = [one for one in identifiers if one not in proposed and one not in standing]
        if strange:
            raise Refused(f"not proposed by this reading: {', '.join(strange)}")
        merged, changed = _merged(stated, identifiers)
        if changed:
            _replace(path, seen, merged)
        answer["holds"], answer["changed"], answer["standing"] = True, changed, standing
    except (Refused, OSError) as error:
        answer["refused"] = f"nothing was written: {error}"
    return answer


# ---- The suite. Every tree, setting and transcript below is planted by the run. ----

MARKER = "planted-marker-7f3a"
STAMP = "2026-01-05T10:00:00.000Z"


@dataclass
class Planted:
    """One project with a harness directory of its own, for this suite and for its callers'."""

    base: str
    root: str = ""
    home: str = ""

    def __post_init__(self) -> None:
        self.base = os.path.realpath(self.base)
        self.root = self.root or os.path.join(self.base, "project")
        self.home = os.path.join(self.base, "harness")
        os.makedirs(os.path.join(self.root, ".claude"), exist_ok=True)
        os.makedirs(os.path.join(self.home, "plugins"), exist_ok=True)

    def put(self, path: str, value: object) -> str:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2)
        return path

    def local(self) -> str:
        return os.path.join(self.root, LOCAL_SETTINGS)

    def plugins(self, *names: str) -> None:
        """Enable each at user scope, installed with one skill of its own."""
        on: dict[str, bool] = {f"{name}@market": True for name in names}
        self.put(os.path.join(self.home, "settings.json"), {PLUGINS_ON: on})
        places: dict[str, list[dict[str, str]]] = {}
        for name in names:
            place = os.path.join(self.base, "installed", name)
            self.put(os.path.join(place, ".claude-plugin", "plugin.json"), {"name": name})
            places[f"{name}@market"] = [{"scope": "user", "installPath": place}]
        self.put(os.path.join(self.home, "plugins", "installed_plugins.json"),
                 {"version": 2, "plugins": places})

    def session(self, *records: dict[str, object], name: str = "one", where: str | None = None,
                sidecar: str = "", version: str = TRIED_ON) -> str:
        """One stored transcript: an opening request, then these records."""
        # A store made after a reading in the same process is otherwise not seen: which stores a
        # project has is remembered for the length of a run.
        day_log.working_copies.cache_clear()
        day_log.session_stores.cache_clear()
        ran_in = where or self.root
        store = os.path.join(self.home, "projects", re.sub(r"[^A-Za-z0-9]", "-", ran_in))
        path = os.path.join(store, f"{name}.jsonl")
        if sidecar:
            path = os.path.join(store, name, "subagents", sidecar)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        opening: dict[str, object] = {"type": "assistant", "message": {"content": []}}
        with open(path, "w", encoding="utf-8") as handle:
            for record in (opening, *records):
                stamped = {"cwd": ran_in, "timestamp": STAMP, "version": version, **record}
                handle.write(json.dumps(stamped) + "\n")
            handle.write('{"torn": ')
        return path


def listed(*displays: str, plugins: tuple[str, ...] = (),
           tool: str = "lookup") -> list[dict[str, object]]:
    """The records a session opens with: these servers' tools and these plugins' skills."""
    names = [f"{TOOL}{as_prefix(one)}__{tool}" for one in displays]
    skills = "\n".join(f"- {one}:do: Does what {one} does." for one in plugins)
    return [
        {"type": "attachment", "attachment": {
            "type": "deferred_tools_delta", "addedNames": names, "pendingMcpServers": []}},
        {"type": "attachment", "attachment": {
            "type": "mcp_instructions_delta", "addedNames": list(displays),
            "addedBlocks": ["How this server is used. " * 4 for _ in displays]}},
        {"type": "attachment", "attachment": {"type": "skill_listing", "content": skills}}]


def called(name: str, **given: str) -> dict[str, object]:
    """One call, a marker in its arguments; its result is `answered()`."""
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": name, "input": {**given, "text": MARKER}}]}}


def answered() -> dict[str, object]:
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "content": f"mcp__ {MARKER}"}]}}


def two_of_each(base: str) -> Planted:
    """One uncalled and one called of a server and of a plugin: the shape both roles are held to."""
    planted = Planted(base)
    planted.plugins("idle", "busy")
    planted.session(*listed("Quiet Notes", "Loud Notes", plugins=("idle", "busy")),
                    called(f"{TOOL}Loud_Notes__lookup"), called("Skill", skill="busy:do"),
                    answered())
    return planted


@contextlib.contextmanager
def harness_at(home: str) -> Iterator[None]:
    """The harness's directory relocated for the block, and no git configuration of a person's."""
    placed = {load.CONFIG_DIR: home, "GIT_CONFIG_GLOBAL": os.devnull, "XDG_CONFIG_HOME": home}
    was = {name: os.environ.get(name) for name in placed}
    os.environ.update(placed)
    try:
        yield
    finally:
        for name, before in was.items():
            if before is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = before


def with_calendars(planted: Planted, value: str, private: bool = False,
                   tree_dir: str | None = None) -> None:
    """The shipped example as this project's configuration, with calendars named in it."""
    import yaml  # noqa: PLC0415 -- the suite's own

    with open(os.path.join(config.EXAMPLES, "github-issues.yaml"), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    stated = config.as_block(config.as_value(loaded))
    evidence = config.as_block(config.as_block(stated.get("day_log")).get("evidence"))
    named: list[config.Value] = [value]
    evidence["calendars"] = named
    if private:
        evidence.pop("calendars")
        stated["private"] = {"carrier": "file", "source": "private.yaml", "keys": [CALENDARS]}
        with open(os.path.join(planted.root, "private.yaml"), "w", encoding="utf-8") as handle:
            handle.write(f"{CALENDARS}: [{value}]\n")
    if tree_dir is not None:
        config.as_block(stated.get("branch_model"))["tree_dir"] = tree_dir
    dumped: object = yaml.safe_dump(stated, sort_keys=False, allow_unicode=True)
    with open(os.path.join(planted.root, ".claude", "mjolnir.yaml"), "w",
              encoding="utf-8") as handle:
        handle.write(str(dumped))


def _ids(reading: Reading) -> list[str]:
    return [one["id"] for one in reading["proposals"]]


def _verdicts(reading: Reading) -> dict[str, str]:
    return {one["name"]: one["verdict"] for one in reading["things"]}


def every_file(place: str) -> dict[str, bytes]:
    """Every file under `place`, by its bytes: what a run that writes nothing leaves the same."""
    found: dict[str, bytes] = {}
    for where, _, names in os.walk(place):
        for name in names:
            path = os.path.join(where, name)
            found[path] = _bytes_of(path) or b""
    return found


def self_test() -> int:
    """Hold the reading and the write to what the surface states of them."""
    problems: list[str] = []

    def check(what: str, ok: bool) -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {what}")
        if not ok:
            problems.append(what)

    def arm(body: Callable[[str], None]) -> None:
        with tempfile.TemporaryDirectory() as base:
            with harness_at(os.path.join(os.path.realpath(base), "harness")):
                body(base)

    def of_each(base: str) -> None:
        planted = two_of_each(base)
        found = read(planted.root)
        said = "\n".join(lines(found))
        check("an uncalled server and plugin are proposed, and the called ones are not",
              _ids(found) == ["plugin:idle@market", "server:Quiet Notes"])
        check("the called two are read as called", _verdicts(found) == {
            "idle@market": UNCALLED, "busy@market": CALLED,
            "Quiet Notes": UNCALLED, "Loud Notes": CALLED})
        check("the wording carries what it rests on and never says unused",
              "no call found in 1 session(s) since 2026-01-05" in said and "unused" not in said)
        check("each uncalled one carries a floor cost",
              all(one["tokens"] for one in found["things"]))
        check("a call's arguments and result are nowhere in the reading",
              MARKER not in json.dumps(found) and MARKER not in said)

    def unread(base: str) -> None:
        planted = Planted(base)
        planted.plugins("idle")
        found = read(planted.root)
        check("no stored transcript is unread, with nothing proposed",
              found["state"] == UNREAD and not found["proposals"]
              and lines(found)[0].startswith("unread"))

    def layers(base: str) -> None:
        planted = Planted(base)
        planted.plugins("one", "two", "three")
        planted.put(os.path.join(planted.root, PROJECT_SETTINGS),
                    {PLUGINS_ON: {"one@market": False, "two@market": False}})
        planted.put(planted.local(), {PLUGINS_ON: {"two@market": True}})
        planted.session(*listed(plugins=("one", "two", "three")))
        check("local settings win over the project's, and those over the user's",
              sorted(_verdicts(read(planted.root))) == ["three@market", "two@market"])
        with open(planted.local(), "w", encoding="utf-8") as handle:
            handle.write("{ not json")
        found = read(planted.root)
        check("a settings file that does not parse withholds every proposal, by path",
              found["state"] == WITHHELD and not found["proposals"]
              and planted.local() in " ".join(lines(found)))

    def elsewhere(base: str) -> None:
        planted = Planted(base)
        planted.plugins("helped", "treed", "flowed", "idle")
        planted.session(*listed("Sibling Notes", plugins=("helped", "treed", "flowed", "idle")))
        planted.session(called("Agent", subagent_type="helped:worker"), sidecar="agent-a.jsonl")
        planted.session(called("Skill", skill="flowed:do"),
                        sidecar=os.path.join("workflows", "wf_1", "agent-b.jsonl"))
        planted.session(called("Skill", skill="treed:do"),
                        where=planted.root + "/.claude/worktrees/items/9-gone")
        planted.session(called(f"{TOOL}Sibling_Notes__lookup"), where=planted.root + "-two")
        found = _verdicts(read(planted.root))
        check("a call only a subagent made counts", found["helped@market"] == CALLED)
        check("and one only a workflow's agent made", found["flowed@market"] == CALLED)
        with_calendars(planted, "a-calendar", tree_dir="../trees")
        planted.session(called("Skill", skill="idle:do"),
                        where=os.path.join(planted.base, "trees", "9-gone"))
        check("and one made in a removed tree kept beside the checkout",
              _verdicts(read(planted.root))["idle@market"] == CALLED)
        check("a call made in a tree since removed counts", found["treed@market"] == CALLED)
        check("a sibling project's call does not", found["Sibling Notes"] == UNCALLED)

    def shut(base: str) -> None:
        planted = two_of_each(base)
        path = planted.session(called("Skill", skill="idle:do"),
                               where=planted.root + "/.claude/worktrees/items/9-gone")
        # A directory in its place, which no reader opens whoever runs the suite.
        os.unlink(path)
        os.mkdir(path)
        found = read(planted.root)
        check("a removed tree's transcript that will not open withholds every proposal",
              found["state"] == WITHHELD and not found["proposals"])

    def ways_of_use(base: str) -> None:
        planted = Planted(base)
        planted.plugins("typed", "served", "marked", "bare")
        typed: dict[str, object] = {"type": "user", "message": {
            "content": "<command-name>/typed:go</command-name>"}}
        planted.session(
            *listed("Read Notes", "plugin:served:api", plugins=("typed", "served", "bare")),
            typed, called(f"{TOOL}plugin_served_api__lookup"), called("Skill", skill="do"),
            called("ReadMcpResourceTool", server="Read Notes"),
            {"type": "assistant", "attributionPlugin": "marked", "message": {"content": []}})
        found = read(planted.root)
        check("a typed command, a plugin's own server, an attribution, a bare skill name and a "
              "resource read are each a use", set(_verdicts(found).values()) == {CALLED})
        check("and a plugin's own server is not listed apart from it",
              "plugin:served:api" not in _verdicts(found))

    def hooked(base: str) -> None:
        planted = Planted(base)
        planted.plugins("hooky", "novel", "lost", "persona")
        planted.put(os.path.join(planted.base, "installed", "persona", "settings.json"),
                    {"agent": "guide"})
        os.makedirs(os.path.join(planted.base, "installed", "hooky", "hooks"))
        planted.put(os.path.join(planted.base, "installed", "novel", ".claude-plugin",
                                 "plugin.json"), {"name": "novel", "widgets": []})
        os.rename(os.path.join(planted.base, "installed", "lost"),
                  os.path.join(planted.base, "installed", "moved"))
        planted.session(*listed(plugins=("hooky", "novel", "lost", "persona")))
        found = read(planted.root)
        check("a plugin with hooks, settings, an unknown part or no readable place is not "
              "readable and never proposed", set(_verdicts(found).values()) == {NOT_READABLE}
              and not found["proposals"] and "its use is not readable" in "\n".join(lines(found)))

    def calendar(base: str) -> None:
        for number, private in enumerate((False, True)):
            planted = Planted(os.path.join(base, str(number)))
            with harness_at(planted.home):
                planted.plugins("idle")
                with_calendars(planted, MARKER, private)
                planted.session(
                    *listed("claude.ai Dates", tool="list_events"), *listed("claude.ai Notes"))
                found = read(planted.root)
                where = "private" if private else "tracked"
                check(f"a calendar named in the {where} file holds back what may answer it",
                      _verdicts(found)["claude.ai Dates"] == HELD
                      and _ids(found) == ["plugin:idle@market", "server:claude.ai Notes"])
                check(f"and the {where} calendar's own name is nowhere in the reading",
                      MARKER not in json.dumps(found))
                planted.session(*listed("claude.ai Notes", "Other Notes"))
                found = read(planted.root)
                check(f"where no server is recognised as the {where} calendar's, none is proposed",
                      _ids(found) == ["plugin:idle@market"])
                planted.session(*listed("plugin:idle:api", plugins=("idle",)))
                check(f"nor, with the {where} calendar, a plugin carrying a server",
                      not _ids(read(planted.root)))
                planted.put(os.path.join(planted.base, "installed", "idle", MCP_FILE), {})
                planted.session(*listed("claude.ai Dates", plugins=("idle",), tool="list_events"))
                check(f"nor, with the {where} calendar, one whose server no session listed",
                      not _ids(read(planted.root)))
        with open(os.path.join(planted.root, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write("tracker: [\n")
        with harness_at(planted.home):
            found = read(planted.root)
        check("a configuration the reader refuses withholds every proposal",
              found["state"] == WITHHELD and not found["proposals"])

    def connectors(base: str) -> None:
        planted = Planted(base)
        planted.session(*listed("claude.ai One", "claude.ai Two"))
        found = read(planted.root)
        check("uncalled connectors are one proposal first, then each alone", _ids(found) == [
            ALL_CONNECTORS, "server:claude.ai One", "server:claude.ai Two"])
        check("and it says one added later is off too", "added to the account later" in
              "\n".join(lines(found)))
        planted.session(*listed("claude.ai One", "claude.ai Two"),
                        called(f"{TOOL}claude_ai_Two__lookup"))
        check("with one of them called, only the other is proposed",
              _ids(read(planted.root)) == ["server:claude.ai One"])
        planted.put(planted.local(), {SERVERS_OFF: [{"serverName": "claude.ai One"}]})
        found = read(planted.root)
        check("a server already denied is not listed", "claude.ai One" not in _verdicts(found))
        os.utime(planted.local(), (0, 0))
        check("a setting a later session did not honour is said",
              any("did not take" in note for note in read(planted.root)["notes"]))
        planted.put(planted.local(), {CONNECTORS_OFF: True})
        check("with every connector off, none is listed", not read(planted.root)["things"])
        os.unlink(planted.local())
        planted.session(*listed("claude.ai A & B", "claude.ai A"),
                        called(f"{TOOL}claude_ai_A___B__lookup"))
        check("a call to a server whose name respells to `__` is that server's alone",
              _verdicts(read(planted.root)) == {
                  "claude.ai A": UNCALLED, "claude.ai A & B": CALLED})
        old = planted.session(called(f"{TOOL}claude_ai_Three__lookup"), name="old")
        os.utime(old, (1, 1))
        for number in range(LISTINGS_READ):
            planted.session(*listed("claude.ai One", "claude.ai Two"),
                            name="one" if not number else f"new{number}")
        check("a called connector no recent session listed keeps every one from one switch",
              _ids(read(planted.root)) == ["server:claude.ai One", "server:claude.ai Two"])
        planted.session(*listed("claude.ai One"), version="0.0.1")
        check("a harness version the settings were not tried on is said",
              any("0.0.1" in note for note in read(planted.root)["notes"]))

    def pending(base: str) -> None:
        planted = Planted(base)
        waiting: dict[str, object] = {"type": "attachment", "attachment": {
            "type": "deferred_tools_delta", "addedNames": [f"{TOOL}Nameless__x"],
            "pendingMcpServers": ["Slow Notes"]}}
        planted.session(waiting)
        found = read(planted.root)
        check("a server still connecting is listed, its cost not readable",
              _ids(found) == ["server:Slow Notes"] and found["proposals"][0]["tokens"] is None
              and "cost not readable" in "\n".join(lines(found)))
        check("one whose exact name was not read is listed and not proposed",
              _verdicts(found)["Nameless"] == UNCALLED)

    def unlisted(base: str) -> None:
        planted = Planted(base)
        planted.session(called(f"{TOOL}Loud_Notes__lookup"))
        check("with no session storing what it was handed, the servers are said unread",
              "which servers are enabled went unread" in lines(read(planted.root))[0])

    def tracked(base: str) -> None:
        planted = two_of_each(base)
        _git(planted.root, "init", "-q")
        check("an unignored local file is said",
              any("not ignored" in note for note in read(planted.root)["notes"]))
        planted.put(planted.local(), {})
        _git(planted.root, "add", "-f", LOCAL_SETTINGS)
        found = read(planted.root)
        check("a tracked local file is never proposed as the place",
              not found["proposals"] and any("git tracks" in note for note in found["notes"]))
        before = _bytes_of(planted.local())
        wrote = switch_off(planted.root, ["plugin:idle@market"])
        check("nor written", not wrote["holds"] and _bytes_of(planted.local()) == before)

    def worktree(base: str) -> None:
        planted = two_of_each(base)
        _git(planted.root, "init", "-q")
        _git(planted.root, "-c", "user.name=t", "-c", "user.email=t", "commit",
             "-q", "--allow-empty", "-m", "base")
        tree = os.path.join(planted.base, "linked")
        _git(planted.root, "worktree", "add", "-q", tree)
        check("a linked worktree's local settings are the main checkout's",
              settings_file(tree) == planted.local())
        planted.put(os.path.join(tree, LOCAL_SETTINGS), {PLUGINS_ON: {"idle@market": False}})
        check("one left in the tree is still read",
              "idle@market" not in _verdicts(read(tree)))

    def writing(base: str) -> None:
        planted = two_of_each(base)
        kept: dict[str, object] = {
            "outputStyle": "Plain", PLUGINS_ON: {"other@market": True},
            SERVERS_OFF: [{"serverName": "Old"}], "z": "é"}
        planted.put(planted.local(), kept)
        planted.put(os.path.join(planted.root, PROJECT_SETTINGS), {"theme": "dark"})
        os.chmod(planted.local(), 0o640)
        before = every_file(planted.base)
        read(planted.root)
        check("the reading writes nothing", every_file(planted.base) == before)
        wrote = switch_off(planted.root, ["plugin:idle@market", "plugin:busy@market"])
        check("one id nobody proposed refuses the whole write",
              not wrote["holds"] and every_file(planted.base) == before)
        both = ["plugin:idle@market", "server:Quiet Notes"]
        wrote = switch_off(planted.root, both)
        after = every_file(planted.base)
        stated = _json_file(planted.local()) or {}
        check("accepted ids change the local file alone", wrote["changed"] == both and {
            path for path in after if after[path] != before.get(path)} == {planted.local()})
        check("its other keys, entries, order and mode are kept",
              list(stated) == list(kept) and stated["z"] == "é"
              and stated[PLUGINS_ON] == {"other@market": True, "idle@market": False}
              and stated[SERVERS_OFF] == [{"serverName": "Old"}, {"serverName": "Quiet Notes"}]
              and os.stat(planted.local()).st_mode & 0o777 == 0o640)
        again = switch_off(planted.root, both)
        check("a second run leaves the same bytes", again["holds"] and not again["changed"]
              and every_file(planted.base) == after)
        check("and what was switched off is proposed no more", not _ids(read(planted.root)))
        moved = planted.local() + ".kept"
        os.rename(planted.local(), moved)
        os.symlink(moved, planted.local())
        check("a symbolic link is not written through",
              not switch_off(planted.root, both)["holds"] and _bytes_of(moved) == after[
                  planted.local()])

    def absent(base: str) -> None:
        planted = two_of_each(base)
        wrote = switch_off(planted.root, ["server:Quiet Notes"])
        check("a local file that is not there is made with the one key", wrote["holds"]
              and _json_file(planted.local()) == {SERVERS_OFF: [{"serverName": "Quiet Notes"}]})

    for body in (of_each, unread, layers, elsewhere, shut, ways_of_use, hooked, calendar,
                 connectors, pending, unlisted, tracked, worktree, writing, absent):
        arm(body)
    print()
    if problems:
        print(f"{len(problems)} of what this reading claims does not hold.")
        return 1
    print("Every property this reading claims holds.")
    return 0


def _entry() -> int:
    """The answer this call gives, by the flag it carries."""
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    print(__doc__)
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, _entry))
