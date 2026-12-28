#!/usr/bin/env python3
"""Can this procedure replace a target project's loop today, and what is missing where it cannot.

The answer is not one fact, so this prints four per project and never averages them:

  **Resolution** -- does the plugin resolve in that project at all: the registration machine-wide
  at user scope, and the project's own settings turning it on or off again. Read for the optional
  second plugin too, which counts against a project only where its own file asks for it.

  **Configuration** -- is there a `.claude/mjolnir.yaml` the shared reader accepts. A project
  with none is not configured; a candidate file named on the invocation is validated against the
  project's own skills root without writing anything into that project.

  **The tracker** -- asked through a `Port` rather than read off the registry, so the three
  states § 3 keeps apart stay apart: an adapter registered for this kind, the trackerless
  adapter, and an adapter nobody has built yet. ⛔ Every other tracker reading this check takes
  goes through the same port and names no tracker either -- the blocker closure and each adapter
  work item included.

  **The roles** -- what the project carries today against what this toolkit ships. Both sides are
  enumerated from the trees rather than declared, because a count maintained by hand is the thing
  that goes stale first. Carriers are skills, commands *and* hooks (§ 7): a sweep of skill
  directories alone undercounts one target by six roles.

⛔ Which projects to check is an **argument, never a value in this tree**, and so is everything
else about them -- the tracker kind, the adapter work item, the migration's roots, a drafted
configuration, and the map that says what a carrier on that project's disk is. So this file names
no project, no directory and no tracker, and a list nobody passed is reported as exactly that
rather than resolving to nothing and reading as ready.

  adoption.py <path>[:<kind>] ... [--carriers <file>] [--adapter-item <kind>=<n>]
              [--migration-items 1,2] [--candidate <name>=<file>] [--no-host]

⛔ What *this toolkit* ships is classified the other way round: each carrier declares its own
class beside itself, a skill in its own `SKILL.md` and a hook in its own script, so the change
that ships a carrier cannot ship it unclassified. Nothing in this directory lists them.

⛔ Nothing here writes to a target project, and nothing writes to this repository.

Exit status: 0 every target ready -- 1 at least one is not -- 2 something could not be
established, which is a different answer from "not ready" and is never folded into it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import IO, Callable, Optional, TypedDict

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_ROOT = os.path.dirname(os.path.dirname(SKILL_DIR))
PLUGIN_SCRIPTS = os.path.join(PLUGIN_ROOT, "scripts")
VOCABULARY = os.path.join(SKILL_DIR, "vocabulary.yaml")

# The tree the plugin is served from, used for one label and nothing else. ⚠️ Not the project
# this role is running in: that is the skills root below, and the two are the same directory only
# when the check is run from the repository the plugin is served out of.
PLUGIN_TREE = os.path.dirname(os.path.dirname(PLUGIN_ROOT))

# § 1's skills root -- the project this role was invoked in, which is where its own configuration
# is read from. ⛔ Not derived from this file's path: a carrier under a plugin resolves the plugin
# wherever it is installed, and the project whose backlog carries the work items below is the one
# the person ran the check in.
SKILLS_ROOT = os.getcwd()

# The reader and the port are imported rather than reimplemented: this check must report what a
# role would actually get, and a second implementation of either would report what it believes.
sys.path.insert(0, PLUGIN_SCRIPTS)
try:
    import config  # noqa: E402
    import documents  # noqa: E402
    import local_checks  # noqa: E402
    import _ports as port  # noqa: E402
    import session_start  # noqa: E402
    import yaml  # noqa: E402
except ModuleNotFoundError as error:  # pragma: no cover - environment, not logic
    sys.exit(f"adoption.py cannot import what it measures with: {error}")

# Where a project's own configuration sits, and where the loop's carriers sit under it. Both are
# the harness's layout rather than this check's choice.
CONFIG_PATH = os.path.join(".claude", "mjolnir.yaml")
SETTINGS = ["settings.json", "settings.local.json"]
PLUGIN_ID = "mjolnir@mjolnir"
# The second plugin of the same marketplace, carrying the workflow scripts the orchestrators run
# (§ 50 → Where the workflow ships). ⛔ Optional: it counts against a project only where that
# project states `workflow` for one of the keys whose value starts a workflow by name: an item's
# pipeline (§ 50) or a grouping's chain (§ 51).
ORCHESTRATION_ID = "mjolnir-orchestration@mjolnir"
WORKFLOW_VALUE = "workflow"
WORKFLOW_KEYS = ("orchestration.item", "orchestration.milestone")

# A carrier root, and how a carrier is named inside it. A skill is a directory holding SKILL.md;
# a command is a markdown file; a hook is an executable file -- and a hook is also registered in
# settings, which is the only place a hook with no file of its own is visible.
SKILLS_DIR = "skills"
COMMANDS_DIR = "commands"
HOOKS_DIR = "hooks"

# ⛔ The heading states no count and this check reads none out of it. The surface rules that the
# role list carries no count anywhere -- not in its own heading, not on the front page, not in a
# document beside it -- so the paragraph under the heading is the only statement of the loop's size
# there is, and a word read out of the heading would be this check asking for the restatement the
# surface forbids. ⚠️ The heading is still what locates the paragraph, which is why it is matched
# at all.
LOOP_HEADING = re.compile(r"^##\s+The loop\s*$", re.MULTILINE)

# How a carrier declares what it is, in its own file.
#
# ⛔ The skill form is read **inside a fenced yaml block** and not anywhere in the file. At the
# start of a markdown line `# carrier: start` is a level-one heading, so a form matched loose
# would read a heading as a declaration and a declaration in prose as one too -- and the fence is
# the device the surface itself uses for the same purpose.
FENCE = re.compile(r"^```yaml\s*$(?P<body>.*?)^```\s*$", re.MULTILINE | re.DOTALL)
FENCED_CARRIER = re.compile(r"^#\s*carrier:\s*(?P<word>[A-Za-z_][\w-]*)\s*$", re.MULTILINE)
HOOK_CARRIER = re.compile(
    r"^CARRIER_CLASS\s*=\s*[\"'](?P<word>[A-Za-z_][\w-]*)[\"']\s*$", re.MULTILINE)


class CannotEstablish(Exception):
    """Something this check reads did not have the shape it reads for."""


class Target(TypedDict):
    """One project named on the invocation."""

    name: str
    dir: str
    kind: Optional[str]


class Shipped(TypedDict):
    """What this toolkit ships, split by each carrier's own word."""

    roles: dict[str, list[str]]
    classes: dict[str, list[str]]
    problems: list[str]


class Carried(TypedDict):
    """What a target carries, split by the invocation's map."""

    roles: dict[str, list[str]]
    classes: dict[str, list[str]]
    unclassified: list[str]
    ambiguous: dict[str, list[str]]
    partial: dict[str, str]


class Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    projects: list[str]
    carriers: Optional[str]
    adapter_item: list[str]
    migration_items: str
    candidate: list[str]
    no_host: bool
    self_test: bool


def json_value(handle: IO[str]) -> config.Value:
    """A JSON document read off `handle`, typed as a configuration value."""
    loaded: object = json.load(handle)
    return config.as_value(loaded)


def yaml_value(handle: IO[str]) -> config.Value:
    """A YAML document read off `handle`, typed as a configuration value."""
    loaded: object = yaml.safe_load(handle)
    return config.as_value(loaded)


def mapping(value: object) -> dict[str, object]:
    """`value` where it is a mapping, else an empty one -- for a port's untyped answer."""
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def listed(value: object) -> list[object]:
    """`value` where it is a list, else an empty one -- for a port's untyped answer."""
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def words_of(value: config.Value) -> list[str]:
    """The words a vocabulary entry names: a mapping's keys, or a list's strings."""
    if isinstance(value, dict):
        return list(value)
    return config.as_texts(value)


def readings_of(value: config.Value) -> list[str]:
    """The readings an `ambiguous:` entry lists, each as text."""
    if isinstance(value, str):
        return list(value)
    if isinstance(value, dict):
        return list(value)
    return [str(one) for one in config.as_list(value)]


# --- the invocation, which is where every project value comes from ----------


def parse_project(argument: str) -> Target:
    """One target from one argument: `<path>` or `<path>:<kind>`.

    The name is the directory's own basename rather than a label somebody chose, so nothing has
    to be declared twice. ⚠️ The kind is optional and the colon form is only read as one when
    the tail carries no separator -- a path with a colon in it is a path, and a project that has
    written its own configuration needs no kind here at all, since the reader supplies it.
    """
    path = argument
    kind_word: Optional[str] = None
    if ":" in argument:
        head, tail = argument.rsplit(":", 1)
        if head and os.sep not in tail:
            path, kind_word = head, tail or None
    path = os.path.abspath(os.path.expanduser(path))
    return {"name": os.path.basename(path.rstrip(os.sep)), "dir": path, "kind": kind_word}


def parse_pair(argument: str, what: str) -> tuple[str, str]:
    """A `key=value` argument, refused rather than half-read when it carries no `=`."""
    if "=" not in argument:
        raise SystemExit(f"{what} wants `<key>=<value>`, and `{argument}` carries no `=`")
    key, value = argument.split("=", 1)
    return key.strip(), value.strip()


def read_carrier_map(path: str | None) -> config.Block:
    """The map that says what a carrier on a *target's* disk is, which arrives on the invocation.

    ⛔ Absent is not empty. With no map passed, nothing can say what any carrier a project holds
    is, so the role axis of every target is unestablished and says so -- never a project carrying
    no roles, which is § 2's absence-of-signal rule arriving where the permissive reading is a
    migration declared done.
    """
    if path is None:
        return {}
    if not os.path.isfile(path):
        raise SystemExit(f"--carriers names `{path}`, which is not a file")
    with open(path, encoding="utf-8") as handle:
        declared = config.as_block(yaml_value(handle))
    carriers = declared.get("carriers")
    if not isinstance(carriers, dict):
        raise SystemExit(
            f"--carriers wants a mapping under `carriers:`, and `{path}` carries none")
    return carriers


# --- the surface, held against the declaration ------------------------------


def loop_role_count(surface_text: str) -> int:
    """The loop's size as the surface states it: the phrases of the list under the heading.

    ⛔ One statement and not two, which is the surface's own rule rather than a reading dropped
    for convenience: the list carries no count, so the paragraph is the whole of what this list
    can be held against. ⚠️ A paragraph that no longer separates its roles with `·` reads as a
    loop of one and is refused here rather than being reported as a disagreement, which is the
    shape a reworded list arrives in.
    """
    match = LOOP_HEADING.search(surface_text)
    if not match:
        raise CannotEstablish(
            "schema.md no longer carries a `## The loop` heading, so the role vocabulary in "
            "vocabulary.yaml is held to nothing."
        )

    rest = surface_text[match.end():].lstrip("\n")
    paragraph = []
    for line in rest.split("\n"):
        if not line.strip():
            break
        paragraph.append(line.strip())
    phrases = " ".join(paragraph).split("·")
    if len(phrases) < 2:
        raise CannotEstablish(
            "the paragraph under schema.md's `## The loop` heading separates no roles with `·`, "
            "so the role vocabulary in vocabulary.yaml is held to nothing."
        )
    return len(phrases)


# --- what this toolkit ships, and what each shipped carrier says it is ------


def shipped_carriers(plugin_root: str = PLUGIN_ROOT) -> list[tuple[str, str]]:
    """Every carrier this toolkit ships, as `(kind, name)`, each one once.

    Enumerated from the plugin tree. A role is shipped when something here carries it, which is
    not the same question as whether its work item is closed.

    ⛔ Deduplicated, and the duplicates are the hooks: one script registered on five events is one
    carrier, and a list that repeated it named the same thing five times in the report and
    classified it five times over.
    """
    found: list[tuple[str, str]] = []
    skills = os.path.join(plugin_root, SKILLS_DIR)
    if os.path.isdir(skills):
        for name in sorted(os.listdir(skills)):
            if os.path.isfile(os.path.join(skills, name, "SKILL.md")):
                found.append(("skill", name))

    commands = os.path.join(plugin_root, COMMANDS_DIR)
    if os.path.isdir(commands):
        for name in sorted(os.listdir(commands)):
            if name.endswith(".md"):
                found.append(("command", name[:-3]))

    hooks = os.path.join(plugin_root, HOOKS_DIR, "hooks.json")
    if os.path.isfile(hooks):
        with open(hooks, encoding="utf-8") as handle:
            declared = config.as_block(json_value(handle))
        for event, matchers in config.as_block(declared.get("hooks")).items():
            for matcher in config.as_blocks(matchers):
                for entry in config.as_blocks(matcher.get("hooks")):
                    found.append(("hook", hook_stem(entry, event)))
    return sorted(set(found))


def hook_stem(entry: config.Block, event: str) -> str:
    """What a hook entry is named by, which is the script it runs and not the interpreter.

    ⚠️ The carrier is the script, and the script can sit in `args` rather than in `command` --
    reading `command` alone names every hook after whatever runs it.
    """
    tokens = [config.as_text(entry.get("command"))] + config.as_texts(entry.get("args"))
    for token in reversed([t for t in tokens if t]):
        base = os.path.basename(token)
        if "/" in token and "." in base:
            return os.path.splitext(base)[0]
    return os.path.splitext(os.path.basename(tokens[0]))[0] if tokens[0] else event


def declaration_file(kind: str, name: str, plugin_root: str) -> str:
    """Which of this toolkit's own files a shipped carrier declares itself in."""
    if kind == "skill":
        return os.path.join(plugin_root, SKILLS_DIR, name, "SKILL.md")
    if kind == "command":
        return os.path.join(plugin_root, COMMANDS_DIR, f"{name}.md")
    return os.path.join(plugin_root, "scripts", f"{name}.py")


def shipped_word(kind: str, name: str, plugin_root: str = PLUGIN_ROOT) -> str:
    """The one word a shipped carrier declares about itself, read from its own file.

    ⛔ Raises rather than returning a default. A carrier whose file says nothing is the state the
    central table used to hide: the role it carries would read as a role that does not exist, and
    that is the one error this check must not make.

    ⛔ And two declarations in one file raise as well. A file saying two things is not a file
    saying the first of them, and picking one would be this reader choosing which.
    """
    path = declaration_file(kind, name, plugin_root)
    if not os.path.isfile(path):
        raise CannotEstablish(
            f"`{name}` ({kind}) is shipped, and the file it would declare itself in is not "
            f"there: {os.path.relpath(path, plugin_root)}"
        )
    with open(path, encoding="utf-8") as handle:
        text = handle.read()

    if kind == "hook":
        words = [m.group("word") for m in HOOK_CARRIER.finditer(text)]
    else:
        words = [
            m.group("word")
            for fence in FENCE.finditer(text)
            for m in FENCED_CARRIER.finditer(fence.group("body"))
        ]

    if not words:
        raise CannotEstablish(
            f"`{name}` ({kind}) is shipped and declares no class in its own file. The change "
            "that ships a carrier declares it there, by schema.md § Whether a project can adopt "
            "this procedure at all → Which carriers are classified, and where."
        )
    if len(set(words)) > 1:
        raise CannotEstablish(
            f"`{name}` ({kind}) declares {len(set(words))} different classes in one file "
            f"({', '.join(sorted(set(words)))}), so nothing there says which it is."
        )
    return words[0]


def classify_shipped(carriers: list[tuple[str, str]], roles: list[str], classes: set[str],
                     plugin_root: str = PLUGIN_ROOT) -> Shipped:
    """Split what this toolkit ships into roles and non-role classes, by each carrier's own word.

    ⛔ There is no map here and no fallback. Every carrier answers for itself or is reported, and
    what cannot be read is a finding rather than a gap in the toolkit.
    """
    found: dict[str, list[str]] = {}
    other: dict[str, list[str]] = {}
    problems: list[str] = []
    for kind, name in carriers:
        label = f"{name} ({kind})"
        try:
            word = shipped_word(kind, name, plugin_root)
        except CannotEstablish as error:
            problems.append(str(error))
            continue
        if word in roles:
            found.setdefault(word, []).append(label)
        elif word in classes:
            other.setdefault(word, []).append(label)
        else:
            problems.append(
                f"`{name}` ({kind}) declares `{word}`, which is neither one of the "
                f"{len(roles)} roles the loop states nor one of the {len(classes)} classes "
                "vocabulary.yaml closes. A word nothing declares reads as a role that does not "
                "exist, in both directions at once."
            )
    return {"roles": found, "classes": other, "problems": problems}


# --- what a project carries -------------------------------------------------


def project_carriers(claude_dir: str) -> list[tuple[str, str]]:
    """Every carrier a project carries today, across all three carrier kinds."""
    found: list[tuple[str, str]] = []
    skills = os.path.join(claude_dir, SKILLS_DIR)
    if os.path.isdir(skills):
        for name in sorted(os.listdir(skills)):
            path = os.path.join(skills, name)
            if os.path.isfile(os.path.join(path, "SKILL.md")):
                found.append(("skill", name))
            elif os.path.isfile(path) and name.endswith(".md"):
                # A loose document in a carrier root is not a carrier. It is still reported,
                # because something in a carrier root that nothing classifies is a finding.
                found.append(("loose", name[:-3]))

    commands = os.path.join(claude_dir, COMMANDS_DIR)
    if os.path.isdir(commands):
        for name in sorted(os.listdir(commands)):
            if name.endswith(".md"):
                found.append(("command", name[:-3]))

    hooks = os.path.join(claude_dir, HOOKS_DIR)
    if os.path.isdir(hooks):
        for name in sorted(os.listdir(hooks)):
            if os.path.isfile(os.path.join(hooks, name)):
                found.append(("hook", os.path.splitext(name)[0]))
    return found


def registered_hook_matchers(claude_dir: str) -> int:
    """How many hooks the harness is actually running for this project.

    Counted from settings rather than from the hooks directory, because one of these projects
    registers hooks it keeps no file for -- so the directory listing is not the population.
    """
    total = 0
    for name in SETTINGS:
        path = os.path.join(claude_dir, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = config.as_block(json_value(handle))
        except (json.JSONDecodeError, OSError):
            continue
        hooks = data.get("hooks")
        if isinstance(hooks, dict):
            total += sum(len(v) for v in hooks.values() if isinstance(v, list))
    return total


def classify_carried(carriers: list[tuple[str, str]], carrier_map: config.Block) -> Carried:
    """Split a target's carrier list into roles, non-role classes, and what nothing classifies.

    ⛔ An `ambiguous:` entry lands in neither of the first two. A basename that can cover several
    roles (#14) is a name that answers nothing, and the two wrong readings are opposite and equally silent: counted as its
    first role, the report names the other two unshipped on a project that carries one of them;
    counted as all of them, it reports two roles covered that nothing there implements. So it is
    counted as none, and the caller turns it into "cannot establish" the way an unclassified
    carrier already is.
    """
    roles: dict[str, list[str]] = {}
    classes: dict[str, list[str]] = {}
    unclassified: list[str] = []
    ambiguous: dict[str, list[str]] = {}
    partial: dict[str, str] = {}
    for kind, name in carriers:
        entry = carrier_map.get(name)
        label = f"{name} ({kind})"
        if entry is None:
            unclassified.append(label)
        elif not isinstance(entry, dict) or not any(
                key in entry for key in ("role", "class", "ambiguous")):
            # ⛔ An entry that states none of the three is counted as no classification at all,
            # which is the same answer as no entry. ⚠️ Found by review on this change, reproduced:
            # the `else` arm read `entry["class"]` unconditionally, so a half-written entry --
            # `{}`, or one carrying only a `partial:` note -- came back as a `KeyError` traceback
            # and an exit status of 1, which every caller keying on the status reads as *not
            # ready*. ⛔ The map is a file a person maintains outside this repository, so a
            # half-written entry is the ordinary shape of its mistakes rather than an exotic one.
            unclassified.append(label)
        elif "ambiguous" in entry:
            ambiguous[label] = readings_of(entry["ambiguous"])
        elif "role" in entry:
            role = str(entry["role"])
            roles.setdefault(role, []).append(label)
            if entry.get("partial"):
                partial[role] = str(entry["partial"])
        else:
            classes.setdefault(str(entry["class"]), []).append(label)
    return {
        "roles": roles,
        "classes": classes,
        "unclassified": unclassified,
        "ambiguous": ambiguous,
        "partial": partial,
    }


def hold_carrier_map(carrier_map: config.Block, roles: list[str], classes: set[str]) -> list[str]:
    """Every word the invocation's map uses, against the two sets the surface closes.

    ⛔ Held because nothing else does. A misspelled `role:` was accepted silently, classified a
    carrier under a role that does not exist, and then reported the real role as unshipped -- a
    wrong NOT READY with no line anywhere saying why.

    ⚠️ One direction only, and an earlier form of this comment claimed both. An entry nothing
    ships and no project carries is stale data, and nothing holds that -- nor can anything hold it
    on this population: the projects are the invocation's argument, so an entry would read as
    stale whenever the one target carrying it is left off the list, a red keyed on the caller's
    list rather than on any tree.

    ⚠️ `ambiguous:` is held the same way and for the same reason. Its values are never compared
    against a shipped carrier, so a misspelling in one is quieter than a misspelling in `role:`:
    it would print a role the loop does not have as one of the readings a carrier may be, and
    nothing downstream would ever ask about it.
    """
    problems: list[str] = []
    for name in sorted(carrier_map):
        entry = carrier_map[name]
        if not isinstance(entry, dict):
            problems.append(
                f"the carrier map entry for `{name}` is not a mapping, so it states neither a "
                "role nor a class")
            continue
        for key in ("role", "ambiguous"):
            value = entry.get(key)
            if value is None:
                continue
            if not isinstance(value, (str, list, dict)):
                problems.append(
                    f"the carrier map gives `{name}` the value `{value}` in `{key}:`, which is "
                    "neither a role nor a list of roles."
                )
                continue
            for role in [value] if isinstance(value, str) else readings_of(value):
                if role in roles:
                    continue
                problems.append(
                    f"the carrier map puts `{name}` under the role `{role}` in `{key}:`, which "
                    f"is not one of the {len(roles)} the loop declares. A role nothing declares "
                    "reads as a role that does not exist, in both directions at once."
                )
        word = entry.get("class")
        if word is not None and word not in classes:
            problems.append(
                f"the carrier map puts `{name}` in the class `{word}`, which is not one of the "
                f"{len(classes)} vocabulary.yaml closes."
            )
    return problems


# --- the plugin's reach into a project --------------------------------------


def resolution(claude_dir: str, plugin_id: str = PLUGIN_ID) -> tuple[bool, str]:
    """Whether a plugin of this marketplace resolves in this project, and what says so.

    The registration this repository documents is a **directory source at user scope**, whose
    registry entry is machine-wide. Whether the plugin is enabled is read the way settings layer,
    the most local first: the project's `settings.local.json`, its `settings.json`, then user
    scope, and the first that states the plugin at all is the answer. ⚠️ So a project may turn a
    plugin on as well as off: reading the project only for a `false` reported a plugin enabled at
    project scope as not resolving.
    """
    cfg = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(
        os.path.expanduser("~"), ".claude")
    marketplaces = os.path.join(cfg, "plugins", "known_marketplaces.json")
    served: config.Value = None
    if os.path.isfile(marketplaces):
        with open(marketplaces, encoding="utf-8") as handle:
            entry = config.as_block(config.as_block(json_value(handle)).get("mjolnir"))
        served = entry.get("installLocation")
    if not served:
        return False, "no `mjolnir` marketplace is registered on this machine"

    tree = "the tree this check is running out of" if served == PLUGIN_TREE else served
    for name in reversed(SETTINGS):
        path = os.path.join(claude_dir, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                local = config.as_block(
                    config.as_block(json_value(handle)).get("enabledPlugins")).get(plugin_id)
        except (json.JSONDecodeError, OSError):
            continue
        if local is False:
            return False, f"disabled for this project in .claude/{name}"
        if local is True:
            return True, f"enabled for this project in .claude/{name}, directory source → {tree}"

    enabled: config.Value = None
    user_settings = os.path.join(cfg, "settings.json")
    if os.path.isfile(user_settings):
        with open(user_settings, encoding="utf-8") as handle:
            enabled = config.as_block(
                config.as_block(json_value(handle)).get("enabledPlugins")).get(plugin_id)
    if enabled is not True:
        return False, f"`{plugin_id}` is not enabled at user scope or for this project"

    return True, f"user scope, directory source → {tree}"


def orchestration_plugin(claude_dir: str, loaded: config.Config | None,
                         own_file: bool) -> tuple[bool, str]:
    """The second plugin's line: whether it resolves, and whether this project needs it.

    ⛔ Optional, and said so on the line whichever way it reads. Returns whether the project is
    short of it, which is true only where the project's own configuration states `workflow`
    for one of `WORKFLOW_KEYS` and the plugin does not resolve. ⚠️ A probe's configuration
    is the probe's statement and not the project's, so only the project's own file is read here,
    `loaded` being that file or None. ⛔ A file of its own that the reader refused
    (`own_file` with no `loaded`) is unestablished, never a file stating no value.
    """
    resolves, why = resolution(claude_dir, ORCHESTRATION_ID)
    here = ("yes — " if resolves else "no — ") + why
    if own_file and loaded is None:
        return False, (f"optional — {here}; whether this project needs it is unestablished: its "
                       "own configuration was refused, so what it states for "
                       + " and ".join(f"`{key}`" for key in WORKFLOW_KEYS) + " was not read")
    stated: config.Value = loaded.get("orchestration.item") if loaded is not None else None
    needing = [key for key in WORKFLOW_KEYS
               if loaded is not None and loaded.get(key) == WORKFLOW_VALUE]
    if needing:
        need = (f"this project states {' and '.join(f'`{k}: {WORKFLOW_VALUE}`' for k in needing)}"
                ", which starts a workflow by name from this plugin")
        if not resolves:
            return True, f"optional, and this project needs it: {here}; {need}"
        return False, f"optional, and this project needs it: {here}; {need}"
    reading = f"states `orchestration.item: {stated}`" if stated else "states no `orchestration.item`"
    needed_at = " or ".join(f"`{key}: {WORKFLOW_VALUE}`" for key in WORKFLOW_KEYS)
    return False, f"optional — {here}; needed only at {needed_at}, and this project {reading}"


def tracker_evidence(claude_dir: str) -> str:
    """What the project's own carriers name, so a declared tracker kind is falsifiable.

    ⚠️ A declaration nobody tests is a declaration nobody can be wrong about. This counts the
    tracker names appearing in the carriers themselves and prints them beside the declaration.
    """
    names = {
        "trello": "trello",
        "jira": "jira",
        "gh project": "github-projects",
        "gh issue": "github-issues",
    }
    counts: dict[str, int] = {}
    for root in (SKILLS_DIR, COMMANDS_DIR, HOOKS_DIR):
        base = os.path.join(claude_dir, root)
        for directory, _, files in os.walk(base):
            for name in files:
                path = os.path.join(directory, name)
                try:
                    with open(path, encoding="utf-8", errors="ignore") as handle:
                        text = handle.read().lower()
                except OSError:
                    continue
                for needle, kind in names.items():
                    hits = text.count(needle)
                    if hits:
                        counts[kind] = counts.get(kind, 0) + hits
    if not counts:
        return "no tracker named in any carrier"
    by_count: Callable[[tuple[str, int]], int] = lambda kv: -kv[1]
    return ", ".join(
        f"{kind} ×{n}" for kind, n in sorted(counts.items(), key=by_count)
    )


# The key a target's configuration must state to be ready, the reader's own name for it.
ALWAYS_LOADED_CEILING = config.ALWAYS_LOADED_CEILING


NOT_ESTABLISHED = "not established"


def several_roots(loaded: config.Config | None) -> list[str]:
    return loaded.root_keys if loaded is not None and len(loaded.root_keys) > 1 else []


def per_root(loaded: config.Config, what: str, said: Callable[[config.Config], list[str]],
             missed: list[str]) -> list[str]:
    if not several_roots(loaded):
        return said(loaded)
    out: list[str] = []
    for name in loaded.root_keys:
        try:
            out += [f"{name}: {one}" for one in said(loaded.root(name))]
        except (config.ConfigError, OSError) as error:
            why = config.refusal_text(error)
            out.append(f"{name}: {NOT_ESTABLISHED} — {why}")
            missed.append(f"{what} of the root `{name}`: {why}")
    return out


def total_lines(code_root: str, stated: config.Value, unread: str) -> list[str]:
    measured = documents.measure_always_loaded(
        code_root, config.as_block(stated) if stated is not None else None)
    held = measured.get("held")
    if held is None:
        return [f"{unread} — {measured.get('unread')}"]
    above = [f"{config.as_block(one).get('file')} {config.as_block(one).get('tokens')}"
             for one in config.as_blocks(measured.get("parents"))]
    beside = (f"; untracked or above the tree, reported and not held: {', '.join(above)}"
              if above else "")
    return [f"{held} tokens held in the tree{beside}"
            + f" — {', '.join(config.as_texts(measured.get('parts'))) or 'nothing'}",
            *(f"above the target: {said}"
              for said in config.as_texts(measured.get("above_target")))]


def always_loaded(project_dir: str, loaded: config.Config | None, missed: list[str]) -> bool:
    """Print the target's always-loaded total, and say whether its configuration states no ceiling.

    The total is the documents carrier's own count, with each `CLAUDE.md` above the target
    reported beside it, and the units to move where it is above a stated target. Only a
    configuration the project wrote is read for the ceiling: with none, the verdict already
    says no configuration was written.
    """
    stated = loaded.get("documents.budget") if loaded is not None else None
    if loaded is not None and several_roots(loaded):
        said = [f"{name}: {one}" for name in loaded.root_keys for one in total_lines(
            loaded.root(name).code_root, stated, NOT_ESTABLISHED)]
        missed.extend(f"always-loaded total of the root {one}" for one in said
                      if one.partition(": ")[2].startswith(NOT_ESTABLISHED))
    else:
        said = total_lines(loaded.code_root if loaded is not None else project_dir,
                           stated, "unread")
    first, *rest = said
    print(line("always-loaded", first))
    for one in rest:
        print(line("", one))
    return loaded is not None and loaded.get(ALWAYS_LOADED_CEILING) is None


def window_threshold(loaded: config.Config) -> str:
    """Which of § 11's three answers a target's own configuration gives for the window threshold.

    ⛔ Reported and never part of the verdict: the loop runs without one, and a project already
    adopted, which runs no adoption check, is told by its own session's start.
    """
    stated, declined = loaded.get(config.WINDOW_THRESHOLD), loaded.get(config.WINDOW_DECLINED)
    if stated is not None:
        return f"{stated} tokens"
    if declined is not None:
        return f"declined — {' '.join(str(declined).split())}"
    return (f"not stated (`{config.WINDOW_THRESHOLD}`), so nothing reads how full a session's "
            f"window is there; setup asks for it, and `{config.WINDOW_DECLINED}` declines it")


def local_checks_lines(loaded: config.Config) -> list[str]:
    if not loaded.run_checks_locally():
        return ["off — `host.run_checks_locally: false`, so a push's checks are answered by the "
                "host alone"]
    told = loaded.local_environment()
    checks: list[tuple[str, str | None, str | None]] = [
        (str(record["workflow"]), config.as_text(record["runs"]),
         local_checks.left_out(loaded, record)) for record in loaded.mirrors()]
    checks += [(str(run["workflow"]), None, str(
        run.get(config.NOT_LOCALLY) or "the project states no local command for it"))
        for run in loaded.defined_runs() if not config.as_list(run["commands"])]
    lines = ["on — a push waits until the checks it starts have passed on the session's machine"
             + (f", with what `{told}` prepares" if told else "")]
    for workflow, runs, why in checks:
        if why is None and runs is not None and told is None:
            why = local_checks.missing_tool(runs, dict(os.environ), loaded.code_root)
        if why is not None:
            lines.append(f"will not run there: {workflow}: {why}")
    return lines


def opening_lines(loaded: config.Config, suite: config.Block) -> list[str]:
    basis = suite.get("basis")
    name = f"the unit suite (`test_tiers.tiers[{suite['suite']}]`)"
    if basis == config.LOCAL_NOT_COVERED:
        return []
    wanted = ""
    if basis == config.LOCAL_NO_WAY:
        wanted = f"state `{suite['key']}`"
    elif basis == config.LOCAL_BEFORE_PUSH:
        why = next((reason for record in loaded.mirrors()
                    if record["workflow"] == suite.get("workflow")
                    and (reason := local_checks.left_out(loaded, record)) is not None), None)
        wanted = f"make its check able to run here: {why}" if why is not None else ""
    elif suite.get("started") == "asked":
        wanted = "it is opt-in (`started: asked`), so state a unit suite that starts by itself"
    if wanted:
        return [f"no change can be opened while {name} is owed and does not run here: {wanted}"]
    return [f"a change opens only once {name} has passed and printed how many tests ran, as "
            "`executed N` on a line of its own"]


def local_tests_lines(loaded: config.Config) -> list[str]:
    out: list[str] = []
    for key in loaded.root_keys:
        view = loaded.root(key)
        local = view.local_tests()
        said = local.get("says")
        if isinstance(said, str):
            out.append(said)
        for suite in config.as_blocks(local.get("suites")):
            if suite.get("tier") == "unit":
                out += [config.as_text(suite.get("says")), *opening_lines(view, suite)]
    return [said for place, said in enumerate(out) if said not in out[:place]] or [
        "nothing is stated"]


def hosted_scenarios_lines(loaded: config.Config) -> list[str]:
    out: list[str] = []
    for key in loaded.root_keys:
        tier = loaded.root(key).end_to_end()
        if tier["remote"] is True:
            continue
        for suite in config.as_blocks(tier["suites"]):
            if suite.get("workflow") is None or config.as_block(suite.get("named")):
                continue
            out.append(f"`{suite['name']}` is a host workflow and `{config.REMOTE_END_TO_END}` is "
                       "off, so a change that owes one of its scenarios is not opened: turn the "
                       "setting on, or state the suite's local command under `named`")
    return list(dict.fromkeys(out, True))


def performance_targets(loaded: config.Config) -> str:
    stated = config.as_blocks(config.as_block(loaded.get(config.PERFORMANCE_KEY)).get("targets"))
    if not stated:
        return (f"none stated (`{config.PERFORMANCE_TARGETS}`), so no change is held to a figure "
                "there; that is a complete configuration")
    names = ", ".join(str(one.get("name")) for one in stated)
    return f"{len(stated)} stated: {names}"


def product_documents(loaded: config.Config) -> str:
    stated = config.as_texts(loaded.get(config.PRODUCT_DOCUMENTS_FILES))
    if not stated:
        return (f"none listed (`{config.PRODUCT_DOCUMENTS_FILES}`), so each change searches the "
                "project for the documents it makes wrong; that is a complete configuration")
    return f"{len(stated)} listed: {', '.join(stated)}"


def release_tests_lines(loaded: config.Config) -> list[str]:
    views = [loaded.root(key) for key in loaded.root_keys]
    if not any(view.get("release.carrier") == "list" and view.release_suites()["stated"] is not True
               for view in views):
        return []
    return [f"neither stated (`{config.FULL_SUITE}`, `{config.NO_TESTS}`), so every release there is "
            "refused until one of the two is; setup proposes the list"]


def session_start_lines(project_dir: str) -> None:
    """Print what a session of the target starts with and no stored transcript shows called.

    ⛔ Reported and nothing else: it is one person's harness on one machine, so it reaches neither
    the verdict nor the exit status, and an unread store is said on this line alone.
    """
    reading = session_start.read(project_dir)
    first, *rest = session_start.lines(reading)
    print(line("session start", first))
    for said in rest:
        print(line("", said))
    if reading["proposals"]:
        print(line("", "nothing is written from here: setup, run in that project, puts the "
                       "question and writes what is accepted"))


# --- the configuration, and the port over it --------------------------------


def configuration(target: Target, project_dir: str,
                  candidate: str | None) -> tuple[config.Config | None, bool, str, str | None]:
    """Resolve the configuration this project's roles would read, and say where it came from.

    Four sources, in the order that answers the question most truthfully first: the project's own
    file; a candidate named on the invocation for it; the shipped example for the kind the
    invocation gave; the configuration of the project this check is running in, where the kind
    matches.

    ⛔ Only the first two are **this project's facts**, which the returned flag says, because
    the other two are a probe of the port for a `kind` and carry nobody's values. Reading a
    project fact off an example or off another project's file is the mistake the flag exists to
    make impossible -- it would report one project's absence as another's.
    """
    own = os.path.join(project_dir, CONFIG_PATH)
    if os.path.isfile(own):
        try:
            loaded = config.load(project_dir, check_paths=True)
            return loaded, True, "the project's own file", None
        except config.ConfigError as error:
            return None, True, "the project's own file", str(error)

    if candidate:
        if not os.path.isfile(candidate):
            return None, True, f"candidate: {candidate}", "the candidate file named on the " \
                                                          "invocation does not exist"
        with open(candidate, encoding="utf-8") as handle:
            text = handle.read()
        where = f"candidate: {candidate}"
        try:
            return config.load_text(text, project_dir, check_paths=True), True, where, None
        except config.ConfigError as error:
            return None, True, where, str(error)

    kind = target["kind"]
    if not kind:
        # ⛔ Not an optimistic guess and not a silent skip: with no file of its own and no kind
        # passed for it, there is nothing to ask the port about, and that is a third answer.
        return None, False, "none written", (
            "no configuration of its own and no tracker kind passed for it, so the port has "
            "nothing to be probed with — pass `<path>:<kind>`"
        )
    example = os.path.join(PLUGIN_ROOT, "config", "examples", f"{kind}.yaml")
    if os.path.isfile(example):
        with open(example, encoding="utf-8") as handle:
            text = handle.read()
        where = f"none written — port probed through examples/{kind}.yaml"
        try:
            return config.load_text(text, project_dir, check_paths=False), False, where, None
        except config.ConfigError as error:
            return None, False, f"examples/{kind}.yaml", str(error)

    try:
        here = config.load(SKILLS_ROOT, check_paths=True)
    except config.ConfigError as error:
        return None, False, "the configuration of the project this check runs in", str(error)
    if here.tracker_kind == kind:
        return here, False, (
            "none written — port probed through the configuration of the project this check "
            "runs in, which states the same kind"
        ), None
    return None, False, "none written", (
        f"no configuration exists to probe `tracker.kind: {kind}` with: the project has no "
        f"file, no candidate is written here, and the surface ships no example for this kind"
    )


def tracker(loaded: config.Config) -> tuple[str, int, int, str]:
    """Ask the port what this configuration's tracker can do. Three states, never a boolean."""
    over = port.Port(loaded)
    answered: object = over.to_dict()
    described = mapping(answered)
    operations = mapping(described["operations"])
    available = sum(1 for entry in operations.values() if mapping(entry)["available"])
    state = str(described["adapter"])
    # ⛔ Keyed on the port's own names for its three states and never on copies of
    # the words. ⚠️ Measured: this dict held `trackerless` as a literal, the port
    # renamed that state to `unconfigured`, and every configuration with no tracker
    # reached this line as `KeyError` — a traceback where an answer belongs, from a
    # script the same change was editing.
    detail = {
        port.STATE_REGISTERED: f"an adapter is registered for `{described['kind']}`",
        port.STATE_UNCONFIGURED: "the adapter that implements nothing — a stated "
        "configuration, not a gap",
        port.STATE_ABSENT: f"no adapter built yet for `{described['kind']}`",
    }[state]
    return state, available, len(operations), detail


# --- the migration's critical path, through the tracker port ----------------
#
# ⛔ Both readings below go through the port and neither names a tracker. ⚠️ Found by review on
# this change: they shelled out to one host's own client, with that host's API path and a
# projection written out -- a second implementation of two operations § 3 already declares, in a
# file whose own header claims the port is imported rather than reimplemented. The claim was the
# defect; the code is what made it false. ⚠️ Neither the client's name nor the path form is
# written anywhere in this file, which a self-test arm holds: this is a carrier's implementation
# and the one lexical rule it is held to is naming no tracker.
#
# ⚠️ What the switch also buys, stated because it is the reason the port exists rather than a
# bonus: these read *this* project's tracker, whatever kind it is, instead of one host's issue
# API -- so a project whose backlog is not on the code host gets an answer or a stated absence
# rather than a silent failure to read anything.


def tracker_over(loaded: config.Config) -> port.Port:
    """The tracker port over this project's configuration, built once per run."""
    return port.Port(loaded)


def blocked_by_closure(over: port.Port, roots: list[int]) -> tuple[dict[int, str], list[str]]:
    """Walk `read_blockers` transitively. Relations, never a line in a body.

    ⛔ A blocker is open where it is short of § 5's `clears_at` bar, as every reader of blocker
    standing reads it (`load.blocker_bar`): one closed with its work done is cleared, and one
    closed without it still blocks.
    """
    import load  # noqa: PLC0415 -- the one reading of the bar a blocker clears at

    bar = load.blocker_bar(over.config.get("readiness"))
    open_blockers: dict[int, str] = {}
    # ⛔ Asked-and-answered is tracked apart from found-as-a-blocker. Folding the two into one
    # set stops the walk one level past the roots, and a transitive closure that silently
    # reports only the first level is worse than no closure at all.
    asked: set[int] = set()
    notes: list[str] = []
    frontier = list(roots)
    while frontier:
        number = frontier.pop()
        if number in asked:
            continue
        asked.add(number)
        outcome = over.invoke("read_blockers", str(number))
        if outcome.refused or not outcome.performed:
            # ⛔ Absent and did-not-answer are reported apart, the port holding them apart: the
            # first is a capability this tracker does not have and stops the walk entirely, the
            # second is one item nobody could ask about.
            if outcome.refused:
                return open_blockers, [
                    f"the tracker port cannot read blockers here: {outcome.detail}"]
            notes.append(f"#{number}: the tracker did not answer — {outcome.detail}")
            continue
        for one in listed(mapping(outcome.result).get("blockers")):
            blocker = mapping(one)
            stood = over.standing(bar, config.as_value(blocker))
            if not stood.get("dropped") and (stood.get("reached") or stood.get("closed")):
                continue
            found = whole(blocker["number"])
            open_blockers.setdefault(found, str(blocker.get("title") or ""))
            frontier.append(found)
    # The roots are the migration itself; two of them block each other, and naming them as
    # their own blockers says nothing the header has not already said.
    for root in roots:
        open_blockers.pop(root, None)
    return open_blockers, notes


def issue(over: port.Port, number: int) -> tuple[str, str] | None:
    """One work item's state and title, read through the port rather than written down here."""
    outcome = over.invoke("read_item", str(number))
    if outcome.refused or not outcome.performed or not outcome.result:
        return None
    item = mapping(outcome.result)
    state, title = item.get("state"), item.get("title")
    if state is None or title is None:
        return None
    return str(state).lower(), str(title)


def whole(value: object) -> int:
    """A work item number out of a port's untyped answer, read as `int()` reads it."""
    if isinstance(value, (int, float, str)):
        return int(value)
    raise TypeError(f"a work item number of type {type(value).__name__}")


# --- the report -------------------------------------------------------------


def line(label: str, value: str) -> str:
    return f"  {label:<26}{value}"


def no_items() -> list[str]:
    """An empty default for a repeatable argument."""
    return []


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("projects", nargs="*", metavar="PATH[:KIND]",
                        help="a target's checkout, and its tracker kind where the project has "
                             "no configuration of its own to read one from")
    parser.add_argument("--carriers", metavar="FILE",
                        help="the map saying what a carrier on a target's disk is, keyed by "
                             "basename; a target's facts, so it arrives here and is kept outside "
                             "this repository")
    parser.add_argument("--adapter-item", action="append", default=no_items(), metavar="KIND=N",
                        help="the work item that builds that kind's adapter; repeatable")
    parser.add_argument("--migration-items", default="", metavar="N,N",
                        help="the work items whose blocker closure is the critical path")
    parser.add_argument("--candidate", action="append", default=no_items(), metavar="NAME=FILE",
                        help="a configuration drafted for that target, validated against its "
                             "own skills root and written nowhere; repeatable")
    parser.add_argument("--no-host", action="store_true",
                        help="skip the dependency closure, which is the only network read")
    parser.add_argument("--self-test", action="store_true",
                        help="hold this check to the properties it claims, and to the surface")
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv, namespace=Arguments())
    if args.self_test:
        return self_test()

    targets = [parse_project(argument) for argument in args.projects]
    adapter_items: dict[str, int] = {}
    for argument in args.adapter_item:
        kind_key, number = parse_pair(argument, "--adapter-item")
        if not number.isdigit():
            raise SystemExit(f"--adapter-item wants a work item number, and `{number}` is not one")
        adapter_items[kind_key] = int(number)
    candidates = dict(parse_pair(c, "--candidate") for c in args.candidate)
    numerals: list[str] = re.findall(r"\d+", args.migration_items)
    migration_items = [int(n) for n in numerals]
    carrier_map = read_carrier_map(args.carriers)

    with open(VOCABULARY, encoding="utf-8") as handle:
        declared = config.as_block(yaml_value(handle))

    with config.open_surface(os.path.join(PLUGIN_ROOT, "config", "schema.md")) as handle:
        surface_text = handle.read()

    unestablished: list[str] = []

    role_keys = words_of(declared["roles"])
    class_words = set(words_of(declared["classes"]))

    # ⛔ The two sets are asserted disjoint rather than assumed so. One word meaning both a role
    # and a class would make every carrier's declaration ambiguous, and the reader resolves roles
    # first -- so the collision would be silent in exactly the direction that reports a class as
    # a role of the loop.
    both = sorted(set(role_keys) & class_words)
    if both:
        unestablished.append(
            f"vocabulary.yaml uses {', '.join(both)} as both a role of the loop and a class, so "
            "a carrier declaring one of those words states two different things at once"
        )

    # The surface against the declaration, before any project is read: a role list that no
    # longer matches the loop would make every count below wrong in the same direction.
    try:
        listed = loop_role_count(surface_text)
        if listed != len(role_keys):
            unestablished.append(
                f"the loop's size disagrees — the surface's list carries {listed} roles, "
                f"vocabulary.yaml declares {len(role_keys)} role keys"
            )
    except CannotEstablish as error:
        unestablished.append(str(error))

    unestablished.extend(hold_carrier_map(carrier_map, role_keys, class_words))

    shipped = classify_shipped(shipped_carriers(), role_keys, class_words)
    shipped_roles = set(shipped["roles"])

    print("mjolnir — can this procedure replace a project's loop\n")
    print(line("loop", f"{len(role_keys)} roles: {' · '.join(role_keys)}"))
    print(line("ships", ", ".join(
        f"{role} [{', '.join(shipped['roles'][role])}]" for role in sorted(shipped_roles)
    ) or "no role carrier at all"))
    for name, members in sorted(shipped["classes"].items()):
        print(line(f"ships ({name})", ", ".join(members)))
    for problem in shipped["problems"]:
        print(line("ships (unestablished)", problem.split(". ")[0]))
        unestablished.append(problem)
    # ⛔ The sweep is asked for, not assumed to have run. Installation is the
    # module's presence in the port's adapters package and discovery is lazy, so
    # reading the registry before anything built a `Port` reported `none` while
    # an implementation was installed -- and three lines further down this same
    # report named it. One fact, two answers, the wrong one in the summary.
    #
    # ⛔ Once per port the surface declares, and never the one port this script
    # happens to care most about: a line naming a single port's implementations
    # reads as the whole of what is built, and a port whose package is empty is
    # exactly what an answer here has to carry.
    # ⚠️ Labelled by the **package** that was swept rather than by the port's
    # name: the label column is narrower than a dotted kind path, which ran the
    # value straight into the label with no space between them — and the package
    # is what the sweep actually read.
    # ⚠️ Ordered by what is printed. Sorting by the port's dotted name while
    # printing its package put these lines in an order keyed on something the
    # reader cannot see.
    by_package: Callable[[port.PortSpec], str] = lambda one: one.package
    for spec in sorted(port.surface_ports().values(), key=by_package):
        installed = ", ".join(sorted(port.load_adapters(spec))) or "none"
        print(line(f"{spec.package} installed", installed))

    # ⛔ Absent is reported rather than read as empty, and before any target is measured: with no
    # map, nothing can say what a carrier any project holds is.
    if not carrier_map:
        unestablished.append(
            "no carrier map was passed, so what any target's own carriers are is unestablished "
            "and every role count below is a floor — `--carriers <file>`"
        )

    # ⛔ A list nobody passed is reported rather than resolved to nothing. An empty run that
    # printed a summary and exited 0 would read as "every target is ready". Answered before the
    # host is read, since there is nothing for a closure to be reported against.
    if not targets:
        print("\nno project was named, so nothing was measured. Pass each target's checkout, "
              "with\nits tracker kind after a colon where it has written no configuration of "
              "its own.")
        print(line("could not establish", "no target list was passed"))
        # ⛔ And everything established before the target list was read, which this return used
        # to drop. The findings above it are about the surface, the vocabulary and this toolkit's
        # own carriers -- none of them needs a target, all of them were already printed in part,
        # and the one line about the missing argument read as the only thing wrong. Measured on a
        # misspelled role key under `ambiguous:`: the hold fired, the entry was on this list, and
        # a run with no target reported green.
        for item in unestablished:
            print(line("could not establish", item))
        return 2

    # The tracker is read once, before the projects, so each project's own adapter item can be
    # reported against the closure rather than beside it. ⚠️ `repo` is read for the report alone
    # and is never what addresses a call: which repository or project the items live in is the
    # port's own business, read out of the same configuration it was built from.
    over: port.Port | None = None
    repo: config.Value = None
    closure: dict[int, str] = {}
    closure_notes: list[str] = []
    closure_refused = False
    if not args.no_host:
        try:
            here = config.load(SKILLS_ROOT, check_paths=True)
            over = tracker_over(here)
            if not several_roots(here):
                repo = here.get("host.repo")
            if migration_items:
                closure_refused = True
                closure, closure_notes = blocked_by_closure(over, migration_items)
                closure_refused = False
                unestablished.extend(closure_notes)
        except config.ConfigError as error:
            unestablished.append(
                f"the configuration of the project this check runs in: {error}")

    # ⛔ Three buckets and not two. ⚠️ Measured on this check's own first run after the promotion:
    # a target whose verdict was CANNOT ESTABLISH was appended to `not ready`, because the only
    # test was whether the verdict was READY -- so the summary folded the third answer into the
    # second in the one line a reader skims, while the verdict line three rows above said
    # otherwise. The exit status was right and the summary was wrong, which is the quieter half.
    ready: list[str] = []
    not_ready: list[str] = []
    unanswered: list[str] = []

    def measure(target: Target) -> list[str]:
        name = target["name"]
        print(f"\n{name}")

        project_dir = target["dir"]
        claude_dir = os.path.join(project_dir, ".claude")
        if not os.path.isdir(claude_dir):
            print(line("VERDICT", "CANNOT ESTABLISH — no .claude directory at "
                                  f"{project_dir}"))
            unestablished.append(f"{name}: no checkout at {project_dir}")
            # ⛔ Into the third bucket before the `continue`, not left out of all three.
            # ⚠️ Found by review on this change, reproduced: this arm returned to the loop
            # without placing the target anywhere, so the summary named it under `targets` and
            # then said `none` on every one of the three lines below it -- a target measured and
            # placed nowhere, which reads as a target that was not measured.
            return unanswered

        resolves, why = resolution(claude_dir)
        print(line("resolution", ("yes — " if resolves else "NO — ") + why))

        loaded, own_config, source, refusal = configuration(
            target, project_dir, candidates.get(name))
        print(line("configuration", source))
        if refusal:
            print(line("", f"⛔ {refusal.splitlines()[0]}"))
        short_of_workflows, workflows_said = orchestration_plugin(
            claude_dir, loaded if own_config else None, own_config)
        print(line("orchestration plugin", workflows_said))

        # The kind the invocation passed, or — where the project wrote its own file — the kind
        # the reader found in it, which is the stronger of the two and is never overwritten by
        # the argument. ⛔ Read off a probe it would be the probe's kind, so it is read off the
        # project's own configuration only.
        kind, from_own_file = target["kind"], False
        if own_config and loaded is not None and loaded.tracker_kind:
            kind, from_own_file = loaded.tracker_kind, True
        if kind:
            said = "the project's own file" if from_own_file else "passed on the invocation"
            print(line("tracker kind", f"{kind} — {said}"))
        elif own_config:
            print(line("tracker kind", "the project's own file states none, and none was passed"))
        else:
            print(line("tracker kind", "none passed, and the project wrote no file"))
        print(line("tracker in carriers", tracker_evidence(claude_dir)))
        if own_config and loaded is not None and several_roots(loaded):
            print(line("code roots", ", ".join(
                f"{key} at {loaded.root(key).code_root}" for key in loaded.root_keys)))
        missed: list[str] = []
        no_ceiling = always_loaded(project_dir, loaded if own_config else None, missed)
        if own_config and loaded is not None:
            print(line("window threshold", window_threshold(loaded)))
            print(line("performance", performance_targets(loaded)))
            print(line("product documents", product_documents(loaded)))
            on_or_off, *kept_out = per_root(
                loaded, "checks before a push", local_checks_lines, missed)
            print(line("checks before a push", on_or_off))
            for one in kept_out:
                print(line("", one))
            first, *rest = per_root(loaded, "local tests", local_tests_lines, missed)
            unestablished.extend(f"{name}: {one}" for one in missed)
            print(line("local tests", first))
            for said in rest:
                print(line("", said))
            for said in release_tests_lines(loaded):
                print(line("release tests", said))
            for said in hosted_scenarios_lines(loaded):
                print(line("end-to-end suite", said))
        session_start_lines(project_dir)

        adapter: str | None = None
        if loaded is not None:
            adapter, available, total, detail = tracker(loaded)
            print(line("tracker port", f"{detail} — {available} of {total} operations available"))

        # ⚠️ Four cases kept apart, because three of them are absences and an absence reported as
        # the wrong one is a false statement: no kind to look an item up by, no item passed for
        # the kind, an item nobody read the host for, and an item read.
        adapter_item = adapter_items.get(kind) if kind else None
        if not kind:
            pass                         # the line above already said why there is nothing to say
        elif adapter_item is None:
            print(line("adapter work item", f"none passed for `{kind}`"))
        elif over is None:
            print(line("adapter work item", f"#{adapter_item} — the tracker was not read"))
        else:
            found = issue(over, adapter_item)
            if found is None:
                print(line("adapter work item", f"#{adapter_item} — the tracker did not answer"))
                unestablished.append(f"{name}: #{adapter_item}'s state was not read")
            else:
                state, title = found
                flag = ""
                if state == "open" and adapter_item not in closure:
                    flag = ("  ⚠️ open, and no migration item depends on it" if closure
                            else "  ⚠️ open; no closure was read to say what depends on it")
                print(line("adapter work item", f"#{adapter_item} {state} — {title}{flag}"))

        carried = classify_carried(project_carriers(claude_dir), carrier_map)
        matchers = registered_hook_matchers(claude_dir)
        carried_roles = set(carried["roles"])
        covered = sorted(carried_roles & shipped_roles)
        missing = sorted(carried_roles - shipped_roles)

        print(line("roles carried", f"{len(carried_roles)} — " + ", ".join(
            f"{role} [{', '.join(carried['roles'][role])}]" for role in sorted(carried_roles)
        ) or "none"))
        print(line("replaceable now", f"{len(covered)} of {len(carried_roles)}"
                                      + (f" — {', '.join(covered)}" if covered else "")))
        if missing:
            print(line("unshipped", ", ".join(missing)))
        for role, caveat in sorted(carried["partial"].items()):
            print(line("partial carrier", f"{role}: {caveat}"))
        for cls, members in sorted(carried["classes"].items()):
            print(line(f"beside the loop ({cls})", ", ".join(members)))
        print(line("hooks registered", f"{matchers} matcher(s) in settings"))
        if carried["unclassified"]:
            print(line("unclassified", ", ".join(carried["unclassified"])))
        for label, readings in sorted(carried["ambiguous"].items()):
            print(line("ambiguous carrier", f"{label} — may be {', '.join(readings)}; read this "
                                            "project's own carriers block"))

        # ⛔ No shipped role is blocked by its own configuration here, and the arm that used to
        # answer that question is gone rather than left standing. It read `day_log.script`, which
        # #15 retired: a configuration declaring that key is now refused by the reader, so the
        # test had one outcome for every project -- `None` always, and so a caveat and a
        # NOT READY verdict for every project that carried a `day_log` role. ⚠️ An unconditional
        # arm is worse than an absent one: it reads as a reading and answers nothing.
        # ⚠️ What a replacement would have to be: a reading taken off a key that is still live,
        # and off this project's own configuration rather than a probe's -- asked of a probe, it
        # would report whichever file the probe came from and attribute the absence here.

        if not carrier_map:
            # ⛔ Its own verdict, because the cause is the invocation and not the project: a
            # target measured with no map has nothing wrong with it, and reporting it as
            # unclassified would name the project for a missing argument.
            verdict = ("CANNOT ESTABLISH — no carrier map was passed, so the counts are floors")
        elif carried["unclassified"]:
            verdict = "CANNOT ESTABLISH — a carrier nothing classifies, so the counts are floors"
            unestablished.append(f"{name}: unclassified carriers")
        elif carried["ambiguous"]:
            # ⛔ Its own verdict and its own line, not folded into the one above. The remedy is
            # opposite: an unclassified carrier is answered by naming it in the map, and an
            # ambiguous one can never be -- the name is known and is several roles, so only this
            # project's own statement says which.
            verdict = ("CANNOT ESTABLISH — a carrier whose name covers several roles, so the "
                       "counts are floors")
            unestablished.append(
                f"{name}: " + "; ".join(
                    f"`{label}` may be {', '.join(readings)}"
                    for label, readings in sorted(carried["ambiguous"].items())
                )
            )
        elif not resolves:
            verdict = "NOT READY — the plugin does not resolve here"
        elif (missing or adapter == "absent" or loaded is None or not own_config
              or short_of_workflows or no_ceiling):
            parts: list[str] = []
            if loaded is None:
                parts.append("no configuration can be validated")
            elif not own_config:
                parts.append("no configuration written")
            if no_ceiling:
                parts.append(f"no always-loaded ceiling (`{ALWAYS_LOADED_CEILING}`)")
            if adapter == "absent":
                parts.append("no tracker adapter")
            if missing:
                parts.append(f"{len(missing)} role(s) unshipped")
            if short_of_workflows:
                parts.append(f"`{ORCHESTRATION_ID}` does not resolve, and its configuration "
                             f"states `{WORKFLOW_VALUE}` for an orchestration key that needs it")
            verdict = "NOT READY — " + "; ".join(parts)
        else:
            verdict = "READY"
        print(line("VERDICT", verdict))
        if verdict == "READY":
            return ready
        return unanswered if verdict.startswith("CANNOT ESTABLISH") else not_ready

    for target in targets:
        try:
            placed = measure(target)
        except Exception as error:
            why = config.refusal_text(error)
            print(line("VERDICT", f"CANNOT ESTABLISH — {why}"))
            unestablished.append(f"{target['name']}: {why}")
            placed = unanswered
        placed.append(target["name"])

    print("\nthe migration's critical path — open items, blockers walked transitively")
    if not migration_items:
        # ⚠️ Named rather than skipped. A section that vanished with its roots would leave the
        # report looking complete while the one transitive question went unasked.
        print(line("from", "no roots passed, so no closure was walked — `--migration-items N,N`"))
    elif over is None:
        print(line("from", f"{', '.join(f'#{n}' for n in migration_items)}, and the tracker was "
                           "not read"))
    else:
        # ⚠️ The subject is named by what the port answers for, which is `host.repo` where that
        # is what this project's tracker is keyed on and nothing where it states none.
        where = f" in {repo}" if repo else ""
        print(line("from", f"{', '.join(f'#{n}' for n in migration_items)}{where}"))
        for blocker_number, blocker_title in sorted(closure.items()):
            print(line("", f"#{blocker_number}  {blocker_title}"))
        if closure_refused:
            print(line("", f"what blocks them is {NOT_ESTABLISHED}: the walk was refused, for "
                           "the reason in the summary"))
        elif not closure:
            print(line("", "nothing open blocks them"))
        for note in closure_notes:
            print(line("", f"⚠️ {note}"))

    print("\nsummary")
    print(line("targets", ", ".join(t["name"] for t in targets)))
    print(line("ready", ", ".join(ready) or "none"))
    print(line("not ready", ", ".join(not_ready) or "none"))
    print(line("no answer", ", ".join(unanswered) or "none"))
    for item in unestablished:
        print(line("could not establish", item))

    if unestablished:
        return 2
    return 1 if not_ready else 0


# --- what this check claims about itself ------------------------------------


def self_test() -> int:
    """Hold this check to the four properties it claims, and to the surface it reads.

    ⛔ Every arm stands its own trees up. A property asserted against the live adoption targets
    would be asserted against whatever those projects happen to hold today, which is a test that
    passes or fails for reasons outside this repository.
    """
    import _planted_configs as planted_configs  # noqa: PLC0415

    import shutil                                      # noqa: PLC0415 - the suite's own, not the
    import tempfile                                    # noqa: PLC0415 - check's
    import contextlib
    import io

    problems: list[str] = []

    def check(what: str, ok: bool) -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {what}")
        if not ok:
            problems.append(what)

    def answers(what: str, how: Callable[[], object], expected: object) -> None:
        """An arm whose subject may *raise* rather than answer wrong.

        ⛔ A raise is reported as this arm failing and the suite continues. ⚠️ Found by review on
        this change's own fix commit: the arms written against the traceback defect called the
        function directly, so disabling the fix took the whole suite down at that line instead of
        reddening one arm -- and every arm after it never ran, which is one defect masking all of
        them. The arm has to survive exactly the failure it is written against.
        """
        try:
            produced = how()
        except Exception as error:                       # noqa: BLE001 - the arm's whole subject
            print(f"  FAIL  {what} — it raised {type(error).__name__}: {error}")
            problems.append(what)
            return
        check(what, produced == expected)

    with open(VOCABULARY, encoding="utf-8") as handle:
        declared = config.as_block(yaml_value(handle))
    role_keys = words_of(declared["roles"])
    class_words = set(words_of(declared["classes"]))

    # --- the two closed sets, and the surface they are held to ---------------
    check("the role keys and the class words are disjoint",
          not set(role_keys) & class_words)

    with config.open_surface(os.path.join(PLUGIN_ROOT, "config", "schema.md")) as handle:
        surface_text = handle.read()
    # ⛔ The agreement arm is read through the same guard as the plants below it, and for the same
    # reason: the reading raises where the surface it reads has moved, so an arm that let that out
    # would die here and take every arm after it -- which is the whole suite's own measurement
    # applied to its first use of this reading rather than only to the plants.
    try:
        agrees = loop_role_count(surface_text) == len(role_keys)
    except Exception:
        agrees = False
    check(f"the loop's size agrees with the surface's own list ({len(role_keys)})", agrees)

    # ⛔ Both refusals planted against the mechanism rather than asserted, the surface being the
    # only statement of the loop's size left: a heading this check cannot find, and a list whose
    # roles are no longer separated. ⚠️ Each is read for the sentence it refuses with, because the
    # two say different things to whoever has to fix them.
    plants: list[tuple[str, Callable[[str], str], str]] = [
        ("a heading this check cannot find is a refusal, not a loop of nothing",
         lambda text: text.replace("\n## The loop\n", "\n## The loop of roles\n", 1),
         "no longer carries a `## The loop` heading"),
        # ⚠️ Every separator and not the mid-line ones: the list wraps, so a plant written as
        # `" · "` leaves the line-end separators standing and the count never falls to one --
        # measured, as a plant that reported green over an unchanged reading.
        ("a list with no separators left is a refusal, not a loop of one",
         lambda text: text.replace("·", ","),
         "separates no roles with `·`"),
    ]
    for what, mutate, wanted in plants:
        # ⛔ Every exception caught and not only the refusal, so the arm survives the defect it
        # tests: with the refusal removed the reading raises on the state it no longer rejects,
        # and an arm that let that out would kill the suite at this line and take every arm
        # below it with it -- measured, as a traceback in place of a verdict.
        try:
            loop_role_count(mutate(surface_text))
        except CannotEstablish as error:
            held = wanted in str(error)
        except Exception:
            held = False
        else:
            held = False
        check(what, held)

    # --- every carrier this toolkit ships declares itself -------------------
    live = shipped_carriers()
    live_shipped = classify_shipped(live, role_keys, class_words)
    check("every carrier this toolkit ships declares its own class",
          not live_shipped["problems"])
    check("one script on several events is one shipped carrier",
          len(live) == len(set(live)))

    # ⛔ Property: a shipped carrier nothing classifies refuses this check's own answer. Planted
    # against the mechanism rather than asserted -- a fake plugin tree with one undeclared skill.
    fake = tempfile.mkdtemp(prefix="adoption-shipped-")
    try:
        bare = os.path.join(fake, SKILLS_DIR, "declares-nothing")
        os.makedirs(bare)
        with open(os.path.join(bare, "SKILL.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: declares-nothing\n---\n\n# A carrier with no declaration\n")
        planted = classify_shipped(
            shipped_carriers(fake), role_keys, class_words, plugin_root=fake)
        check("a shipped carrier declaring nothing is a finding, not a default",
              len(planted["problems"]) == 1 and "declares no class" in planted["problems"][0])

        # And a declaration that is a heading rather than a fenced marker is not read as one.
        with open(os.path.join(bare, "SKILL.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: declares-nothing\n---\n\n# carrier: start\n")
        heading = classify_shipped(
            shipped_carriers(fake), role_keys, class_words, plugin_root=fake)
        check("a markdown heading is not read as a carrier declaration",
              len(heading["problems"]) == 1)

        # And a word in neither closed set is refused by name.
        with open(os.path.join(bare, "SKILL.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: x\n---\n\n```yaml\n# carrier: not-a-word\n```\n")
        unknown = classify_shipped(
            shipped_carriers(fake), role_keys, class_words, plugin_root=fake)
        check("a declared word in neither closed set is refused by name",
              len(unknown["problems"]) == 1 and "not-a-word" in unknown["problems"][0])

        # And two declarations in one file say nothing rather than the first of them.
        with open(os.path.join(bare, "SKILL.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: x\n---\n\n```yaml\n# carrier: start\n```\n"
                         "\n```yaml\n# carrier: finish\n```\n")
        twice = classify_shipped(
            shipped_carriers(fake), role_keys, class_words, plugin_root=fake)
        check("two declarations in one file are a finding, not the first of them",
              len(twice["problems"]) == 1 and "different classes" in twice["problems"][0])
    finally:
        shutil.rmtree(fake, ignore_errors=True)

    # --- the invocation's own map, held to the same two sets ----------------
    check("a misspelled role in the carrier map is refused by name",
          len(hold_carrier_map({"a": {"role": "stat"}}, role_keys, class_words)) == 1)
    check("a misspelled role under `ambiguous:` is refused too",
          len(hold_carrier_map(
              {"a": {"ambiguous": ["start", "stat"]}}, role_keys, class_words)) == 1)
    check("a class word in neither set is refused",
          len(hold_carrier_map({"a": {"class": "helpful"}}, role_keys, class_words)) == 1)
    check("a well-formed map is quiet",
          not hold_carrier_map(
              {"a": {"role": "start"}, "b": {"class": "utility"}}, role_keys, class_words))

    # --- an ambiguous name is counted as no role ----------------------------
    split = classify_carried(
        [("skill", "two-roles")], {"two-roles": {"ambiguous": ["billing_report", "day_log"]}})
    check("a basename covering several roles is counted as none of them",
          not split["roles"] and len(split["ambiguous"]) == 1)

    # ⛔ And a map entry stating none of the three. ⚠️ Found by review on this change: the arm
    # that reads a `class:` read it unconditionally, so a half-written entry raised `KeyError`
    # and exited 1 -- which every caller keying on the status reads as *not ready*. The map is a
    # file a person maintains outside this repository, so this is the ordinary shape of its
    # mistakes.
    def classifying(one: config.Value) -> Callable[[], object]:
        return lambda: classify_carried([("skill", "half-written")], {"half-written": one})

    shapes: list[config.Value] = [{}, {"partial": "only a note"}, "not a mapping at all"]
    for shape in shapes:
        answers(
            f"a map entry stating none of the three is unclassified, not a traceback "
            f"({shape if shape else 'empty'})",
            classifying(shape),
            {"roles": {}, "classes": {}, "unclassified": ["half-written (skill)"],
             "ambiguous": {}, "partial": {}},
        )

    # --- the tracker readings go through the port, and name no tracker -------
    # ⛔ Held on the text rather than on a run, which is what this property is about: the two
    # readings were a host client with an API path written out, in a file whose header claims
    # the port is imported rather than reimplemented.
    # ⚠️ The needles are assembled from parts rather than written out, because this file is the
    # text being searched: the first form of this arm failed on its own assertion string, which
    # is the arm reaching the mechanism and also the arm being useless.
    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        own_text = handle.read()
    shelling = "sub" + "process"
    host_client = "g" + "h api"
    check("no host client and no shell-out is in this file at all",
          shelling not in own_text and host_client not in own_text)
    asked = [one for one in ("read_blockers", "read_item")
             if f'over.invoke("{one}"' in own_text]
    check("the blocker closure and the work-item read go through port operations",
          len(asked) == 2)

    # --- carriers are swept across all three kinds, and hooks come from settings
    sweep = tempfile.mkdtemp(prefix="adoption-sweep-")
    try:
        claude = os.path.join(sweep, ".claude")
        os.makedirs(os.path.join(claude, SKILLS_DIR, "a-skill"))
        with open(os.path.join(claude, SKILLS_DIR, "a-skill", "SKILL.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\nname: a-skill\n---\n")
        os.makedirs(os.path.join(claude, COMMANDS_DIR))
        with open(os.path.join(claude, COMMANDS_DIR, "a-command.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("a command\n")
        os.makedirs(os.path.join(claude, HOOKS_DIR))
        with open(os.path.join(claude, HOOKS_DIR, "a-hook.sh"), "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\n")
        found = project_carriers(claude)
        check("a target's carriers are swept across skills, commands and hooks",
              sorted(found) == [("command", "a-command"), ("hook", "a-hook"),
                                ("skill", "a-skill")])

        # ⛔ Hooks counted from settings and not from the directory: one target registers five
        # matchers and keeps no hooks directory at all, so the listing is not the population.
        with open(os.path.join(claude, "settings.json"), "w", encoding="utf-8") as handle:
            hook_settings: config.Block = {"hooks": {"PreToolUse": [{}, {}], "Stop": [{}]}}
            json.dump(hook_settings, handle)
        check("registered hooks are counted from settings, not from the directory",
              registered_hook_matchers(claude) == 3 and len(
                  [one for one in found if one[0] == "hook"]) == 1)
    finally:
        shutil.rmtree(sweep, ignore_errors=True)

    # --- a probe is never reported as a project's own fact ------------------
    probe = tempfile.mkdtemp(prefix="adoption-probe-")
    try:
        os.makedirs(os.path.join(probe, ".claude"))
        loaded, own, source, probe_error = configuration(
            {"name": os.path.basename(probe), "dir": probe, "kind": "github-issues"},
            probe, None)
        check("a probed configuration is never flagged as the project's own",
              loaded is not None and own is False and "port probed" in source
              and probe_error is None)
        _, no_kind_own, _, no_kind_error = configuration(
            {"name": "x", "dir": probe, "kind": None}, probe, None)
        check("no file and no kind is a third answer, not a guess",
              no_kind_own is False and no_kind_error is not None)
    finally:
        shutil.rmtree(probe, ignore_errors=True)

    # --- the three verdicts, out of one path --------------------------------
    stage = tempfile.mkdtemp(prefix="adoption-verdicts-")
    was = os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        cfg = os.path.join(stage, "config")
        os.makedirs(os.path.join(cfg, "plugins"))
        with open(os.path.join(cfg, "plugins", "known_marketplaces.json"), "w",
                  encoding="utf-8") as handle:
            marketplace: config.Block = {"mjolnir": {"installLocation": PLUGIN_TREE}}
            json.dump(marketplace, handle)
        with open(os.path.join(cfg, "settings.json"), "w", encoding="utf-8") as handle:
            user_scope: config.Block = {"enabledPlugins": {PLUGIN_ID: True}}
            json.dump(user_scope, handle)
        os.environ["CLAUDE_CONFIG_DIR"] = cfg

        example = os.path.join(PLUGIN_ROOT, "config", "examples", "github-issues.yaml")
        with open(example, encoding="utf-8") as handle:
            example_text = handle.read()

        # The second plugin is named as optional, and counts only against a project stating the
        # one value that starts a workflow by name. The user scope above enables the core alone.
        unstated = config.load_text(example_text, os.path.dirname(example))
        short_of, said = orchestration_plugin(stage, unstated, True)
        check("the orchestration plugin is named as optional where the project runs no workflow",
              not short_of and said.startswith("optional — no — ")
              and "`orchestration.item: none`" in said)
        short_of, said = orchestration_plugin(stage, None, False)
        check("and where the project wrote no configuration of its own",
              not short_of and said.startswith("optional — ")
              and "states no `orchestration.item`" in said)
        stating = config.load_text(
            example_text.replace("orchestration:\n  research: none\n  item: none",
                                 "orchestration:\n  research: none\n  item: workflow"),
            os.path.dirname(example))
        short_of, said = orchestration_plugin(stage, stating, True)
        check("a project stating `orchestration.item: workflow` is short of it where it does "
              "not resolve", short_of and "needs it" in said)
        chained = config.load_text(
            example_text.replace("  milestone: none\n", "  milestone: workflow\n"),
            os.path.dirname(example))
        short_of, said = orchestration_plugin(stage, chained, True)
        check("and so is one stating `orchestration.milestone: workflow` (§ 51)",
              short_of and "`orchestration.milestone: workflow`" in said)
        with open(os.path.join(cfg, "settings.json"), "w", encoding="utf-8") as handle:
            both: config.Block = {"enabledPlugins": {PLUGIN_ID: True, ORCHESTRATION_ID: True}}
            json.dump(both, handle)
        short_of, said = orchestration_plugin(stage, stating, True)
        check("and is not short of it once it resolves", not short_of and "yes — " in said)
        with open(os.path.join(cfg, "settings.json"), "w", encoding="utf-8") as handle:
            json.dump(user_scope, handle)
        short_of, said = orchestration_plugin(stage, None, True)
        check("a project whose own file was refused has its need for it unestablished, never a "
              "file stating nothing", not short_of and "unestablished" in said
              and "states no" not in said)
        # Enabled for the project alone, the plugin resolves; and a project's own `false` still
        # turns off what user scope turned on, the most local file answering first.
        scoped = os.path.join(stage, "project-scoped")
        os.makedirs(os.path.join(scoped, ".claude"))
        with open(os.path.join(scoped, ".claude", "settings.json"), "w",
                  encoding="utf-8") as handle:
            project_on: config.Block = {"enabledPlugins": {ORCHESTRATION_ID: True}}
            json.dump(project_on, handle)
        on_here, why_here = resolution(os.path.join(scoped, ".claude"), ORCHESTRATION_ID)
        check("a plugin enabled at project scope resolves there",
              on_here and "enabled for this project" in why_here)
        with open(os.path.join(scoped, ".claude", "settings.local.json"), "w",
                  encoding="utf-8") as handle:
            local_off: config.Block = {"enabledPlugins": {PLUGIN_ID: False}}
            json.dump(local_off, handle)
        off_here, why_off = resolution(os.path.join(scoped, ".claude"))
        check("and a project's local `false` turns off what user scope enabled",
              not off_here and "settings.local.json" in why_off)

        # A project this toolkit can fully serve: its own configuration, a registered adapter,
        # and every carrier it holds mapping to a role something here ships.
        served = os.path.join(stage, "fully-served")
        os.makedirs(os.path.join(served, ".claude", SKILLS_DIR, "its-filer"))
        with open(os.path.join(served, ".claude", SKILLS_DIR, "its-filer", "SKILL.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\nname: its-filer\n---\n")
        with open(os.path.join(served, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(example_text)

        # And one it cannot: no configuration of its own, and a carrier whose role the toolkit
        # this run is held against does not ship. ⛔ That toolkit is the real one with one
        # carrier withheld, below, rather than a role nothing ships today: the loop's every role
        # ships, and an arm resting on one that does not breaks the day a sibling ships it.
        short = os.path.join(stage, "not-served")
        os.makedirs(os.path.join(short, ".claude", SKILLS_DIR, "its-summary"))
        with open(os.path.join(short, ".claude", SKILLS_DIR, "its-summary", "SKILL.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("---\nname: its-summary\n---\n")

        # And one nothing can be said about: a carrier the map does not name.
        opaque = os.path.join(stage, "unmapped")
        os.makedirs(os.path.join(opaque, ".claude", SKILLS_DIR, "nobody-named-this"))
        with open(os.path.join(opaque, ".claude", SKILLS_DIR, "nobody-named-this", "SKILL.md"),
                  "w", encoding="utf-8") as handle:
            handle.write("---\nname: nobody-named-this\n---\n")
        with open(os.path.join(opaque, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(example_text)

        carriers_file = os.path.join(stage, "carriers.yaml")
        with open(carriers_file, "w", encoding="utf-8") as handle:
            handle.write("carriers:\n"
                         "  its-filer: { role: file }\n"
                         "  its-summary: { role: session_summary }\n")

        def run(argv: list[str]) -> tuple[int, str]:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                status = main(argv)
            return status, buffer.getvalue()

        code, text = run([served, "--carriers", carriers_file, "--no-host"])
        check("a project this toolkit can fully serve is READY, and the run exits 0",
              code == 0 and "VERDICT                   READY" in text)
        check("and it is not reported for a missing always-loaded ceiling, which it states",
              ALWAYS_LOADED_CEILING not in text)

        check("a project stating no performance target is told so, and stays READY",
              f"performance               none stated (`{config.PERFORMANCE_TARGETS}`)" in text)
        targeted = os.path.join(stage, "a-performance-target")
        shutil.copytree(served, targeted)
        held_to = config.as_block(yaml.safe_load(example_text))
        held_to[config.PERFORMANCE_KEY] = {"targets": [{
            "name": "start-up time", "command": "a-measuring-command", "figure": "ms",
            "max": 200}]}
        held_to["done"] = [{"check": config.PERFORMANCE_DONE, "answered_by": "procedure",
                            "stop": "a stop"}, *config.as_list(held_to.get("done"))]
        with open(os.path.join(targeted, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(yaml.safe_dump(held_to, sort_keys=False, allow_unicode=True))
        code, held_text = run([targeted, "--carriers", carriers_file, "--no-host"])
        check("one that states a target has it counted and named, and stays READY",
              code == 0 and "performance               1 stated: start-up time" in held_text
              and "VERDICT                   READY" in held_text)

        check("a project listing no product document is told so, and stays READY",
              f"product documents         none listed (`{config.PRODUCT_DOCUMENTS_FILES}`)" in text)
        described = os.path.join(stage, "a-list-of-documents")
        shutil.copytree(served, described)
        listing = config.as_block(yaml.safe_load(example_text))
        listing[config.PRODUCT_DOCUMENTS_KEY] = {"files": ["README.md"]}
        with open(os.path.join(described, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(yaml.safe_dump(listing, sort_keys=False, allow_unicode=True))
        listed_code, listed_text = run([described, "--carriers", carriers_file, "--no-host"])
        check("one that lists some has them named, with the same verdict and exit status",
              listed_code == 0 and "product documents         1 listed: README.md" in listed_text
              and "VERDICT                   READY" in listed_text)
        for case, lists, refused_there in (
                ("states neither its full suite nor that it has no tests", False, True),
                ("states its full suite", True, False),
                ("states that it has no tests", False, False),
                ("cuts no release", False, False)):
            releasing = os.path.join(stage, f"release-{case.replace(' ', '-')}")
            shutil.copytree(served, releasing)
            cut = config.as_block(yaml.safe_load(example_text))
            suites = config.as_block(cut.get("test_tiers"))
            suites.pop("at_release", None)
            if lists:
                its_host = config.as_block(cut.get("host"))
                suites["at_release"] = {"full_suite": [
                    {"workflow": one.get("workflow")}
                    for one in config.as_blocks(its_host.get("checks"))]}
            if case == "states that it has no tests":
                suites["at_release"] = {"no_tests": "a planted reason"}
            if case == "cuts no release":
                cut["release"] = {"carrier": "none", "absent_reason": "a planted reason"}
            with open(os.path.join(releasing, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(cut, sort_keys=False, allow_unicode=True))
            code, said_there = run([releasing, "--carriers", carriers_file, "--no-host"])
            says_there = "every release is refused" if refused_there else "nothing"
            check(f"a project that {case} is told {says_there}, and stays READY",
                  code == 0 and "VERDICT                   READY" in said_there
                  and (f"release tests             neither stated (`{config.FULL_SUITE}`"
                       in said_there) is refused_there)
        for cuts, lines in ((False, 0), (True, 1)):
            several = config.as_block(planted_configs._a_collection_example())
            if cuts:
                several["release"] = {"carrier": "list", "publishes_packages": False,
                                      "changelog_ci_owned": False,
                                      "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
            read = config.load_text(json.dumps(several, default=str), ".", check_paths=False)
            check(f"several code roots are read root by root, a release {'cut' if cuts else 'not cut'}",
                  len(release_tests_lines(read)) == lines)

        import install  # noqa: PLC0415

        def of_several(name: str, plain: str | None = None) -> str:
            at = os.path.join(stage, name)
            shutil.copytree(served, at)
            data = config.as_block(planted_configs._a_collection_example())
            code_roots = config.as_block(config.as_block(data["roots"])["code"])
            for root, entry in code_roots.items():
                config.as_block(entry)["path"] = root
                os.makedirs(os.path.join(at, root))
                for one in config.as_block(config.as_block(entry).get("command_roots")).values():
                    if "path" in config.as_block(one):
                        config.as_block(one)["path"] = "a-package"
                        os.makedirs(os.path.join(at, root, "a-package"))
                if root != plain:
                    install._a_repository(os.path.join(at, root))
            data["checks_local"] = []
            config.as_block(data["test_tiers"]).pop("at_release", None)
            with open(os.path.join(at, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
            return at

        def run_or_raise(argv: list[str]) -> tuple[int, str]:
            try:
                return run(argv)
            except Exception as error:
                return -1, f"it raised {type(error).__name__}: {error}"

        def after(text: str, label: str) -> list[str]:
            lines = text.splitlines()
            at = next((i for i, one in enumerate(lines) if one.startswith(f"  {label:<26}")), None)
            if at is None:
                return []
            rest = lines[at + 1:]
            more = next((i for i, one in enumerate(rest) if one[:28].strip()), len(rest))
            return [one[28:] for one in lines[at:at + 1 + more]]

        flags = ["--carriers", carriers_file, "--no-host"]
        several_at = of_several("several-roots")
        code, text = run_or_raise([several_at, *flags])
        check("a project with several code roots gets a verdict of its own",
              code in (0, 1) and "VERDICT" in text and "CANNOT ESTABLISH" not in text)
        for label in ("always-loaded", "checks before a push", "local tests"):
            said_of = after(text, label)
            check(f"its `{label}` lines each open on the root they are about, and name both",
                  bool(said_of) and all(one.startswith(("app: ", "site: ")) for one in said_of)
                  and {one.split(":")[0] for one in said_of} == {"app", "site"})
        code, text = run_or_raise([of_several("one-plain-root", plain="site"), *flags])
        said_of = after(text, "always-loaded")
        check("a root git cannot list has its total not established, in the summary too, and the "
              "other its total",
              code == 2 and "one-plain-root: always-loaded total of the root site: " in text
              and any(one.startswith("site: not established — ") for one in said_of)
              and any(one.startswith("app: ") and "tokens held" in one for one in said_of))

        this = sys.modules[__name__]
        real_lines = local_checks_lines

        def refused_at_site(loaded: config.Config) -> list[str]:
            if loaded.root_key == "site":
                raise config.ConfigError("host.checks", "a planted refusal")
            return real_lines(loaded)

        setattr(this, "local_checks_lines", refused_at_site)
        try:
            code, text = run_or_raise([several_at, *flags])
        finally:
            setattr(this, "local_checks_lines", real_lines)
        said_of = after(text, "checks before a push")
        check("a fact refused for one root is not established for it by name, and exits 2",
              code == 2 and any(one.startswith("app: on") for one in said_of)
              and any(one.startswith("site: not established — ") and "a planted refusal" in one
                      for one in said_of) and "local tests of" not in text)

        raising = os.path.join(stage, "raises-while-read")
        shutil.copytree(served, raising)
        last = os.path.join(stage, "read-after-it")
        shutil.copytree(served, last)
        real_total = always_loaded

        def refused_total(project_dir: str, loaded: config.Config | None,
                          missed: list[str]) -> bool:
            if project_dir == raising:
                raise ValueError("a planted fault")
            return real_total(project_dir, loaded, missed)

        setattr(this, "always_loaded", refused_total)
        try:
            code, text = run_or_raise([served, raising, last, *flags])
        finally:
            setattr(this, "always_loaded", real_total)
        check("one project that cannot be read leaves the others their verdicts, and exits 2",
              code == 2 and text.count("VERDICT                   READY") == 2
              and "CANNOT ESTABLISH — ValueError: a planted fault" in text
              and after(text, "ready") == ["fully-served, read-after-it"]
              and after(text, "no answer") == ["raises-while-read"])
        code, text = run_or_raise([served, *flags])
        check("a project with one code root has no line naming a root",
              code == 0 and "code roots" not in text and "code: " not in text)
        collected = os.path.join(stage, "a-collection-of-one")
        shutil.copytree(served, collected)
        in_one = config.as_block(yaml.safe_load(example_text))
        config.as_block(in_one["roots"])["code"] = {"only": {"path": "."}}
        with open(os.path.join(collected, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(yaml.safe_dump(in_one, sort_keys=False, allow_unicode=True))
        code, text = run_or_raise([collected, *flags])
        check("nor has one stating its root as a collection of one",
              code == 0 and "code roots" not in text and "only: " not in text)

        def refused_walk(over: port.Port,
                         roots: list[int]) -> tuple[dict[int, str], list[str]]:
            raise config.ConfigError("host.repo", "a planted refusal")

        real_walk, real_root = blocked_by_closure, SKILLS_ROOT
        setattr(this, "blocked_by_closure", refused_walk)
        setattr(this, "SKILLS_ROOT", served)
        try:
            code, text = run_or_raise([served, "--carriers", carriers_file,
                                       "--migration-items", "1"])
        finally:
            setattr(this, "blocked_by_closure", real_walk)
            setattr(this, "SKILLS_ROOT", real_root)
        check("a refused walk of the blockers is not established, never nothing open",
              code == 2 and "a planted refusal" in text and "nothing open blocks" not in text)

        # § 11: the window threshold's three answers, each reported and none a verdict.
        check("and its window threshold is reported as the number it states",
              "window threshold          200000 tokens" in text)
        for how, window, wanted in (
                ("not stated, naming the key", None,
                 f"not stated (`{config.WINDOW_THRESHOLD}`)"),
                ("declined, with its reason", "a planted reason", "declined — a planted reason")):
            answering = os.path.join(stage, f"window-{'declined' if window else 'undecided'}")
            shutil.copytree(served, answering)
            replanted = config.as_block(yaml.safe_load(example_text))
            context = config.as_block(replanted.get("context"))
            context.pop("window", None)
            if window is not None:
                context["window"] = {"absent_reason": window}
            with open(os.path.join(answering, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(replanted, sort_keys=False, allow_unicode=True))
            code, text = run([answering, "--carriers", carriers_file, "--no-host"])
            check(f"a window threshold is reported {how}, and the project stays READY",
                  code == 0 and wanted in text and "VERDICT                   READY" in text)

        planted_checks: list[config.Value] = [
            {"workflow": "Reads the change", "mirrors": "true", "triggers": "push -> *",
             "not_locally": "it reads the open change"},
            {"workflow": "Absent tool", "mirrors": "a-tool-nobody-has --version",
             "triggers": "push -> *"},
            {"workflow": "No command", "triggers": "push -> *"},
            {"workflow": "Runs", "mirrors": "true and more", "triggers": "push -> *"}]
        settings: list[tuple[str, config.Block, list[str], str]] = [
                ("on where unstated, naming each check that will not run there and why",
                 {"checks": planted_checks},
                 ["on — a push waits", "Reads the change: it reads the open change",
                  "Absent tool: `a-tool-nobody-has` is not installed",
                  "No command: the project states no local command"], "will not run there: Runs"),
                ("off where the project turned it off", {"run_checks_locally": False},
                 ["checks before a push      off — "], "will not run there")]
        for how, host_says, expected, absent in settings:
            asking = os.path.join(stage, f"before-a-push-{len(expected)}")
            shutil.copytree(served, asking)
            replanted = config.as_block(yaml.safe_load(example_text))
            replanted["host"] = {**config.as_block(replanted.get("host")), **host_says}
            config.as_block(replanted.get("test_tiers")).pop("at_release", None)
            with open(os.path.join(asking, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(replanted, sort_keys=False, allow_unicode=True))
            code, text = run([asking, "--carriers", carriers_file, "--no-host"])
            check(f"the checks before a push are reported {how}, and the project stays READY",
                  code == 0 and all(said in text for said in expected) and absent not in text)

        a_suite: config.Block = {"tier": "unit", "needs": [], "started": "automatic",
                                 "selects": "a planted criterion"}
        for place, (how, tiers, wanted, unwanted) in enumerate((
                ("with no way to run locally is named with the key",
                 {"carrier": "list", "tiers": [a_suite]},
                 "`test_tiers.tiers[0].affected.command`", "\0"),
                ("with no way to run locally is said to hold every opening",
                 {"carrier": "list", "tiers": [a_suite]},
                 "no change can be opened while the unit suite", "a change opens only once"),
                ("that is opt-in is said to hold every opening",
                 {"carrier": "list", "tiers": [
                     {**a_suite, "started": "asked", "command": "a-planted-runner",
                      "affected": {"command": "a-planted-runner"}}]},
                 "it is opt-in (`started: asked`)", "a change opens only once"),
                ("that runs here is told what its output has to print",
                 {"carrier": "list", "tiers": [
                     {**a_suite, "affected": {"command": "a-planted-runner"}}]},
                 "printed how many tests ran, as `executed N`", "no change can be opened"),
                ("with an affected-tests command is not named as having no way",
                 {"carrier": "list", "tiers": [
                     {**a_suite, "affected": {"command": "a-planted-runner"}}]},
                 "runs the tests this change affects", "no way to run locally"),
                ("a project states none of, said as an absence",
                 {"carrier": "none", "absent_reason": "a planted reason"},
                 "`test_tiers.carrier: none`", "no way to run locally"))):
            answering = os.path.join(stage, f"local-{place}")
            shutil.copytree(served, answering)
            retiered = config.as_block(yaml.safe_load(example_text))
            retiered["test_tiers"] = config.as_value(tiers)
            if "opt-in" in how:
                retiered["checks_local"] = [
                    {"command": "a-planted-runner", "proves": "what one run establishes"}]
                retiered["spend_guard"] = {
                    **config.as_block(retiered.get("spend_guard")),
                    "deny": [{"command": "a-planted-runner", "reason": "planted"}]}
            with open(os.path.join(answering, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(retiered, sort_keys=False, allow_unicode=True))
            code, text = run([answering, "--carriers", carriers_file, "--no-host"])
            check(f"a unit suite {how}, and the project stays READY",
                  code == 0 and wanted in text and unwanted not in text
                  and "VERDICT                   READY" in text)

        hosted: config.Block = {"tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
                                "selects": "a planted criterion", "workflow": "A scenario run"}
        also_local: config.Block = {**hosted, "named": {"cases": "e2e/*.py",
                                                        "command": "a-planted-runner"}}
        for how, suite, setting, named in (
                ("a host workflow, the setting unset", hosted, None, True),
                ("a host workflow, the setting off", hosted, False, True),
                ("a host workflow, the setting on", hosted, True, False),
                ("one with a local command too", also_local, False, False),
                ("no end-to-end suite", a_suite, False, False)):
            driven = os.path.join(stage, f"end-to-end-{len(how)}")
            shutil.copytree(served, driven)
            retiered = config.as_block(yaml.safe_load(example_text))
            told: config.Block = {"carrier": "list", "tiers": [suite]}
            if setting is not None:
                told["remote_end_to_end"] = setting
            retiered["test_tiers"] = told
            host_stated = config.as_block(retiered["host"])
            host_stated["checks"] = [*config.as_list(host_stated.get("checks")), {
                "workflow": "A scenario run", "mirrors": "a-planted-suite",
                "triggers": "push -> *"}]
            with open(os.path.join(driven, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(yaml.safe_dump(retiered, sort_keys=False, allow_unicode=True))
            code, text = run([driven, "--carriers", carriers_file, "--no-host"])
            check(f"end-to-end scenarios, {how}: "
                  + ("named with both ways on" if named else "no line about the setting"),
                  code == 0 and ("`A scenario run` is a host workflow" in text) is named
                  and ("test_tiers.remote_end_to_end" in text) is named)

        # What a session of the target starts with is reported beside the verdict and moves
        # neither it nor the exit status, and nothing is written to a settings file for it.
        begun = session_start.Planted(os.path.join(stage, "session-start"), root=served)
        cfg_before = os.environ["CLAUDE_CONFIG_DIR"]
        try:
            os.environ["CLAUDE_CONFIG_DIR"] = begun.home
            shutil.copytree(os.path.join(cfg_before, "plugins"),
                            os.path.join(begun.home, "plugins"), dirs_exist_ok=True)
            begun.plugins("idle", "busy")
            with open(os.path.join(begun.home, "settings.json"), encoding="utf-8") as handle:
                enabled_there = config.as_block(json_value(handle))
            config.as_block(enabled_there["enabledPlugins"])[PLUGIN_ID] = True
            begun.put(os.path.join(begun.home, "settings.json"), enabled_there)
            argv = [served, "--carriers", carriers_file, "--no-host"]
            code, text = run(argv)
            check("a target with no stored transcript has its session start unread, still READY",
                  code == 0 and "session start             unread" in text
                  and "may be switched off" not in text)
            begun.session(
                *session_start.listed("Quiet Notes", "Loud Notes", plugins=("idle", "busy")),
                session_start.called("mcp__Loud_Notes__lookup"),
                session_start.called("Skill", skill="busy:do"), session_start.answered())
            before = session_start.every_file(stage)
            code, text = run(argv)
            check("a target's uncalled server and plugin are named and the called ones are not",
                  "plugin idle@market" in text and "server Quiet Notes" in text
                  and "busy@market" not in text and "Loud Notes" not in text)
            check("with the finding there it is READY and exits 0 all the same",
                  code == 0 and "VERDICT                   READY" in text)
            check("nothing of a call's arguments or result is printed",
                  session_start.MARKER not in text)
            check("and no file of the target or of the harness moved",
                  session_start.every_file(stage) == before)
            begun.session(*session_start.listed("claude.ai Dates", tool="list_events"))
            session_start.with_calendars(begun, "a-calendar")
            _, text = run(argv)
            check("a configured calendar's connector is said and not proposed",
                  "claude.ai Dates" in text and "server:claude.ai Dates" not in text)
        finally:
            os.environ["CLAUDE_CONFIG_DIR"] = cfg_before
            with open(os.path.join(served, ".claude", "mjolnir.yaml"), "w",
                      encoding="utf-8") as handle:
                handle.write(example_text)

        # ⛔ The same project with a ~120k-character `CLAUDE.md` and no always-loaded ceiling
        # (§ 38, the person's ruling on issue 787): not ready, naming the key. ⚠️ The count
        # reaching the file is the documents carrier's own suite: this file shells out to
        # nothing, so the fixture is no repository and its total reads as nothing tracked.
        unceiled = os.path.join(stage, "no-ceiling")
        shutil.copytree(served, unceiled)
        stripped = config.as_block(yaml.safe_load(example_text))
        config.as_block(stripped.get("documents")).pop("budget", None)
        with open(os.path.join(unceiled, ".claude", "mjolnir.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(yaml.safe_dump(stripped, sort_keys=False, allow_unicode=True))
        rules_body = "# Rules\n\n" + ("## A section\n\n" + "a rule\n" * 1500) * 10
        with open(os.path.join(unceiled, "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write(rules_body)
        code, text = run([unceiled, "--carriers", carriers_file, "--no-host"])
        check("a project stating no always-loaded ceiling is NOT READY, exit 1, naming the key",
              code == 1 and "NOT READY" in text and ALWAYS_LOADED_CEILING in text)
        check("and its always-loaded total is reported unread, never as nothing held",
              "always-loaded             unread" in text and "tokens held in the tree" not in text)

        real_carriers = shipped_carriers

        def withholding(plugin_root: str = PLUGIN_ROOT) -> list[tuple[str, str]]:
            return [(kind, name) for kind, name in real_carriers(plugin_root)
                    if shipped_word(kind, name, plugin_root) != "session_summary"]

        this_module = sys.modules[__name__]
        setattr(this_module, "shipped_carriers", withholding)
        try:
            code, text = run([f"{short}:github-issues", "--carriers", carriers_file, "--no-host"])
        finally:
            setattr(this_module, "shipped_carriers", real_carriers)
        check("a project it cannot serve is NOT READY and every gap is named",
              code == 1 and "NOT READY" in text
              and "no configuration written" in text and "1 role(s) unshipped" in text
              and "session_summary" in text)

        code, text = run([opaque, "--carriers", carriers_file, "--no-host"])
        check("a carrier nothing classifies is CANNOT ESTABLISH and exits 2, never NOT READY",
              code == 2 and "CANNOT ESTABLISH" in text and "NOT READY" not in text)
        # ⛔ And the summary's own buckets, which the line above does not reach: it tests the
        # words in the whole report, and the defect this arm was written against put the target
        # under `not ready` while the verdict line said CANNOT ESTABLISH. One fact, two answers.
        check("an unanswered target is in the summary's third bucket, not under not-ready",
              "no answer                 unmapped" in text
              and "not ready                 none" in text)

        # ⛔ And the two verdicts come out of one path: both targets in one run, each answered.
        code, text = run([served, f"{short}:github-issues",
                          "--carriers", carriers_file, "--no-host"])
        check("both verdicts come out of the same run, and not-ready decides the status",
              code == 1 and "READY" in text and "NOT READY" in text
              and "ready                     fully-served" in text
              and "not ready                 not-served" in text)

        # ⛔ No map is its own answer, and it names the invocation rather than the project.
        code, text = run([served, "--no-host"])
        check("no carrier map is unestablished and names the argument, not the project",
              code == 2 and "no carrier map was passed" in text)

        # ⛔ An empty target list measures nothing and says so.
        code, text = run(["--carriers", carriers_file, "--no-host"])
        check("an empty target list is reported, never resolved to nothing",
              code == 2 and "no target list was passed" in text
              and "no project was named" in text)

        # ⛔ And the targets measured are named, so no verdict reads as covering a project
        # nobody passed.
        code, text = run([served, "--carriers", carriers_file, "--no-host"])
        check("the report names which targets were measured",
              "targets                   fully-served" in text)

        # ⛔ A target with no checkout is placed too. ⚠️ Found by review on this change: that arm
        # returned to the loop without reaching any bucket, so the summary named the target under
        # `targets` and then said `none` on all three lines under it — a target measured and
        # placed nowhere, which reads exactly like a target nobody measured.
        gone = os.path.join(stage, "no-checkout-here")
        os.makedirs(gone)
        code, text = run([gone, "--carriers", carriers_file, "--no-host"])
        check("a target with no checkout is in the third bucket, not in none of them",
              code == 2
              and "no answer                 no-checkout-here" in text
              and "targets                   no-checkout-here" in text)
    finally:
        if was is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = was
        shutil.rmtree(stage, ignore_errors=True)

    print()
    if problems:
        print(f"{len(problems)} propert{'y' if len(problems) == 1 else 'ies'} this check claims "
              "about itself does not hold.")
        return 1
    print("Every property this check claims about itself holds, and the loop's size agrees with "
          "the surface.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
