#!/usr/bin/env python3
"""The configuration reader every role runs on.

A project states its facts once, in `.claude/mjolnir.yaml` relative to its
**skills root**, and a copy of the surface -- `config/schema.md`, beside this
script or in the skills root that ships it, which `surface_for` decides -- is the
single statement of what those facts are. This module is the one piece of code
that turns that file into values a role can act on: it resolves the path, applies
the surface's defaults, and refuses a configuration the surface does not allow,
naming the key so the person reading the failure knows what to write.

Three things it deliberately does not do:

  * **It carries no default and no closed set of its own.** Every default is
    read at run time from the `# default` marker on a key's line in the
    surface's fenced blocks, and every closed set of values -- status roles,
    status writers, readiness checks, each `carrier`, and every other
    alternation the surface states -- is read from the same blocks and enforced
    at the key that states it. A value restated here would be a second
    statement of one fact, which is the defect this toolkit exists to delete
    rather than a maintenance burden to absorb. Adding a status role to the
    surface therefore changes what this reader accepts without changing this
    reader.

    ⚠️ It does carry *sentinels* -- `none` for an absent carrier or tracker,
    `never` for a writer the procedure may not use, and the two § 13 members a
    rule is written against: `local`, the check whose source is § 17's facet,
    and `procedure`, the answerer a command is run by. Each is a member of a set
    the surface states, and which member a rule turns on is the part an alternation
    cannot say. No count of them is given here -- the first form of this
    sentence said *four* and was stale the moment § 13 added two. Every one is
    held to the surface by the self-test rather than by inspection, so renaming
    one there reddens the build instead of silently turning off the rule that
    depends on it.
  * **It infers no root.** `roots.code` is read, never derived from the working
    directory or from `git rev-parse` -- both would do something plausible first
    and be wrong wherever the two roots differ.

    ⚠️ And **it picks no root** where § 1's collection states several. One view
    per root is resolved and validated as a configuration of one repository; a
    project-level read of a fact some root states for itself is refused with the
    roots named, rather than answered from the first of them. Which root a work
    item belongs to is stated nowhere on the surface yet, so the key reaching
    `root()` comes from a person or an invocation.

    ⚠️ The **skills root** is the one root no configuration can state, because it
    is where the configuration is found. The surface rules it the directory the
    role was invoked in, which is this reader's default, and `--skills-root` is
    how a role addresses a project it is not standing in. That is a definition
    rather than an inference -- the test the surface states is whether a project
    could have written the value down -- and because it cannot be checked, every
    resolution reports what § 1 requires a role to name before it acts. Which
    items those are is § 1's list, not a second one here.
  * **It does not decide what a role then does.** It reports what a
    configuration cannot support; acting on that is the role's business.

**Absence is a configuration, not a gap.** `tracker.kind: none`, an empty
`statuses` list, an empty `readiness` list, an empty `done` list,
`host.checks: []`, `checks_local: []`, and a facet whose `carrier` is `none`
with a stated `absent_reason` all load silently and are not misconfigurations.
An *unset* carrier is. `unavailable()` is how a role says what it cannot do
without any of those reading as a broken install.

Usage:
    config.py [--skills-root DIR]   print the resolved configuration as JSON
    config.py --command CMD [--command-root NAME] [--root ROOT]
                                    resolve one command against § 1's command
                                    roots: what to run, the directory to run it
                                    in, and whether that directory is there
"""

from __future__ import annotations

import argparse
import copy
import fnmatch
import io
import itertools
import json
import math
import os
import re
import shlex
import sys
import tempfile
from datetime import date
from typing import TYPE_CHECKING, Callable, Iterator, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _command_words import marked_calls, outermost, segments  # noqa: E402
from _credentials import credentials  # noqa: E402
from _values import (  # noqa: E402
    Block as Block, ConfigError as ConfigError, Facts as Facts, Value as Value, _at as _at,
    _block_at as _block_at, _block_under as _block_under, _list_at as _list_at,
    _load_yaml as _load_yaml, _must_block as _must_block, _must_list as _must_list,
    _must_text as _must_text, _yaml, as_block as as_block, as_blocks as as_blocks,
    as_list as as_list, as_text as as_text, as_texts as as_texts, as_value as as_value,
)
from _key_inventory import (  # noqa: E402
    GROUPING_KEY as GROUPING_KEY, ONE_GROUPING as ONE_GROUPING, _fences as _fences, _get as _get,
    _grouping_keys as _grouping_keys, _groupings as _groupings, _remember, undeclared,
)


# --- where things are ------------------------------------------------------
#
# Paths relative to this file, never to the working directory. A role invokes
# this script by the absolute path the harness substitutes for
# ${CLAUDE_PLUGIN_ROOT}, and the shell it runs in may be anywhere.

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURFACE = os.path.join(PLUGIN_ROOT, "config", "schema.md")
EXAMPLES = os.path.join(PLUGIN_ROOT, "config", "examples")


def surface_parts(index: str) -> list[str]:
    """The part files of the surface whose index is `index`, in reading order.

    The parts sit in the directory beside the index named as the index is without its
    extension, and their names sort into the surface's order. A copy with no such directory is
    one file, and has no parts.
    """
    parts = os.path.splitext(index)[0]
    if not os.path.isdir(parts):
        return []
    return sorted(os.path.join(parts, n) for n in os.listdir(parts) if n.endswith(".md"))


def read_surface(index: str | None = None) -> str:
    """The surface's whole text: every part in order, the first carrying the surface's title.

    ⛔ Every reader that parses the surface for a rule, a key or a heading reads it through this
    and never opens the index, which lists the parts and states nothing. A copy carrying no parts
    -- an older one a skills root ships, or one a self-test plants -- is read as it stands.
    """
    path = SURFACE if index is None else index
    parts = surface_parts(path)
    if not parts:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    pieces = []
    for part in parts:
        with open(part, encoding="utf-8") as handle:
            pieces.append(handle.read())
    return "\n".join(pieces)


def open_surface(index: str | None = None) -> io.TextIOWrapper:
    """`read_surface` as a stream, for a reader written against an open file.

    The stream is the type `open` hands back, decoding and translating line endings as `open`
    does, so a reader that opens another file under the same name reads the same type there.
    """
    text = read_surface(index).encode("utf-8")
    return io.TextIOWrapper(io.BytesIO(text), encoding="utf-8")

# The tree the plugin sits in. Where the plugin is installed into a project
# that is itself configured -- this toolkit building itself is the case that
# matters -- the self-test holds that configuration too. An adopter who
# installs the plugin from elsewhere simply has no file here, and the check is
# skipped rather than failed.
REPO_ROOT = os.path.dirname(os.path.dirname(PLUGIN_ROOT))

# Where the plugin sits inside the tree that carries it, derived from where this
# file actually is rather than stated. It is how `surface_for` below asks whether
# a skills root carries a surface of its own, and deriving it is what keeps the
# marketplace's own layout a single statement: the source path is declared once,
# in the marketplace manifest, and a copy of it here would be a second.
PLUGIN_IN_REPO = os.path.relpath(PLUGIN_ROOT, REPO_ROOT)

# Where a project's own configuration sits under its skills root. Stated once
# here because the surface states it in prose rather than as a key: a project
# does not get to move it, or a role would have to be told where to look.
CONFIG_PATH = os.path.join(".claude", "mjolnir.yaml")

# § 10's least `wait_holds_for`: the longest a waiter goes between two of its own
# readings -- the wait's rest plus the longest probe the reader admits -- so a
# place in line is never given up while its waiter is still waiting.
# `_enforce_suite.py` holds this to its own figures.
WAIT_HOLDS_LEAST = 10
# The same where the resource states `room`: the waiter's own reading then runs that
# command too, and asks about backgrounded work, before it reads the line again.
WAIT_HOLDS_LEAST_ASKING_ROOM = 25

# § 10's form of a `shared_as`: what several projects' configurations meet on, so it is
# held to a spelling that two people writing the same name cannot vary.
SHARED_NAME = re.compile(r"[a-z0-9][a-z0-9._-]*")

# The markers that make the surface machine-readable. These are read as one
# semicolon-separated clause of a key's trailing comment; every clause of a
# comment is scanned, not just the last one, so a key that states prose and a
# marker together -- `# stated, never inherited; required` -- carries both.
#
# ⚠️ Two markers are not of that shape, being comment lines of their own for the
# same reason -- the key they name has no line left to hang a clause on, or never
# had one. `RETIRED_CLAUSE` is declared with the reader that uses it; the
# procedure-only pair is here, because `surface_facts` below is what reads it.
#
# `# procedure: <key>` is the clause the surface states under § The file itself,
# which says what it means and why it names a bare key; this reader performs it.
# ⛔ No list of those keys lives in this module: the clause is the statement, so
# a rule that becomes procedure is one marker on the surface and no edit here --
# the division every other marker has, and the one the retired `REQUIRED` table
# lost by keeping a copy.
PROCEDURE_CLAUSE = re.compile(r"^#\s*procedure\s*:\s*(?P<key>[A-Za-z_][\w-]*)$")

# ⛔ And a clause that means to be that marker and does not parse is refused
# rather than dropped: a mistyped clause leaves the surface reading as refusing
# a key and this reader refusing nothing, green. ⚠️ The retirement class is not
# that exposed -- a mistyped `# retired:` clause for a key already in `RETIRED`
# reddens the set arms below -- so the hole is specific to a *newly* marked key
# whose clause is mistyped, which is this class's whole state.
#
# ⛔ The guard is the **complement** of the clause and not a second grammar of
# near misses, because the two spellings that slipped between the first draft's
# pair were the obvious ones: a space before the colon, which the clause rejected
# and the guard exempted, and a capitalised keyword, which neither read. Any
# own-line comment inside a fence opening with the marker word and not parsing is
# refused, case included.
#
# ⚠️ **What that costs is stated rather than discovered**: a fence comment of its
# own whose first word is *procedure* is refused even where it meant to be
# English, and the remedy is to write that sentence in the prose beside the
# block, where every other sentence on this surface already lives. Measured
# before taking it: of the own-line comments inside this surface's fences, every
# one is a marker and none is prose.
PROCEDURE_NEAR_MISS = re.compile(r"^#\s*procedure\b", re.I)
#
# `# default` means the value shown on the line is the default, and
# `# default: <value>` states one the line does not show -- which is how a key
# whose value is an alternation declares which arm of it applies.
DEFAULT_CLAUSE = re.compile(r"^default(?:\s*:\s*(?P<literal>.+))?$")

# `# required` means every project writes the key, and its absence is refused.
# ⛔ Matched as the *bare* clause on purpose. A key whose requiredness depends on
# another key's value says so with the conditional marker below, or -- where the
# refusal carries an argument a marker's message cannot, as §§ 10, 11 and 12's
# each do -- in prose beside the key and in a rule of its own. Either way it is a
# different question from "must this key be written at all" and must not be
# answered by this marker. A key with neither marker is legitimately unset.
REQUIRED_CLAUSE = re.compile(r"^required$")

# `# required_when: <key> = <value>` means the key is required exactly where that
# other key holds that value, and refused as missing only then. It is what a flat
# list of required paths cannot express: § 3's per-kind tracker blocks are each
# required by one `tracker.kind` and meaningless under the others, so a bare
# `# required` would refuse every project on every other tracker, and nothing at
# all is what they did instead -- a block naming a kind and omitting the keys that
# address it loaded clean and failed at the first operation.
#
# ⚠️ Written as a token and not as the English the surface already uses beside
# every `absent_reason` line -- `# required when carrier is none`, prose about a
# rule another marker performs. ⛔ No count of those lines is carried here: the
# first form of this comment said *four*, there were five, and a facet landing
# while the change was open made it six. A grammar matching that English reads
# each of them as a condition on the bare sibling `carrier`, which no dotted path
# from the top of the file resolves. Measured: with the guard below in place every
# example then stops loading, and **with the guard removed the same conditions are
# silently inert** -- which is the worse half and the reason the marker is a token
# rather than the guard being the whole answer.
#
# ⛔ The condition is read, so it cannot be a condition nothing can meet: the
# referenced key must be one the surface declares, and the value one its
# alternation states where it states one. Both are refused below rather than
# skipped, because a marker whose condition never fires is a requirement nobody
# enforces that reads exactly like one somebody does.
#
# ⚠️ Neither guard is sufficient, and the limits are stated rather than implied.
# The value is compared as the **text** the surface states, so a condition on a
# number or a boolean cannot fire; and the surface declares some keys only inside
# a fence that opens at an indent or shows one entry of a list, where no absolute
# path reaches them at all. What catches both is the self-test asserting that each
# marked condition is met by some example -- a condition no example meets is the
# one thing a loader cannot tell from a condition no project happens to meet.
REQUIRED_WHEN_CLAUSE = re.compile(
    r"^required_when\s*:\s*(?P<on>[A-Za-z_][\w.]*)\s*=\s*(?P<value>[\w-]+)$"
)

# ⛔ And a clause that *means* to be the marker and does not parse is refused
# rather than dropped. Measured on this change: `= "trello"` (the value quoted,
# as every other value on this surface is), `== trello`, `= trello.com` and
# `required when: …` each left `re.match` empty, so the surface read as marking a
# key and the reader enforced nothing for it -- and for a key not yet in the
# inventory below, the whole suite stayed green. This is the same refusal
# `# absent_reason` gets when it sits where nothing reads it.
#
# ⚠️ It demands the colon, which is what separates a mistyped marker from the
# English prose above: `required when carrier is none` carries none and must stay
# prose, while `required_when` on its own is a marker whoever wrote it meant.
REQUIRED_WHEN_NEAR_MISS = re.compile(r"^(?:required[_ ]when\s*:|required_when\b)")

# `# absent_reason` beside a `carrier` marks the facet as having a real absent
# case: `carrier: none` is then accepted only with a stated reason, and the
# facet is reported in `unavailable()`. The alternative was a list of such
# facets in this module, which is what left the reader with a second statement
# of which absences are deliberate -- and a sixth facet invisible to both rules.
ABSENT_REASON_CLAUSE = re.compile(r"^absent_reason$")

# `# private` beside a key declares its *value* as one a repository may not be
# able to hold, so § 28's facet may list the key and resolve it from the file
# that facet points at. The mark is the whole of what makes a key eligible, and
# the alternative was a list of eligible paths in this module -- which is the
# second statement of the surface every marker here exists to delete.
#
# ⛔ Refused on a `carrier` and on a `kind`, and on § 28's own block. ⚠️ The
# reason is that section's and is not copied here; what is local to this module
# is that refusing at the *mark* rather than at the list is what keeps a surface
# from reading as offering something no configuration may use.
PRIVATE_CLAUSE = re.compile(r"^private$")

# The keys a private mark may not sit on, by their last segment, and the facet's
# own block. ⛔ Spelled here rather than at the point of refusal because the
# refusal and § 28's prose have to name the same three things.
PRIVATE_FORBIDDEN_ON = ("carrier", "kind")
PRIVATE_KEY = "private"
PRIVATE_SOURCE_PATH = f"{PRIVATE_KEY}.source"
PRIVATE_KEYS_PATH = f"{PRIVATE_KEY}.keys"
PRIVATE_FILE = "file"
PRIVATE_NONE = "none"

# `# private_block` beside a key declares the whole block under it as one a
# repository may be barred from holding although every key in it is a rule, so
# § 28's `blocks` may name it and the private file supplies it whole. ⛔ A
# separate mark from `# private` and never implied by it: that mark is the bound
# between a value and a rule, and a block mark is the one place a rule may leave
# review -- named on the surface, given a reason in the tracked file. Refused
# where `# private` is, for the reason stated there.
PRIVATE_BLOCK_CLAUSE = re.compile(r"^private_block$")
PRIVATE_BLOCKS_PATH = f"{PRIVATE_KEY}.blocks"

# `# unread` beside a key declares that no role on the surface acts on any value
# of it but its default. A stated value is still held to the key's alternation,
# so a misspelling is refused as it is anywhere else; one that differs from the
# default is then resolved to the default and reported in `unavailable`, naming
# the value and the section that says nothing reads it. § 46 states the rule.
#
# ⛔ The mark is the whole statement of which keys are unread, and a role that
# starts reading a key removes it there. A list here would be the second
# statement every marker in this module exists to delete, and would go on
# reporting a key as unread after its reader landed.
UNREAD_CLAUSE = re.compile(r"^unread$")
# ⛔ The complement, for `# procedure`'s reason: a clause meaning to be the mark
# and not parsing would leave a stated value acting as though it were read.
UNREAD_NEAR_MISS = re.compile(r"^unread\b", re.I)

# `# suggested` beside an optional key declares the value shown as one setup offers
# with the key's question, and `# suggested: <value>` one the line does not show.
# ⛔ Never a default: this reader applies it to nothing, so a project that stated
# neither the key nor an `absent_reason` in its block is *undecided*, which
# `Config.undecided` lists and § What a project is asked says who is told.
SUGGESTED_CLAUSE = re.compile(r"^suggested(?:\s*:\s*(?P<literal>.+))?$")
# ⛔ The complement, for `# procedure`'s reason: a clause meaning to be the mark
# and not parsing would leave the key silently unasked.
SUGGESTED_NEAR_MISS = re.compile(r"^suggested\b", re.I)

# `# port: <directory>` beside a `kind` declares that key as a port's kind, and
# the clause's value as the directory the implementations behind it live in. The
# section the marked block sits under is the third fact it carries, and it is not
# in the clause at all: it is where that port's operation list is read from, so a
# contract can hold two ports to two tables without either being read as the
# other's. § 26 states the rule; this reader performs it.
#
# ⛔ Only the directory is in the clause, and the port's **name** is the key's own
# path. A clause carrying a name as well would be a second spelling of a path the
# line already states, free to disagree with it -- which is the shape every other
# marker here was written to avoid.
PORT_CLAUSE = re.compile(r"^port\s*:\s*(?P<package>[a-z][a-z0-9_]*)$")

# ⛔ And a clause that means to be it and does not parse is refused rather than
# dropped, which is `# required_when`'s rule one marker over and for the identical
# reason: left unparsed, the surface reads as declaring a port and this reader
# declares none, so the contract finds one operation list where two are stated and
# refuses every configuration -- or finds the wrong one and refuses nothing.
#
# ⚠️ It demands the colon, so the English word is still writable in prose beside a
# block. What it does not demand is a value this reader can check: whether the
# directory is there at all is the contract's question rather than this one's, an
# absent directory being a port with nothing installed rather than a surface that
# does not say what it meant.
PORT_NEAR_MISS = re.compile(r"^port\s*:")

# The key a port's kind is written on. ⛔ Grammar rather than a list of ports: the
# marker is refused anywhere else, the way `# absent_reason` is refused off a
# `carrier`, because a port is addressed by the kind a project states and a marker
# on any other key declares a port nothing can resolve.
PORT_KEY = "kind"

# The two kinds of § 26's destination port this reader has to tell apart, spelled
# out because which member of an alternation means what is not something the
# alternation says -- the discipline the contract beside this module already
# applies to its own two writer words. Both are held to the surface's own set by
# the self-test, so renaming one there reddens the build instead of silently
# turning a report into the wrong words.
#
# ⛔ They are read to say what a configuration cannot do and for nothing else. What
# each absence leaves an operation doing is the port's to report, a capability
# being the adapter's fact (§ 3), so neither of these reaches a fallback.
NO_DESTINATION = "none"
FILE_DESTINATION = "file"
SHEET_DESTINATION = "google-sheet"

# The file kind's one key, and where it sits. ⛔ Spelled once here rather than in
# each of the three places that read it -- the two reports and the load-bearing
# list -- since those three disagreeing is the whole failure mode this reader is
# built to not have.
DESTINATION_BLOCK = "day_log.destination"
OUT_DIR_KEY = "out_dir"
OUT_DIR_PATH = f"{DESTINATION_BLOCK}.{OUT_DIR_KEY}"
DESTINATION_KIND_PATH = f"{DESTINATION_BLOCK}.kind"

# The spreadsheet kind's own keys, spelled here for the same reason the file
# kind's one is: the marked-private inventory, the report of what a
# configuration cannot do, and the load-bearing absence list each read them, and
# those three disagreeing is the failure this reader is built to not have.
#
# ⛔ **Three keys and not one**, which is the kind's shape rather than a choice
# here: § 26 addresses a spreadsheet by an identifier *and* a tab, and the
# column mapping is what makes the sheet's own layout the project's. A kind
# addressed by two values and configured by a third has no single key whose
# absence means *no store*, so each is reported by name.
SHEET_KEY = "sheet"
SHEET_TAB_KEY = "tab"
SHEET_COLUMNS_KEY = "columns"
SHEET_PATH = f"{DESTINATION_BLOCK}.{SHEET_KEY}"
SHEET_TAB_PATH = f"{DESTINATION_BLOCK}.{SHEET_TAB_KEY}"
SHEET_COLUMNS_BLOCK = f"{DESTINATION_BLOCK}.{SHEET_COLUMNS_KEY}"

# ⛔ The mapping is reported **per role** and not as a block. The surface declares
# a key per role rather than one for the mapping -- a project supplies a word
# apiece -- so a report naming the block would name no key this surface states,
# and a project reading it would not know which of the three it is short of.
SHEET_COLUMN_PATHS = [
    f"{SHEET_COLUMNS_BLOCK}.{role}" for role in ("date", "hours", "description")
]
SHEET_KEYS = [SHEET_PATH, SHEET_TAB_PATH, *SHEET_COLUMN_PATHS]

# § 29's run port, read for the one thing this reader may say about it: that a
# configuration states a host whose runs nothing here can be asked about. ⛔ The
# word is the shared one above and is deliberately not spelled a second time --
# `none` means *addresses nothing* for every port the surface declares, and two
# spellings of it would be free to disagree about which kind is the absent one.
RUNS_BLOCK = "host.runs"
RUNS_KIND_PATH = f"{RUNS_BLOCK}.kind"

# § 9's chat source, spelled once here for the reason the destination's keys
# above are: the stream's name in `day_log.streams`, the kind that says what
# implements it, and the one kind word meaning there is no chat evidence at all.
# ⛔ The stream name and the kind's path are separate constants because the rule
# below reads them against each other -- a single spelling serving both would
# make the agreement rule unable to state which half it found wrong.
STREAMS_PATH = "day_log.streams"
CHAT_STREAM = "chat"
CHAT_BLOCK = "day_log.evidence.chat"
CHAT_KIND_PATH = f"{CHAT_BLOCK}.kind"
NO_CHAT = "none"

# A fenced block of the surface, the heading it sits under, and a `key:` line
# inside one. List items are not matched on purpose -- a `- { ... }` line is an
# entry, not a key.
FENCE = re.compile(r"```yaml\n(.*?)```", re.S)
KEY_LINE = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z_][\w-]*):(?P<rest>.*)$")

# An alternation written as a value or as a trailing comment: `a | b | c`. This
# is how the surface states a closed set of values inline.
ALTERNATION = re.compile(r"^[\w-]+(?:\s*\|\s*[\w-]+)+$")


# --- reading the surface ---------------------------------------------------


def _literal(text: str) -> Value:
    """Read a marker's value the way the configuration itself would be read."""
    return _load_yaml(text, os.path.relpath(SURFACE, PLUGIN_ROOT))


def _walk_keys(block: str) -> Iterator[tuple[str, str]]:
    """Yield (dotted path, text after the colon) for each key line in a block.

    Nesting comes from indentation, which is what the surface uses and what a
    reader of the surface sees. A fence that opens at an indent -- several do,
    because they show one facet of a larger key -- still yields the paths it
    states, relative to its own first key.
    """
    stack: list[tuple[int, str]] = []
    for line in block.splitlines():
        match = KEY_LINE.match(line)
        if not match:
            continue
        indent = len(match.group("indent"))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        key_name: str = match.group("key")
        rest: str = match.group("rest")
        stack.append((indent, key_name))
        yield ".".join(key for _, key in stack), rest


_FACTS: dict[str, Facts] = {}


def surface_facts(surface_text: str) -> Facts:
    """Everything this reader needs that the surface already states.

    Returns the marked defaults and every alternation, keyed by the dotted path
    of the line that states it.
    """
    held = _FACTS.get(surface_text)
    if held is None:
        held = _remember(_FACTS, surface_text, _facts_in(surface_text))
    return {
        "defaults": copy.deepcopy(held["defaults"]),
        "enums": {path: list(members) for path, members in held["enums"].items()},
        "lists": {path: list(members) for path, members in held["lists"].items()},
        "required": dict(held["required"]),
        "required_when": dict(held["required_when"]),
        "absent_reason": dict(held["absent_reason"]),
        "private": dict(held["private"]),
        "private_blocks": dict(held["private_blocks"]),
        "unread": dict(held["unread"]),
        "suggested": copy.deepcopy(held["suggested"]),
        "procedure": dict(held["procedure"]),
        "ports": dict(held["ports"]),
        "per_root": list(held["per_root"]),
        "declared": set(held["declared"]),
    }


def _facts_in(surface_text: str) -> Facts:
    defaults: dict[str, Value] = {}
    enums: dict[str, list[str]] = {}
    lists: dict[str, list[str]] = {}
    required: dict[str, str] = {}
    required_when: dict[tuple[str, str, str], str] = {}
    absent_reason: dict[str, str] = {}
    private: dict[str, str] = {}
    private_blocks: dict[str, str] = {}
    unread: dict[str, str] = {}
    suggested: dict[str, Value] = {}
    procedure: dict[str, str] = {}
    ports: dict[str, tuple[str, str]] = {}
    declared: set[str] = set()

    for heading, block in _fences(surface_text):
        # The clause-shaped marker, read before the key walk because it sits on
        # no key line. ⚠️ A surface stating none is not refused below, unlike
        # every marker that hangs on a key: zero is the ordinary state of a
        # surface that has made nothing procedure, and what holds *this* one to
        # the clause it states is the reader's own suite.
        for line in block.splitlines():
            stripped = line.strip()
            found = PROCEDURE_CLAUSE.match(stripped)
            if found:
                procedure.setdefault(found.group("key"), heading)
            elif PROCEDURE_NEAR_MISS.match(stripped):
                raise ConfigError(
                    os.path.relpath(SURFACE, PLUGIN_ROOT),
                    f"carries `{stripped}` under § {heading}, which means to be the "
                    "procedure marker and does not parse as one. The form is "
                    "`# procedure: <key>`, the key bare. Left unparsed, the surface "
                    "reads as refusing a key and this reader refuses nothing.",
                )

        for path, rest in _walk_keys(block):
            declared.add(path)
            value, _, comment = rest.partition("#")
            clauses = [c.strip() for c in comment.split(";")]

            for clause in clauses:
                found = DEFAULT_CLAUSE.match(clause)
                if found:
                    shown = found.group("literal")
                    defaults[path] = _literal(shown if shown else value.strip())
                if REQUIRED_CLAUSE.match(clause):
                    # First statement wins: a key shown in several fences is
                    # marked where it is declared, and a later fence showing one
                    # facet of it must not be able to unmark it.
                    required.setdefault(path, heading)
                found = REQUIRED_WHEN_CLAUSE.match(clause)
                if found:
                    # Keyed by the whole condition, so one key required under two
                    # values of another is two requirements rather than one that
                    # the second statement silently replaces.
                    required_when.setdefault(
                        (path, found.group("on"), found.group("value")), heading
                    )
                elif REQUIRED_WHEN_NEAR_MISS.match(clause):
                    raise ConfigError(
                        path,
                        f"carries `# {clause}`, which means to be the conditional "
                        "marker and does not parse as one. The form is "
                        "`# required_when: <key> = <value>`, the key written "
                        "absolutely and the value bare. Left unparsed this key "
                        "reads as marked and is enforced nowhere.",
                    )
                # ⛔ The procedure marker is a clause of its own and is read
                # nowhere else, so one written here -- hanging off a key line,
                # the way every marker that *does* hang off one is written -- is
                # refused rather than dropped. It is the likeliest place an
                # author habituated to this surface would put it, and the one
                # place the own-line scan above cannot see.
                if PROCEDURE_NEAR_MISS.match(f"# {clause}"):
                    raise ConfigError(
                        path,
                        f"carries `# {clause}` as a clause of this key's comment. The "
                        "procedure marker is a comment line of its own inside a block, "
                        "the key it names never having had a line; read as a clause here "
                        "it states a rule nothing performs.",
                    )
                found = PORT_CLAUSE.match(clause)
                if found:
                    # ⛔ Refused off a `kind` for the reason `# absent_reason` is
                    # refused off a `carrier`: the port is addressed by the kind
                    # a project states, so a marker on any other key declares a
                    # port no configuration can resolve and no contract can find.
                    if path.rpartition(".")[2] != PORT_KEY:
                        raise ConfigError(
                            path,
                            f"carries `# {clause}`, which declares a port and is "
                            f"read only on a `{PORT_KEY}`. A port is addressed by "
                            "the kind a project states, so a marker anywhere else "
                            "names a port nothing resolves. Move it to the block's "
                            f"`{PORT_KEY}` line or delete it.",
                        )
                    # Keyed by the kind's own path, which **is** the port's name.
                    # First statement wins, as every marker above: a key shown in
                    # a second fence showing one facet of the block must not be
                    # able to move the port's section out from under its table.
                    ports.setdefault(path, (heading, found.group("package")))
                elif PORT_NEAR_MISS.match(clause):
                    raise ConfigError(
                        path,
                        f"carries `# {clause}`, which means to be the port marker "
                        "and does not parse as one. The form is "
                        "`# port: <directory>`, the directory bare and lower-case. "
                        "Left unparsed this key declares no port, and a surface "
                        "stating two operation lists has one read for both.",
                    )
                if ABSENT_REASON_CLAUSE.match(clause):
                    # ⛔ Refused rather than ignored where it is not on a
                    # `carrier`: the rule it marks reads `carrier: none`, so a
                    # marker anywhere else states a rule nothing applies -- and
                    # a marker nobody reads is the exact defect this marker
                    # exists to remove, one level up.
                    if not path.endswith(".carrier"):
                        raise ConfigError(
                            path,
                            "carries `# absent_reason`, which marks a facet's "
                            "`carrier` and is read nowhere else. Move it to the "
                            "facet's `carrier` line or delete it.",
                        )
                    absent_reason.setdefault(path[: -len(".carrier")], heading)
                if PRIVATE_CLAUSE.match(clause):
                    # ⛔ Refused rather than ignored where it sits on a rule,
                    # which is the marker's own rule above and § 28's reason.
                    leaf = path.rpartition(".")[2]
                    if leaf in PRIVATE_FORBIDDEN_ON or path.split(".")[0] == PRIVATE_KEY:
                        raise ConfigError(
                            path,
                            "carries `# private`, which marks a value a repository "
                            f"may not hold. A `{'`/`'.join(PRIVATE_FORBIDDEN_ON)}` and "
                            f"`{PRIVATE_KEY}`'s own keys are a project's rules rather "
                            "than its values, and a configuration whose rules could "
                            "move into an untracked file is one nobody reviews (§ 28). "
                            "Move the marker to the key carrying the value, or delete "
                            "it.",
                        )
                    private.setdefault(path, heading)
                if PRIVATE_BLOCK_CLAUSE.match(clause):
                    leaf = path.rpartition(".")[2]
                    if leaf in PRIVATE_FORBIDDEN_ON or path.split(".")[0] == PRIVATE_KEY:
                        raise ConfigError(
                            path,
                            "carries `# private_block`, which marks a block a "
                            "repository may be barred from holding. A "
                            f"`{'`/`'.join(PRIVATE_FORBIDDEN_ON)}` and "
                            f"`{PRIVATE_KEY}`'s own keys are never such a block "
                            "(§ 28). Move the marker to the block's own key, or "
                            "delete it.",
                        )
                    private_blocks.setdefault(path, heading)
                if UNREAD_CLAUSE.match(clause):
                    unread.setdefault(path, heading)
                elif UNREAD_NEAR_MISS.match(clause):
                    raise ConfigError(
                        path,
                        f"carries `# {clause}`, which means to be the unread marker "
                        "and does not parse as one. The form is the bare word "
                        "`unread`. Left unparsed, a stated value would act as though "
                        "some role read it.",
                    )
                found = SUGGESTED_CLAUSE.match(clause)
                if found:
                    shown = found.group("literal")
                    suggested.setdefault(path, _literal(shown if shown else value.strip()))
                elif SUGGESTED_NEAR_MISS.match(clause):
                    raise ConfigError(
                        path,
                        f"carries `# {clause}`, which means to be the suggestion marker "
                        "and does not parse as one. The form is `# suggested`, or "
                        "`# suggested: <value>`. Left unparsed, the key is asked of "
                        "nobody and its absence is told to nobody.",
                    )

            # ⛔ Only on a key with a default: the mark resolves a stated value
            # to the default, and a key the surface gives none leaves nothing to
            # resolve it to. Asked once every clause of the line is read, so the
            # order the clauses are written in decides nothing.
            if path in unread and path not in defaults:
                raise ConfigError(
                    path,
                    "carries `# unread`, which resolves a stated value to the "
                    "key's default, and the key is marked with no default. "
                    "Mark the default on the same line, or delete the mark.",
                )

            # ⛔ Only on a key a project may leave out and the reader fills in for
            # nobody: a default or a requirement already decides the absence the
            # suggestion exists to have decided.
            if path in suggested and (path in defaults or path in required):
                raise ConfigError(
                    path,
                    "carries `# suggested` beside `# default` or `# required`. The "
                    "suggestion marks an optional key whose absence a project decides, "
                    "and either of those decides it already. Delete one of the marks.",
                )

            # A closed set, written either as the value or as a comment beside
            # it -- `key: a | b | c` is the first shape, and a line whose value
            # is one member with `# a | b | c` beside it is the second.
            for candidate in (value.strip(), comment.strip()):
                if ALTERNATION.match(candidate):
                    enums.setdefault(path, [v.strip() for v in candidate.split("|")])
                    break

            # ⛔ The third shape, and it is a *list's* vocabulary rather than a
            # value's: a key whose value is a list shows its members as the list
            # itself. An alternation beside such a key cannot be read by the
            # alternation rule above -- that rule holds the value, and the value
            # here is the whole list -- so the two are separate facts and a
            # reader asking the wrong one of them refuses every configuration
            # stating more than one member.
            #
            # ⚠️ Why that matters beyond tidiness: a reader older than the key
            # resolves the newer surface by § 1, so an alternation it reads with
            # the wrong rule refuses a configuration the branch adding the key
            # legitimately wrote -- measured on this repository, every guard in
            # a work tree going quiet at once. A list's vocabulary written this
            # way is simply unread by an older reader, which is the direction
            # that fails safe.
            listed = _literal(value.strip()) if value.strip().startswith("[") else None
            if isinstance(listed, list) and listed and all(
                isinstance(member, str) for member in listed
            ):
                lists.setdefault(
                    path, [member.strip() for member in listed if isinstance(member, str)]
                )

    # A reader that derives nothing accepts anything, so an unreadable surface
    # is refused here rather than silently waved through. ⛔ `required` is in
    # this list for a sharper reason than the other two: a surface whose
    # requiredness markers were dropped would leave this reader accepting a
    # configuration with no `host.repo` and no `roots.code` at all, and the
    # refusals that are the only evidence the markers were ever read would
    # simply stop happening -- silently, and green.
    missing = [
        name
        for name, found in (
            ("default", defaults),
            ("alternation", enums),
            ("required key", required),
            ("conditionally required key", required_when),
            ("absent-capable facet", absent_reason),
            # ⛔ A surface declaring no port leaves the contract beside this
            # reader with no operation list to find and no section to find one
            # under, so every capability query would refuse. Reported here as a
            # surface that changed shape rather than at the first query, which is
            # where it would otherwise surface -- inside a role, as a traceback.
            ("port", ports),
        )
        if not found
    ]
    if missing:
        raise ConfigError(
            os.path.relpath(SURFACE, PLUGIN_ROOT),
            "states no " + " and no ".join(missing) + " this reader can read. "
            "Either the surface changed shape or its markers were dropped.",
        )

    # Each condition held to the surface that states it, now that every block has
    # been walked. A condition on a key nobody declares, or on a value outside the
    # set that key states, is one no configuration can ever meet -- so the keys it
    # guards would be required nowhere while reading as required here.
    #
    # ⛔ The comparison is **suffix-tolerant in both directions**, and that is not
    # laxity: `_walk_keys` yields a path relative to its own fence's first key, so
    # a key shown in a fence that opens at an indent is declared here under a
    # shorter path than the absolute one § 1 tells a marker to write. Measured: the
    # absolute, surface-mandated spelling of such a key was refused as "declares
    # nowhere" -- a load-time refusal of a legitimate marker, which is the
    # direction this guard must never fail in. What it still catches is a key the
    # surface declares under no path at all, which is the typo it exists for.
    for (path, on, value), heading in sorted(required_when.items()):
        known = any(
            on == shown or on.endswith(f".{shown}") or shown.endswith(f".{on}")
            for shown in declared
        )
        if not known:
            raise ConfigError(
                path,
                f"carries `# required_when: {on} = {value}` under § {heading}, and "
                f"`{on}` is a key the surface declares nowhere. A condition "
                "nothing can meet is a requirement nothing enforces.",
            )
        allowed = enums.get(on)
        if allowed and value not in allowed:
            raise ConfigError(
                path,
                f"carries `# required_when: {on} = {value}` under § {heading}, and "
                f"`{on}` states {' | '.join(allowed)}. A condition outside that "
                "set never fires, so the key would be required nowhere.",
            )

    # § 1's collection: which blocks an entry of `roots.code` carries, read off
    # the entry the surface shows rather than listed here. A block added to that
    # fence is resolved per root without this module changing, which is the
    # division every marker above already has -- and `path` is dropped because it
    # is the entry's own key rather than one of the project's blocks it narrows.
    #
    # ⚠️ Deliberately **not** in the `missing` refusal above, unlike every marker
    # class there. A surface that showed no entry would make this empty, and the
    # failure that follows is closed rather than silent: `_code_roots` refuses an
    # entry carrying a block this set does not name, so a collection is rejected
    # with the key named instead of having its per-root facts quietly ignored. A
    # refusal on the whole surface would instead make a work tree whose branch
    # predates the fence unable to read its own configuration, which is the cost
    # § 1's `surface_for` rule exists to avoid.
    per_root = sorted(
        {
            parts[3]
            for path in declared
            if len(parts := path.split(".")) == 4 and parts[:2] == ["roots", "code"]
        }
        - {"path"}
    )

    return {
        "defaults": defaults,
        "enums": enums,
        # ⚠️ Deliberately **not** in the `missing` refusal above, for the reason
        # `per_root` is not: a surface showing no inline list would empty this,
        # and the failure that follows is closed rather than silent —
        # `vocabulary_list` refuses at the point of use, naming the path.
        "lists": lists,
        "required": required,
        "required_when": required_when,
        "absent_reason": absent_reason,
        # ⚠️ Deliberately **not** in the `missing` refusal above, for the reason
        # `lists` and `per_root` are not: a surface marking nothing empties this,
        # and what follows is closed rather than silent.
        "private": private,
        # ⚠️ Not in the `missing` refusal either, for the reason `private` is not.
        "private_blocks": private_blocks,
        # ⚠️ Nor this: a surface marking no key unread is one whose every value
        # some role reads, which is the state the mark exists to reach.
        "unread": unread,
        # ⚠️ Nor this: a surface suggesting nothing leaves no key undecided.
        "suggested": suggested,
        "procedure": procedure,
        # `the kind's dotted path -> (the section its operation list is under,
        # the directory its implementations live in)`. Read by the contract beside
        # this module, which is the only thing that needs it: a port is a
        # procedure's shape rather than a value a configuration states, so nothing
        # in `validate` below reads this.
        "ports": ports,
        "per_root": per_root,
        # Every path the blocks declare, for the one rule that is about a key's
        # *children* rather than its value: § 6 states which roles commit by
        # showing one entry each, and a reader that listed them would be the
        # second statement every marker above exists to avoid.
        "declared": declared,
    }


def surface_keys(surface_text: str) -> set[str]:
    """Every dotted key path the surface's blocks declare.

    Used by the self-test to hold the retired keys to the surface: a key this
    reader refuses must not be one the surface still tells a project to write.
    """
    return {path for _, block in _fences(surface_text) for path, _ in _walk_keys(block)}


# A retirement has no key line to hang a marker on -- the key being gone from
# the surface's blocks is what retiring it means -- so it is stated as a clause
# of its own, inside the block the key was declared in.
#
# ⛔ A token, and never the English beside it: the prose says why a key is
# retired and this clause is what this reader performs, which is the division
# every other marker on the surface already has. The surface states the rule and
# `docs/configuration-surface/21-the-revision-key-never-moved-and-the.md` carries the
# measurement behind it; neither is
# restated here.
RETIRED_CLAUSE = re.compile(r"^#\s*retired:\s*(?P<key>[A-Za-z0-9_.]+)$")


def retired_keys(surface_text: str) -> set[str]:
    """Every key the surface states is retired.

    The surface states the retirement and this reader performs it, so the two
    are held to each other rather than maintained apart -- which is the arm that
    was missing while `RETIRED` was the only statement of its own contents.

    ⚠️ No arm refuses a surface that states none. Unlike the marker classes
    above, zero retirements is the ordinary state of a surface that has never
    retired anything, so emptiness here is read against `RETIRED` -- which must
    then be empty too -- rather than against the surface being unreadable.
    """
    return {
        found.group("key")
        for _, block in _fences(surface_text)
        for line in block.splitlines()
        if (found := RETIRED_CLAUSE.match(line.strip()))
    }


def vocabulary(facts: Facts, path: str, what: str) -> list[str]:
    """An alternation the reader requires, or a refusal naming what is absent."""
    found = facts["enums"].get(path)
    if not found:
        raise ConfigError(
            os.path.relpath(SURFACE, PLUGIN_ROOT),
            f"states no `{path}` alternation, so {what} would be unchecked.",
        )
    return found


def vocabulary_list(facts: Facts, path: str, what: str) -> list[str]:
    """The members a list key may carry, read off the list the surface shows.

    The counterpart of `vocabulary` for a key whose value is a list: what the
    surface states there is the membership rather than the value, so the two
    facts are read apart and a refusal names which one is missing.
    """
    found = facts["lists"].get(path)
    if not found:
        raise ConfigError(
            os.path.relpath(SURFACE, PLUGIN_ROOT),
            f"shows no `{path}` list, so {what} would be unchecked.",
        )
    return found


# --- reading a project's configuration -------------------------------------


def _has(data: Value, path: str) -> bool:
    node = data
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def _absent_as(value: Value, empty: Value) -> Value:
    """A value a key states, with the key's absence read as `empty`.

    ⛔ **Whether a key is written is the surface's `# required` marker**, answered
    in `validate` before any shape rule runs; what a stated value has to *be* is
    the rule's. A rule refusing absence as well states the marker's fact a second
    time -- and the second statement outlives the first wherever the resolved
    surface stops marking the key, which is a work tree whose branch predates the
    marker (§ 1, `surface_for`). Measured on ten of these rules: each refused a
    configuration the surface it was held to did not require, naming the key, so
    the project could not read its own facts in its own tree.

    ⚠️ It is the shape rule that is relaxed and never the requirement. Against a
    surface that does mark the key, `validate` refuses the absence before this is
    reached, with the same message as before and the key named.
    """
    return empty if value is None else value


def _dump_yaml(value: Value, *, sort_keys: bool = True, allow_unicode: bool = False) -> str:
    """`value` written as YAML, the inverse of `_load_yaml` for the self-test's fixtures."""
    _yaml()
    import yaml  # noqa: PLC0415 -- present, which `_yaml` has just established

    written: str = yaml.safe_dump(value, sort_keys=sort_keys, allow_unicode=allow_unicode)
    return written


def _resolve_unread(data: Block, facts: Facts) -> dict[str, Value]:
    """Each `# unread` key stated as other than its default, set back to it.

    Returns `the path -> the value the configuration stated`, for the report.
    ⛔ Run after validation, so a stated value has already been held to the key's
    alternation: a misspelt value is refused rather than quietly resolved, and
    only a value the surface admits reaches this. § 46 states the rule.
    """
    stated: dict[str, Value] = {}
    for path in sorted(facts.get("unread", {})):
        default = facts["defaults"][path]
        if not _has(data, path) or _get(data, path) == default:
            continue
        value = _get(data, path)
        # A key written blank states nothing, so it takes the default with
        # nothing to report: "stated as None" names no value anybody wrote.
        if value is not None:
            stated[path] = value
        parts = path.split(".")
        node = data
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                break
            # ⛔ Copied before it is written into. A view of one root shares
            # every block with the project's own dict and with each sibling
            # view, so writing in place resolved the key for all of them at
            # the first root, and the others then found nothing to record.
            child = dict(child)
            node[part] = child
            node = child
        else:
            node[parts[-1]] = default
    return stated


def _set_default(data: Block, path: str, value: Value) -> None:
    """Apply one marked default, creating the blocks it needs on the way down.

    A parent that is absent -- or present and empty, which is how YAML reads a
    key with nothing under it -- gets created so the default can land. A parent
    that is present and is some *other* kind of value is refused here: it used
    to be skipped silently on the grounds that validation would catch it, which
    was untrue for every `day_log` key, so a block written as a string dropped
    five defaults and loaded clean.
    """
    parts = path.split(".")
    node = data
    for depth, part in enumerate(parts[:-1]):
        child = node.get(part)
        if child is None:
            child = {}
            node[part] = child
        elif not isinstance(child, dict):
            raise ConfigError(
                ".".join(parts[: depth + 1]),
                f"is {type(child).__name__}, and has to be a block of keys for "
                f"`{path}` to be read.",
            )
        node = child
    node.setdefault(parts[-1], value)


# The key § 1 gives the one root a project writing the single form has, and what
# a report names that root by. ⛔ Taken from the last segment of the key that
# states the path rather than written out again: the surface's prose names it,
# and a second spelling here is a copy of that one free to disagree with it. ⚠️
# Not derived from the repository slug either, which would be the inference § 1
# forbids one step over.
ONE_ROOT = "roots.code".rpartition(".")[2]


def _merged(project: Value, entry: Value) -> Value:
    """One of § 1's blocks for one root: the entry's keys over the project's.

    Key by key and one level deep, which is the grain § 1 states: what an entry
    says is that root's, what it does not say is the project's. ⛔ Not a deep
    merge -- `checks` is a list and a root's check set is disjoint from the
    other's, so merging *into* a list would produce a set neither repository
    runs.

    ⚠️ A block that is **not a mapping** is the degenerate case of the same rule
    and is replaced whole: § 1's `code_root_runs_nothing` is one value with no
    keys to read over, so what an entry states for it *is* that root's answer.
    Written as a merge it raises rather than answering -- `{**True}` is not a
    mapping unpacking -- which would make a project stating that flag on two
    roots unreadable instead of refusing one key.
    """
    if entry is None:
        return project
    if project is None:
        return entry
    if not isinstance(project, dict) or not isinstance(entry, dict):
        return entry
    return {**project, **entry}


def _code_roots(data: Block, facts: Facts) -> tuple[dict[str, Block], bool]:
    """§ 1's roots: (key -> {path, <block>...} resolved, whether it is the collection).

    The single form resolves to one entry under `ONE_ROOT`, carrying the
    project's own blocks, so everything downstream reads one shape and the two
    forms differ in this function alone.
    """
    blocks = tuple(facts.get("per_root") or ())
    stated = _get(data, "roots.code")
    if not isinstance(stated, dict):
        # The single form, the absent key included: whether `roots.code` is
        # written at all is the surface's `# required` marker, answered in
        # `validate` against this view rather than second-guessed here.
        return {ONE_ROOT: {"path": stated, **{b: _get(data, b) for b in blocks}}}, False

    if not stated:
        raise ConfigError(
            "roots.code",
            "is an empty block of named roots. A project states the path, or one "
            "entry per repository; a block with nothing in it states neither, and "
            "every root a role would address is missing (§ 1).",
        )

    roots: dict[str, Block] = {}
    for key, entry in stated.items():
        at = f"roots.code.{key}"
        if not isinstance(entry, dict):
            raise ConfigError(
                at,
                f"is {type(entry).__name__}, and a named root is a block carrying "
                "`path` and the blocks that root narrows (§ 1).",
            )
        unknown = sorted(set(entry) - {"path", *blocks})
        if unknown:
            raise ConfigError(
                f"{at}.{unknown[0]}",
                "is not a key a named root carries. The surface shows an entry "
                f"with `path` and {' and '.join(f'`{b}`' for b in blocks) or 'nothing else'}"
                ", and a key beside those would be a per-root fact nothing reads (§ 1).",
            )
        if not entry.get("path"):
            raise ConfigError(
                f"{at}.path",
                "required: a named root states the path every git and gh call "
                "addresses for it, read relative to the skills root like the "
                "single form's own value (§ 1).",
            )
        roots[key] = {
            "path": entry["path"],
            **{b: _merged(_get(data, b), entry.get(b)) for b in blocks},
        }

    # ⛔ The two keys no two roots may share, refused here rather than left to
    # produce a plausible answer later. The slug is the sharper of the two: it is
    # reached either by writing one twice or by leaving it off an entry, so that
    # the project's own block answers for both roots -- which is a second root
    # addressed as the first, silently, by every call that follows.
    for field, where in (("path", "path"), ("repo", "host.repo")):
        seen: dict[object, str] = {}
        for key, root in roots.items():
            block = root if field == "path" else (root.get("host") or {})
            value = block.get(field) if isinstance(block, dict) else None
            if value is None:
                continue
            first = seen.setdefault(value, key)
            if first != key:
                raise ConfigError(
                    f"roots.code.{key}.{where}",
                    f"resolves to {value!r}, which `roots.code.{first}` resolves "
                    "to as well. Two names for one repository is what this facet "
                    "exists against: state it per root, or write one root (§ 1).",
                )
    return roots, True


# § 4.7's carriers that an item holds exactly one of: the named field's value, and
# the title. `label` is the other kind -- an item carries every label it has, and
# the axis's prefix is what picks this one out of them.
ONE_VALUE_CARRIERS = ("field", "title_prefix")

# A character that continues a word, for § 4.7's title carrier. ⛔ The match is
# anchored on a boundary rather than on `startswith` alone, and the finding that
# forced it is in the suite: with a bare `startswith`, a root mapped to `app` took
# every item whose title opened *appendix*, which is the silent wrong root this
# facet exists against. ⚠️ `-` and `_` continue a word here, so `app` and
# `app-site` are distinguishable values rather than one stranding the other.
WORD_CHARACTER = re.compile(r"[A-Za-z0-9_-]")


def _opens_with(text: str, value: str) -> bool:
    """Whether `text` opens with `value` as a whole word (§ 4.7, title carrier)."""
    if text == value:
        return True
    return text.startswith(value) and not WORD_CHARACTER.match(text[len(value):])


def _changed_paths(paths: Sequence[object], key: str) -> list[str]:
    """The changed paths a class is asked about, refused where one is not a path.

    ⛔ **One statement for both facets that match a change against § 30's globs**
    -- the exemption, and § 4.2's classed writers -- because the permissive
    direction is the same in both: a path dropped or misread answers about a
    different change than the one the caller described.

    ⛔ **Refused rather than filtered**, and that is a reproduction rather than a
    preference: `['docs/a.md', 123, None, {'app/main.py': 1}]` answered exempt
    with the dict dropped.

    ⛔ **And repository-relative**, which the glob rule states and this performs:
    under a `*.md` glob an absolute path outside the repository and
    `../outside/thing.md` each matched.

    Deduplicated, because *wholly inside* compares what a class covers against
    what the change touches, and a path named twice is one file.
    """
    checked: list[str] = []
    for position, path in enumerate(paths):
        if not isinstance(path, str) or not path.strip():
            raise ConfigError(
                key,
                f"was handed {path!r} as changed path {position}, which is not a "
                "path. ⛔ Not dropped from the list: a change described wrongly "
                "in part would be answered about in part (§ 30, § 11).",
            )
        # ⚠️ The third arm is a path the repository does not hold under that
        # spelling: `ci/../app/a` matched a `ci/*` glob, and `./ci/a` matched none.
        if (
            os.path.isabs(path)
            or path.split("/")[0] == os.pardir
            or os.path.normpath(path) != path
        ):
            raise ConfigError(
                key,
                f"was handed {path!r}, which is not repository-relative. § 30 "
                "matches a class's globs against the path as the repository "
                "holds it, so an absolute path, one climbing out of the tree or "
                "one carrying a step the repository does not is a path no class "
                "can be asked about.",
            )
        checked.append(path)
    return list({path: None for path in checked})


def classed_writers(status: Block, paths: list[str], empty: bool = False) -> list[Value]:
    """The writers whose class covers one change whole (§ 4.2).

    One member is the writer this item's move belongs to; none and several are
    each a refusal the port words. ⛔ `every` changed path and never `any`, which
    is § 30's rule and is why `rest` exists: a change split between two classes
    is inside neither. ⛔ And `rest` answers only where a path was handed over --
    an empty path list is inside no class, the remainder included, since the
    remainder would otherwise claim every item nobody described.

    ⛔ `empty` is the ask *stating* that the item's change is empty, which an
    empty path list never does: only the entry stating `empty: true` answers it,
    and `rest` never does (§ 4 → An item answered with no change).
    """
    entries = [as_block(entry) for entry in as_list(status[STATUS_WRITERS])]
    if empty:
        return [entry["writer"] for entry in entries if entry.get(CLASS_EMPTY)]
    held = _changed_paths(paths, f"statuses.{STATUS_WRITERS}")
    if not held:
        return []
    covering = [
        entry["writer"]
        for entry in entries
        if "paths" in entry
        and all(any(_matches(p, g) for g in as_texts(entry["paths"])) for p in held)
    ]
    if covering:
        return covering
    return [entry["writer"] for entry in entries if entry.get(CLASS_REST)]


def writers_of(status: Block) -> list[Value]:
    """Every writer one status states, whichever of § 4.2's two forms it uses."""
    if STATUS_WRITERS in status:
        return [as_block(entry)["writer"] for entry in as_list(status[STATUS_WRITERS])]
    return [status.get("writer")]


def _matches(path: str, glob: str) -> bool:
    """Whether one changed path is inside one of § 30's globs.

    ⛔ `fnmatch` and not a path match, because § 30 states that `*` crosses a
    directory separator here: `docs/*` covers that subtree whole, which is the
    one rule a project writing a class has to know. The form that would mean
    otherwise is refused where the configuration is read rather than reinterpreted
    here, so this function has one rule and no exceptions to it.
    """
    return fnmatch.fnmatchcase(path, glob)


def _gates_on_code_root(data: Block) -> bool:
    """Whether `readiness` configures § 5's `code_root_stated`."""
    gate = _get(data, "readiness")
    return isinstance(gate, list) and any(
        isinstance(entry, dict) and entry.get("check") == "code_root_stated"
        for entry in gate
    )


def _code_root_facet(data: Block, roots: dict[str, Block]) -> None:
    """§ 4.7: which of § 1's roots a work item belongs to.

    ⛔ Project-level rather than one of `validate`'s, and that is not a placement
    preference: a view carries one root's path at `roots.code`, so every rule in
    `validate` is blind to how many roots there are -- which is the whole
    condition this facet turns on. ⚠️ It runs *after* those rules, so a facet
    that is both misplaced and missing its reason is refused on the reason
    first; the two refusals name different keys and neither hides the other.
    """
    named = ", ".join(repr(key) for key in roots)
    facet = _get(data, "work_item.code_root")

    # ⛔ The single form, refused with the facet stated. § 4.7's reason is § 1's
    # retirement argument taken before the key exists: with one repository there
    # is one answer, so the value is read by nothing and a project that wrote it
    # would be ignored in silence.
    if len(roots) < 2:
        if facet is not None:
            raise ConfigError(
                "work_item.code_root",
                f"is stated while `roots.code` carries one root ({named}). § 4.7 "
                "makes this facet the answer to which of several repositories an "
                "item belongs to, and a project with one is never asked for it -- "
                "so the value would be read by nothing. Delete the facet, or state "
                "the roots it is choosing between (§ 1).",
            )
        if _gates_on_code_root(data):
            raise ConfigError(
                "readiness",
                f"configures `code_root_stated` while `roots.code` carries one root "
                f"({named}). The check reads § 4.7 and there is one answer, so it "
                "would pass every item and read as coverage (§ 5).",
            )
        return

    carrier = _get(data, "work_item.code_root.carrier")
    if carrier is None:
        raise ConfigError(
            "work_item.code_root.carrier",
            f"required where `roots.code` carries several roots ({named}): every "
            "role past the gate resolves the repository from the item, and § 4.7 "
            "is where a project states what carries that fact. ⛔ A role with "
            "nothing to read stops rather than taking the first root, so the gap "
            "is a loop that cannot run on all but one of these repositories. "
            "State the carrier, or `none` with the reason the tracker cannot hold "
            "it.",
        )

    # ⛔ The stated absence, and the check that reads the facet refused with it --
    # § 4.6's shape for `queue_position`, with the project's own reason quoted
    # rather than a sentence of this reader's.
    if carrier == "none":
        if _gates_on_code_root(data):
            stated = " ".join(
                str(_get(data, "work_item.code_root.absent_reason")).split()
            )
            raise ConfigError(
                "work_item.code_root.carrier",
                "is `none` while `readiness` configures `code_root_stated`, which "
                "reads this facet and nothing else (§ 5). The check would be "
                "refusing every item for a fact the tracker cannot hold, and the "
                f"facet's own stated reason is: {stated!r}. Carry the facet, or "
                "drop the check -- the root then arrives on each role's invocation "
                "(§ 4.7).",
            )
        return

    if carrier == "label" and not _get(data, "work_item.code_root.label_prefix"):
        raise ConfigError(
            "work_item.code_root.label_prefix",
            "required when the carrier is `label`: the prefix is what keeps this "
            "axis apart from every other label on an item (§ 4.7), which is "
            "§ 4.6's rule for the same carrier one facet over.",
        )
    if carrier == "field" and not _get(data, "work_item.code_root.field"):
        raise ConfigError(
            "work_item.code_root.field",
            "required when the carrier is `field`: there is nowhere to read the "
            "root from (§ 4.7).",
        )

    mapping = _get(data, "work_item.code_root.roots")
    if not isinstance(mapping, dict) or not mapping:
        raise ConfigError(
            "work_item.code_root.roots",
            f"is {mapping!r}; § 4.7 states it as every named root of § 1 mapped to "
            "what the carrier holds for it. A carrier with no mapping is a value on "
            f"an item that names no repository, with {named} to choose between.",
        )
    # ⛔ Total over the collection, which is § 4.1's rule for the branch prefix and
    # fails in the same expensive place: the gap surfaces at a role that has
    # already admitted the item.
    for key in roots:
        if key not in mapping:
            raise ConfigError(
                f"work_item.code_root.roots.{key}",
                "is missing, and § 4.7's mapping is total over § 1's roots. A root "
                "with no value is a repository no item can name, and nothing refuses "
                "the item until a role needs the answer.",
            )
    seen: dict[str, str] = {}
    for key, value in mapping.items():
        at = f"work_item.code_root.roots.{key}"
        if key not in roots:
            raise ConfigError(
                at,
                f"names a root `roots.code` does not carry. It carries {named} "
                "(§ 4.7). A value mapped to nothing is an item resolving to a "
                "repository the project cannot address.",
            )
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                at,
                f"is {value!r}; § 4.7 states what the carrier holds for this root, "
                "and an entry naming nothing matches no item while reading as a "
                "root that is carried.",
            )
        first = seen.setdefault(value, key)
        if first != key:
            raise ConfigError(
                at,
                f"is {value!r}, which `work_item.code_root.roots.{first}` holds as "
                "well. One value answering for two roots is an item that resolves "
                "to both, and choosing either would be this reader deciding what "
                "the configuration did not (§ 4.7).",
            )

    # ⛔ Under the title carrier, distinctness is not equality. A value that opens
    # another value as a whole word answers for both roots on every item of the
    # longer one, so the longer root is a repository no item can reach -- the
    # failure the totality rule above exists against, arrived at from the other
    # side. ⚠️ Refused here rather than at the match, because a project that
    # loaded and then stopped every item is the gap this surface settles where the
    # configuration is read.
    if carrier == "title_prefix":
        for key, value in mapping.items():
            for other, shorter in mapping.items():
                if (
                    other != key
                    and isinstance(value, str)
                    and isinstance(shorter, str)
                    and _opens_with(value, shorter)
                ):
                    raise ConfigError(
                        f"work_item.code_root.roots.{key}",
                        f"is {value!r}, which opens with "
                        f"{shorter!r} — `work_item.code_root.roots.{other}`'s value — "
                        "as a whole word. Under the title carrier that makes every "
                        f"title of `{key}` answer for `{other}` as well, so one of the "
                        "two roots is a repository no item can reach (§ 4.7).",
                    )

    # ⛔ And the check, required rather than refused -- the inverse direction from
    # § 4.6's, for the reason § 5 states: this is the last point before a claim is
    # taken, and a role that stops instead has already read the item and reported
    # a gap the gate exists to catch.
    if not _gates_on_code_root(data):
        raise ConfigError(
            "readiness",
            "configures no `code_root_stated` while `work_item.code_root` carries "
            f"the roots {named} (§ 5). An item naming no repository would then be "
            "admitted by the gate and stop a role downstream, which is the one "
            "place § 4.7's answer is expensive to be missing.",
        )


def _command_root_facet(data: Block, roots: dict[str, Block]) -> None:
    """§ 1's command roots across every code root, and the references into them.

    ⛔ Project-level rather than one of `validate`'s, and for `_code_root_facet`'s
    reason one facet over: a view carries one code root's block, and both rules
    here are about **all** of them at once. The name rule compares the roots two
    code repositories declare, which no view can see; and § 17's list is the
    project's rather than a root's, so a local check legitimately names a root
    the view being validated does not carry -- refused there, it would refuse a
    correct configuration once per sibling root.

    ⚠️ It runs after every view, so a block that is itself unreadable has already
    been refused at its own key: this one only ever sees roots that walked.
    """
    # ⛔ The block is one code root's and is refused above several, which is the
    # inverse of § 1's project-level-read rule and has the same cause: a command
    # root's `path` is relative to *a* code root, so one block above two answers
    # for neither. ⚠️ Refused rather than inherited, because inheriting it makes
    # both roots declare every name and the uniqueness rule below then fires on
    # a key neither entry carries -- a refusal naming a path the file does not
    # contain, which is the one output this module may not produce.
    if len(roots) > 1 and _get(data, COMMAND_ROOTS) is not None:
        raise ConfigError(
            COMMAND_ROOTS,
            "is stated above the whole project while `roots.code` carries "
            f"{', '.join(repr(k) for k in roots)}. § 1 states a command root "
            "relative to one code root, so a block here answers for none of "
            "them: state it inside the entry whose repository the roots are in.",
        )

    declared: dict[str, str] = {}
    for key, root in roots.items():
        for name in command_roots(root):
            first = declared.setdefault(name, key)
            if first != key:
                raise ConfigError(
                    f"roots.code.{key}.{COMMAND_ROOTS}.{name}",
                    f"declares the command root {name!r}, which "
                    f"`roots.code.{first}` declares as well. § 1 makes the name "
                    "unique across the project because a reference is written "
                    "beside a command and § 17's list is the project's: one name "
                    "answering in two places resolves a project-level verdict "
                    "into whichever repository was read first.",
                )

    union = {
        name: root
        for code_root in roots.values()
        for name, root in command_roots(code_root).items()
    }
    local_checks = _absent_as(_get(data, "checks_local"), [])
    if not isinstance(local_checks, list):
        # Already refused by `validate`, which every view goes through before
        # this runs. Returning rather than restating it keeps one refusal for
        # one defect.
        return
    for index, entry in enumerate(local_checks):
        if not isinstance(entry, dict):
            continue
        stated = entry.get(COMMAND_ROOT_REF)
        if not isinstance(stated, str) or stated in union:
            # The flag's own refusal and the shape rules are `validate`'s, read
            # against the root whose code it is. What is left here is the one
            # arm no view can answer: a name no code root declares.
            continue
        raise ConfigError(
            f"checks_local[{index}].{COMMAND_ROOT_REF}",
            f"names the command root {stated!r}, which no code root declares. "
            f"The project declares {', '.join(repr(k) for k in union) or 'none'} "
            "(§ 1). A local verdict whose root nothing carries is reported "
            "rather than run at the code root, where § 1 states the command may "
            "not work at all.",
        )

    # ⚠️ **§ 33's reference into a command root is not read here**, and that is
    # the one thing this facet deliberately does not answer: a deploy target
    # names the repository its act is in, so the question is whether **that
    # root** declares the name rather than whether any root does. It is
    # `_deploy_root_facet` below, beside the rest of § 33's references into a
    # repository, and the union above would be the second and weaker statement
    # of it.


def _deploy_root_facet(data: Block, roots: dict[str, Block]) -> None:
    """§ 33's `code_root`, and every reference an entry makes into a repository.

    ⛔ Project-level rather than one of `validate`'s, for the reason the two
    facets above it are: the requiredness turns on how many roots there are,
    which no view can see, and `deploy` is a project-level key, so a target
    naming the root a given view is **not** would be refused once per sibling
    root -- a correct configuration refused for being read from the other side.

    ⛔ **And every reference resolved here is resolved against the one root the
    entry names**, never against a union over the project's repositories. A
    union is the only other answer available and it is wrong in the direction
    that loads: a target naming a workflow in one repository and a command root
    in the other passes it, and nothing tells that target apart from one whose
    references are all its own.
    """
    targets = _absent_as(_get(data, "deploy"), [])
    if not isinstance(targets, list):
        # Already refused by `validate`, which every view goes through before
        # this runs -- `_command_root_facet`'s own rule for the same shape.
        return
    named = ", ".join(repr(key) for key in roots)
    for index, entry in enumerate(targets):
        # ⛔ A target nothing reaches has no act to be in a repository, and its
        # entry may carry no `code_root` (§ 33) -- so the several-roots arm
        # below would refuse it for a key it is refused for stating.
        if not isinstance(entry, dict) or entry.get("invoke") == NOT_IMPLEMENTED:
            continue
        where = f"deploy[{index}]"
        stated = entry.get(DEPLOY_CODE_ROOT)
        # ⛔ The two directions § 4.7 takes for a work item, taken here for a
        # target: `len(roots) < 2` rather than the collection flag, so a
        # collection carrying one entry reads exactly as the single form does.
        if len(roots) < 2:
            if stated is not None:
                raise ConfigError(
                    f"{where}.{DEPLOY_CODE_ROOT}",
                    f"is stated while `roots.code` carries one root ({named}). "
                    "§ 33 makes the key the repository a target's act is in, and "
                    "a project with one repository has one answer: every "
                    "reference this entry makes resolves there whether the key "
                    "is written or not.",
                )
            key = next(iter(roots))
        elif stated is None:
            raise ConfigError(
                f"{where}.{DEPLOY_CODE_ROOT}",
                f"required where `roots.code` carries several roots ({named}): "
                "the workflow, the command root and the ref this entry states "
                "are each read in one repository, and the first root is the "
                "plausible answer § 33 refuses rather than the one to give.",
            )
        elif not isinstance(stated, str) or stated not in roots:
            raise ConfigError(
                f"{where}.{DEPLOY_CODE_ROOT}",
                f"is {stated!r}, which `roots.code` does not carry. It carries "
                f"{named} (§ 1). A target whose repository nothing names is a "
                "stop naming the roots, never a deploy made against the first "
                "of them.",
            )
        else:
            key = stated
        root = roots[key]
        at = "roots.code" if len(roots) < 2 else f"roots.code.{key}"

        # § 2's list, read off **this** root's own block. ⚠️ A root that states
        # no `host` of its own carries the project's, `_code_roots` having
        # merged the two already -- so a project whose checks are one answer for
        # both repositories is held to that answer rather than to nothing.
        block = root.get("host")
        workflow = entry.get("workflow")
        if isinstance(workflow, str):
            own = {
                check.get("workflow")
                for check in as_list(
                    block.get("checks") if isinstance(block, dict) else None
                )
                if isinstance(check, dict)
            }
            if workflow not in own:
                stated_runs = sorted(run for run in own if isinstance(run, str) and run)
                raise ConfigError(
                    f"{where}.workflow",
                    f"is {workflow!r}, which no `host.checks` entry of {at} names "
                    f"(§ 2). That root states "
                    f"{', '.join(repr(run) for run in stated_runs) or 'none'}"
                    "; a target naming a run from another repository is a dispatch "
                    "at a workflow its own act never reaches.",
                )

        # § 1's command roots, read off this root rather than off the project.
        declares = command_roots(root)
        reference = entry.get(COMMAND_ROOT_REF)
        if isinstance(reference, str) and reference not in declares:
            raise ConfigError(
                f"{where}.{COMMAND_ROOT_REF}",
                f"names the command root {reference!r}, which {at} does not "
                f"declare. It declares "
                f"{', '.join(repr(n) for n in sorted(declares)) or 'none'} "
                "(§ 1). A deploy whose root that repository does not carry is a "
                "stop naming the root, never a command retried at the code root.",
            )
        # ⛔ And § 1's flag reaches a target at last, which is the arm nothing
        # could answer before: a command naming no root under a repository that
        # runs none is refused here rather than run where § 1 states no command
        # is valid at all.
        if (
            entry.get("invoke") == "command"
            and COMMAND_ROOT_REF not in entry
            and root.get(CODE_ROOT_RUNS_NOTHING) is True
        ):
            raise ConfigError(
                f"{where}.{COMMAND_ROOT_REF}",
                f"required: this target's command runs in {at}, which states "
                "`code_root_runs_nothing: true` (§ 1). A command with no root "
                "named there has nowhere to run, and the deploy would be "
                "attempted at a directory the project says is not one.",
            )


def _gate_entries(data: Block, *checks: str) -> list[tuple[int, Block]]:
    """Every `readiness` entry configuring one of `checks`, with its position."""
    gate = _get(data, "readiness")
    if not isinstance(gate, list):
        return []
    return [
        (index, entry)
        for index, entry in enumerate(gate)
        if isinstance(entry, dict) and entry.get("check") in checks
    ]


def _yields(entry: Block) -> bool:
    """Whether a `readiness` entry is a label that yields once its grouping is exhausted (§ 5)."""
    return entry.get(YIELDS_KEY, YIELDS_NEVER) != YIELDS_NEVER


def _marks(data: Block) -> list[tuple[int, Block]]:
    """The `label_absent` entries that can be § 5's mark: every one that never yields."""
    return [(index, entry) for index, entry in _gate_entries(data, MARK_CHECK)
            if not _yields(entry)]


def _mappable_facets(facts: Facts) -> list[str]:
    """§ 4's facets a grouping default may be mapped from: those listing `values`.

    Read off the surface's fences rather than listed here, so a facet that gains
    a value list there becomes a source with no edit in this module.
    """
    return sorted(
        parts[1]
        for path in facts.get("declared") or ()
        if len(parts := path.split(".")) == 3
        and parts[0] == "work_item"
        and parts[2] == "values"
        and f"work_item.{parts[1]}" != GROUPING_KEY
    )


def _grouping_default(data: Block, facts: Facts, entry: Block, at: str) -> None:
    """§ 4.8's stated default: `default_from` and `default_map`, held together."""
    source, mapping = entry.get(DEFAULT_FROM_KEY), entry.get(DEFAULT_MAP_KEY)
    by = entry.get(DEFAULT_BY_KEY)
    if by is not None and by not in DEFAULTS_BY:
        raise ConfigError(
            f"{at}.{DEFAULT_BY_KEY}",
            f"is {by!r}; it says what each `{DEFAULT_MAP_KEY}` value names, which "
            f"is {' | '.join(DEFAULTS_BY)} (§ 4.8).",
        )
    if by is not None and mapping is None:
        raise ConfigError(
            f"{at}.{DEFAULT_BY_KEY}",
            f"is stated with no `{DEFAULT_MAP_KEY}`: it says what that map's values "
            "name, so with no map it describes nothing (§ 4.8).",
        )
    if source is None and mapping is None:
        return
    if source is None or mapping is None:
        missing = DEFAULT_FROM_KEY if source is None else DEFAULT_MAP_KEY
        raise ConfigError(
            f"{at}.{missing}",
            f"required with `{DEFAULT_MAP_KEY if source is None else DEFAULT_FROM_KEY}`: "
            "a stated default names the facet it is read from and the map from "
            "that facet's values, and one without the other decides nothing "
            "(§ 4.8).",
        )
    if entry.get("current") != "stated":
        raise ConfigError(
            f"{at}.{DEFAULT_FROM_KEY}",
            f"is stated while `current` is {entry.get('current')!r}. A default is "
            "only for a grouping that arrives on the invocation (`stated`); a "
            "`discoverable` one is named by the tracker, and a map beside it "
            "would be a second answer free to disagree with it (§ 4.8).",
        )
    sources = _mappable_facets(facts)
    if source not in sources:
        raise ConfigError(
            f"{at}.{DEFAULT_FROM_KEY}",
            f"is {source!r}; a default is mapped from a § 4 facet that lists its "
            f"values, which the surface makes {' | '.join(sources)} (§ 4.8).",
        )
    facet = _get(data, f"work_item.{source}") or {}
    if not isinstance(facet, dict) or facet.get("carrier") in (None, "none"):
        raise ConfigError(
            f"{at}.{DEFAULT_FROM_KEY}",
            f"names `work_item.{source}`, which this project does not carry. A "
            "facet with no carrier has no value on an item to map from (§ 4.8).",
        )
    if not isinstance(mapping, dict) or not mapping:
        raise ConfigError(
            f"{at}.{DEFAULT_MAP_KEY}",
            f"is {mapping!r}; it is a map from each `{source}` value to this "
            "grouping's value, with at least one entry (§ 4.8).",
        )
    values = facet.get("values")
    for key, value in mapping.items():
        if isinstance(values, list) and values and key not in values:
            raise ConfigError(
                f"{at}.{DEFAULT_MAP_KEY}",
                f"carries the key {key!r}, which is not one of `work_item.{source}."
                f"values` ({', '.join(map(str, values))}). No item can carry it, "
                "so the entry would never be reached (§ 4.8).",
            )
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{at}.{DEFAULT_MAP_KEY}",
                f"maps {key!r} to {value!r}; each entry names the grouping an item "
                "with that value goes into, as a non-empty string (§ 4.8).",
            )
        if by == BY_POSITION and value not in (*POSITIONS, LAST_POSITION):
            raise ConfigError(
                f"{at}.{DEFAULT_MAP_KEY}",
                f"maps {key!r} to {value!r} under `{DEFAULT_BY_KEY}: {BY_POSITION}`, "
                "where each entry is a position among the open groupings: "
                f"{', '.join(POSITIONS)} or {LAST_POSITION} (§ 4.8).",
            )


def _grouping_facet(data: Block, facts: Facts) -> dict[str, Block]:
    """§ 4.8: what a set of items is planned into, and the gate that reads it.

    ⛔ Project-level rather than one of `validate`'s, for `_code_root_facet`'s
    reason with the condition changed: every rule in `validate` is keyed on an
    absolute path, and under the collection form the keys this facet turns on sit
    one level deeper than any of those paths reach. ⚠️ It runs *after* those
    rules, so a facet that is both `none` and reasonless is refused on the reason
    first; the two refusals name different keys and neither hides the other.
    """
    groupings, collection = _groupings(data, facts)

    # ⛔ The facet is stated, and the refusal names both forms: an unset carrier
    # and a project that plans in no grouping read identically otherwise, which
    # is § 4.3's rule about a deliberate absence applied to the one facet whose
    # absent case is also its commonest.
    if not groupings:
        raise ConfigError(
            f"{GROUPING_KEY}.carrier",
            "required: § 4.8 states what a set of items is planned into, and a "
            "project that plans in no grouping writes `none` with a reason. A "
            "project carrying several writes a block of named groupings instead, "
            "each with its own `carrier`. An unset facet and a stated absence "
            "read identically, which is what this refusal is for.",
        )

    writers = vocabulary(facts, "writer", "the writer who closes a grouping")
    kinds = vocabulary(facts, f"{GROUPING_KEY}.kind", "what a grouping is")
    currents = vocabulary(
        facts, f"{GROUPING_KEY}.current", "how the current grouping is identified"
    )
    carriers = vocabulary(facts, f"{GROUPING_KEY}.carrier", "where a grouping is held")

    carried: dict[str, Block] = {}
    for name, entry in groupings.items():
        at = f"{GROUPING_KEY}.{name}" if collection else GROUPING_KEY
        carrier = entry.get("carrier")
        if carrier is None:
            raise ConfigError(
                f"{at}.carrier",
                "required on a named grouping: § 4.8 states where each grouping "
                f"is held, out of {' | '.join(carriers)}. A grouping with no "
                "carrier is one no role can read off an item.",
            )
        if carrier not in carriers:
            raise ConfigError(
                f"{at}.carrier",
                f"is {carrier!r}; the surface allows {' | '.join(carriers)}.",
            )
        if carrier == "none":
            # ⛔ The absent case states its own reason here, and `validate`'s
            # `# absent_reason` rule does **not** reach it: that rule compares
            # the one absolute path `work_item.grouping.carrier`, which the
            # collection form does not have. ⚠️ Measured accepting a reasonless
            # `none` on a named grouping while the single form refused it — so
            # an unset carrier and a stated absence read identically in exactly
            # the form § 4.8 wrote the absent case down to tell apart.
            if not str(entry.get("absent_reason") or "").strip():
                raise ConfigError(
                    f"{at}.absent_reason",
                    "required when the carrier is `none`. A deliberately absent "
                    "grouping states its reason; an unset one is a "
                    "misconfiguration, and the two read identically without it.",
                )
            # ⛔ No key beside it is required or refused: the facet is not read at
            # all under this carrier, and refusing a leftover key would be this
            # reader editing a configuration rather than reading one.
            continue
        carried[name] = entry

        for key, allowed, what in (
            ("kind", kinds, "what the grouping is"),
            ("current", currents, "how the one in flight is identified"),
        ):
            value = entry.get(key)
            if value is None:
                raise ConfigError(
                    f"{at}.{key}",
                    f"required where a grouping is carried: § 4.8 states {what}, "
                    f"out of {' | '.join(allowed)}.",
                )
            if value not in allowed:
                raise ConfigError(
                    f"{at}.{key}",
                    f"is {value!r}; the surface allows {' | '.join(allowed)}.",
                )
        if carrier == "label" and not entry.get("label_prefix"):
            raise ConfigError(
                f"{at}.label_prefix",
                "required when the carrier is `label`: the prefix is what keeps "
                "this axis apart from every other label on an item (§ 4.8, "
                "§ 4.6), and without it a reader matching a bare value picks up "
                "whatever else the project happens to label with that word.",
            )
        if carrier == "field" and not entry.get(FIELD_ENTRY_KEY):
            raise ConfigError(
                f"{at}.{FIELD_ENTRY_KEY}",
                "required when the carrier is `field`: there is nowhere to read "
                "the grouping from, which is § 4.6's rule for the same carrier "
                "on the tier.",
            )
        # ⛔ The two flags, held to being flags for `context.artifacts.committed`'s
        # reason: each decides which arm a role takes, so a value that merely
        # reads as truthy would resolve to one of them without the configuration
        # having chosen it.
        for key, what in (
            ("has_own_acceptance", "whether a criterion hangs on the grouping"),
            ("closes_items", "whether closing it closes what is still open in it"),
        ):
            value = entry.get(key)
            if not isinstance(value, bool):
                raise ConfigError(
                    f"{at}.{key}",
                    f"is {value!r}; it takes true or false (§ 4.8), stating {what}. "
                    "It decides which arm a role takes, so a value that merely "
                    "reads as truthy would resolve to one the project never chose.",
                )
        closed_by = entry.get("closed_by")
        if closed_by is None:
            raise ConfigError(
                f"{at}.closed_by",
                "required where a grouping is carried: § 4.8 states who closes it "
                f"out of § 4.2's vocabulary ({' | '.join(writers)}). A grouping "
                "with no stated writer reads as one the procedure may close, "
                "which is the substitution the writer argument exists against.",
            )
        if closed_by not in writers:
            raise ConfigError(
                f"{at}.closed_by",
                f"is {closed_by!r}; § 4.8 takes § 4.2's writers "
                f"({' | '.join(writers)}).",
            )
        # ⛔ § 4.2's writer argument, held across the two levels it now spans: a
        # close that also closes the items is writing the terminal status, and
        # the surface carries one writer for that status. ⚠️ Only where a
        # terminal role is mapped at all -- a project mapping a subset is § 4.2's
        # legitimate case, and there is then no status for the close to write.
        if entry["closes_items"]:
            terminal = next(
                (
                    status
                    for status in as_list(_get(data, "statuses"))
                    if isinstance(status, dict) and status.get("role") == "terminal"
                ),
                None,
            )
            if terminal is not None and writers_of(terminal) != [closed_by]:
                raise ConfigError(
                    f"{at}.closes_items",
                    f"is true while `closed_by` is {closed_by!r} and the status "
                    f"holding § 4.2's terminal role is written by "
                    f"{' and '.join(repr(w) for w in writers_of(terminal))}. "
                    "Closing the grouping writes that status for every item still "
                    "open in it, whatever its class, so its writer has to be the "
                    "status's only one (§ 4.8, § 4.2).",
                )
        _grouping_default(data, facts, entry, at)
        # ⛔ § 4.8's `ref_absent`: what a value whose composed branch the remote does
        # not hold is cut from. It means something only beside a prefix, so it is
        # refused alone rather than read as a statement about no ref at all.
        if REF_ABSENT_KEY in entry:
            absent = entry[REF_ABSENT_KEY]
            if absent not in REF_ABSENT_VALUES:
                raise ConfigError(
                    f"{at}.{REF_ABSENT_KEY}",
                    f"is {absent!r}; the surface allows {' | '.join(REF_ABSENT_VALUES)} "
                    "(§ 4.8).",
                )
            if not entry.get("ref_prefix"):
                raise ConfigError(
                    f"{at}.{REF_ABSENT_KEY}",
                    "states what a value whose composed branch is absent is cut from, "
                    "while this grouping states no `ref_prefix`, so no branch is ever "
                    "composed for it to be absent (§ 4.8).",
                )

    # ⛔ The gate's own two checks, each refused where the facet has nothing for
    # it to read -- § 4.6's direction rather than § 4.7's, the answer not being
    # needed before a branch is cut. ⚠️ The reason quoted is the **project's
    # own**: `absent_reason` says why it plans in no grouping, and that is the
    # sentence whoever configured this gate has to read.
    # ⛔ A label that yields once its grouping is exhausted reads the same facet
    # the two checks do, so it is held to the same three refusals.
    yielding = [(index, entry) for index, entry in _gate_entries(data, MARK_CHECK)
                if _yields(entry)]
    for index, entry in _gate_entries(data, IN_GROUPING_CHECK, GROUPING_REF_CHECK) + yielding:
        check = entry["check"]
        if _yields(entry):
            check = f"{MARK_CHECK}` with `{YIELDS_KEY}: {YIELDS_EXHAUSTED}"
        named = entry.get(GROUPING_ENTRY_KEY)
        if not carried:
            # ⛔ The **facet's** key and not the gate entry's, which is where
            # §§ 4.6 and 4.7 name theirs for the same pair: the remedy is a
            # decision about what this project plans in, and `readiness[N]` would
            # send whoever reads it to the half that is correct.
            stated = " ".join(str(_get(data, f"{GROUPING_KEY}.absent_reason")).split())
            raise ConfigError(
                f"{GROUPING_KEY}.carrier",
                f"is `none` while `readiness[{index}]` configures `{check}`, which "
                f"reads `{GROUPING_KEY}` and nothing else (§ 5). The check would "
                "report itself unanswered on every item, and the facet's own stated "
                f"reason for planning in no grouping is: {stated!r}. Carry the "
                "facet, or drop the check.",
            )
        # ⛔ Named where there are several and omitted where there is one: the
        # single form resolves to one entry, so a name there would spell a key
        # the configuration already states -- and a check naming none where there
        # are two is handed a stop rather than the first of them (§ 1).
        if named is None:
            if len(carried) > 1:
                raise ConfigError(
                    f"readiness[{index}]",
                    f"configures `{check}` and names no `{GROUPING_ENTRY_KEY}`, "
                    f"while `{GROUPING_KEY}` carries "
                    f"{', '.join(repr(k) for k in sorted(carried))}. A check asking "
                    "about one of several is handed a stop rather than the first of "
                    "them (§ 5, § 4.8).",
                )
            name = next(iter(carried))
        else:
            if not collection:
                raise ConfigError(
                    f"readiness[{index}]",
                    f"configures `{check}` naming the grouping {named!r}, while "
                    f"`{GROUPING_KEY}` is written as one block and resolves to the "
                    f"single entry `{ONE_GROUPING}`. The name would be the entry "
                    "spelling a key the configuration already states (§ 5, § 4.8).",
                )
            if not isinstance(named, str) or named not in carried:
                raise ConfigError(
                    f"readiness[{index}]",
                    f"configures `{check}` naming the grouping {named!r}, which "
                    f"`{GROUPING_KEY}` does not carry — it carries "
                    f"{', '.join(repr(k) for k in sorted(carried))} (§ 4.8).",
                )
            name = named
        if check == GROUPING_REF_CHECK and not carried[name].get("ref_prefix"):
            raise ConfigError(
                f"{GROUPING_KEY}.{name}.ref_prefix" if collection
                else f"{GROUPING_KEY}.ref_prefix",
                f"required where `readiness` configures `{GROUPING_REF_CHECK}` for "
                "this grouping: the ref is the prefix joined onto the grouping's "
                "own value, so with no prefix there is no ref to look for. "
                "`ref_exists` is what names a ref the configuration spells out "
                "(§ 5, § 4.8).",
            )
        if check == GROUPING_REF_CHECK and carried[name].get(REF_ABSENT_KEY) == REF_ABSENT_DEFAULT:
            raise ConfigError(
                f"{GROUPING_KEY}.{name}.{REF_ABSENT_KEY}" if collection
                else f"{GROUPING_KEY}.{REF_ABSENT_KEY}",
                f"is `{REF_ABSENT_DEFAULT}` while `readiness[{index}]` configures "
                f"`{GROUPING_REF_CHECK}` for this grouping: the gate would refuse every "
                "value whose branch is absent, which are the values this setting sends to "
                "the remote's default (§ 5, § 4.8).",
            )

    # ⛔ § 39's corpus read against the same set, and read **here** for this
    # function's own reason: the key it turns on sits one level deeper than any
    # absolute path in `validate` reaches, and the set it has to ask about is the
    # one the loop above produced rather than the raw block.
    _spec_corpus_grouping(data, carried, collection)

    # ⛔ The collision § 4.8 names: one question asked twice, and the copy that
    # carries the project's own word for the grouping is the one the facet exists
    # to delete. ⚠️ The only pair this reader can decide -- what any other field
    # holds is the project's fact rather than the surface's -- so `field_present`
    # keeps every other use it has.
    fields = {
        entry[FIELD_ENTRY_KEY]: name
        for name, entry in carried.items()
        if entry.get("carrier") == "field" and entry.get(FIELD_ENTRY_KEY)
    }
    for index, entry in _gate_entries(data, FIELD_PRESENT_CHECK):
        named = entry.get(FIELD_ENTRY_KEY)
        if named in fields:
            at = (
                f"{GROUPING_KEY}.{fields[named]}" if collection else GROUPING_KEY
            )
            raise ConfigError(
                f"readiness[{index}].{FIELD_ENTRY_KEY}",
                f"is {named!r}, which `{at}.{FIELD_ENTRY_KEY}` names as where that "
                f"grouping is held. `{FIELD_PRESENT_CHECK}` states a field and "
                "nothing else, so this entry puts the project's own word for the "
                f"grouping inside the gate — which is what `{IN_GROUPING_CHECK}` "
                "exists to ask instead (§ 5, § 4.8).",
            )

    # ⛔ § 33's publishing half read against this facet, and read **here** rather
    # than in `_validate_deploy` for this function's own reason: the names a
    # target may write sit one level deeper than any absolute path in `validate`
    # reaches, so the shape of the key is held there and which grouping it may
    # name is held here. ⚠️ The three refusals are the gate's three, one facet
    # over -- a project planning in no grouping, the single form named, and a
    # name the facet does not carry -- because a target asking about a grouping
    # and a check asking about one are the same question of the same facet.
    for index, target in enumerate(as_list(_get(data, "deploy"))):
        if not isinstance(target, dict):
            continue
        named = target.get(GROUPING_ENTRY_KEY)
        if not isinstance(named, str) or named.strip() in ("", "none"):
            continue
        named = named.strip()
        where = f"deploy[{index}].{GROUPING_ENTRY_KEY}"
        if not carried:
            stated = " ".join(str(_get(data, f"{GROUPING_KEY}.absent_reason")).split())
            raise ConfigError(
                f"{GROUPING_KEY}.carrier",
                f"is `none` while `{where}` names the grouping {named!r} (§ 33). "
                "A target scoped to a grouping on a project that plans in none has "
                "no set to publish, and the facet's own stated reason for planning "
                f"in no grouping is: {stated!r}. Carry the facet, or write `none` "
                "on the target.",
            )
        if not collection:
            if named != ONE_GROUPING:
                raise ConfigError(
                    where,
                    f"is {named!r}, while `{GROUPING_KEY}` is written as one block "
                    f"and resolves to the single entry `{ONE_GROUPING}` — which is "
                    "the name to write here, or `none` where this target is scoped "
                    "to no grouping (§ 33, § 4.8).",
                )
        elif named not in carried:
            raise ConfigError(
                where,
                f"is {named!r}, which `{GROUPING_KEY}` does not carry — it carries "
                f"{', '.join(repr(k) for k in sorted(carried))} (§ 33, § 4.8).",
            )

    # ⛔ § 40's record read against this facet, and read **here** for the reason
    # § 33's half above is: under the collection form the names it may hold sit
    # one level deeper than any absolute path in `validate` reaches, and this
    # facet's own refusals have to come first -- a project with a malformed
    # grouping is told about its grouping rather than about its ordering.
    # ⚠️ `carried` and not `groupings`: a grouping carried by nothing is one the
    # project has told this surface it does not have, and a membership test over
    # the names alone would admit an order kept in it.
    if _get(data, "ordering.record.carrier") == "grouping":
        named = _get(data, "ordering.record.grouping")
        # ⚠️ A name is text. A list or a mapping written here is refused by
        # name like any other value the facet does not answer to, rather than
        # ending in a traceback on the membership test below.
        if not isinstance(named, str) or named not in carried:
            raise ConfigError(
                "ordering.record.grouping",
                f"is {named!r}, and the groupings `{GROUPING_KEY}` carries here "
                + (
                    "are " + ", ".join(repr(one) for one in sorted(carried))
                    if carried else
                    "are none at all"
                )
                + ". The order of work is kept in a grouping this project states, "
                "so a name that facet does not answer to is an order kept in "
                "something no `grouping_items` can read (§ 40, § 4.8).",
            )
    return carried


def _sub_words(pattern: re.Pattern[str], text: str, words: dict[str, str]) -> str:
    """`text` with each placement `pattern` finds replaced by its word in `words`."""

    def word(found: re.Match[str]) -> str:
        name: str = found.group(1)
        return words[name]

    return pattern.sub(word, text)


class Config:
    """A project's facts, resolved. Read through the accessors, not the dict."""

    def __init__(self, data: Block, skills_root: str, facts: Facts, source: str | None = None,
                 surface: str | None = None, *, root_key: str | None = None,
                 views: "dict[str, Config] | None" = None,
                 overridden: set[str] | None = None):
        self.data = data
        self.skills_root = skills_root
        self.facts = facts
        # Which of § 1's roots this object answers for, or None where it answers
        # for the project. A view's `data` carries that root's path and its
        # resolved blocks, so every accessor below reads one root's facts
        # without knowing it is doing so -- which is what keeps a consumer
        # written against one repository correct against a project with two.
        self.root_key = root_key
        self.views: dict[str, Config] = views if views is not None else {}
        # The paths some entry states for itself, so a project-level read of one
        # is refused rather than answered from the block it narrows (§ 1).
        self.overridden = overridden or set()
        # § 4.8's groupings this project carries, keyed by name -- `ONE_GROUPING`
        # alone where the facet is the single form, and empty where the carrier
        # is `none`. ⛔ Filled by `_resolve` once the facet's own rules have run,
        # and `_resolve` is what both loaders go through, so every object a
        # caller is handed has been through them. ⚠️ Empty is the project
        # planning in no grouping, which is why `grouping()` below stops with the
        # project's own reason instead of returning nothing: the two readings of
        # an empty answer are what that stop tells apart.
        self.groupings: dict[str, Block] = {}
        # The file this came from, where it came from one. `None` for a
        # configuration handed over as text, which is the self-test loading the
        # examples -- reporting a path that was never opened would be the
        # plausible-looking wrong answer this whole section is about.
        self.source = source
        # The surface it was held to, which `surface_for` resolved and § 1 puts
        # in what a role names. Two copies can answer the question -- the
        # installed plugin's and a shipping project's own tree -- so which one
        # ruled is a fact about the resolution rather than a constant.
        self.surface = surface or SURFACE
        # § 28's two reads, each held after the first: the list is already
        # validated by `validate`, and a role reading several of one project's
        # private values reads the file once rather than once per value.
        # ⚠️ **Per object and not per project**, which is stated rather than
        # implied: § 1's collection builds a view per code root beside the
        # project-level object, so a project with named roots may open the layer
        # once per view. None of the marked keys sits in a per-root block, so
        # every consumer reads them through one object today -- and a marked key
        # that did would want the cache moved rather than this comment.
        self._private_listed: list[str] | None = None
        self._private_read: Block | None = None
        # § 28's named blocks, already in `data` by the time this object exists.
        # Set by `_resolve`, which is what put them there.
        self.private_blocks: list[str] = []
        # § 46: each `# unread` key the file stated as other than its default,
        # with the value it stated -- the configuration itself now holds the
        # default, so this is the only place the stated value survives.
        self.unread: dict[str, Value] = {}
        # Each `# default` path the project left unstated, so a report can say whether the
        # value that ruled was stated or defaulted: after load the two read the same.
        self.defaulted: frozenset[str] = frozenset()

    # -- the roots. The skills root is where the role ran (§ 1); the code root is
    # read from the file found there and is never inferred.

    @property
    def config_path(self) -> str | None:
        """The file this configuration was read from, absolute, or None.

        Reported so a role can say *which project* it resolved. Under § 1 the
        skills root is the directory the role ran in, and a role run from a
        sibling project that has a configuration of its own resolves that
        project and proceeds -- naming the file is the only thing that makes
        that visible at the moment it happens.
        """
        return self.source

    @property
    def surface_path(self) -> str:
        """The surface this configuration was held to, absolute.

        Reported for the reason `config_path` is: where a project ships this
        surface as well as consuming it, the copy that ruled is a fact a role
        states rather than one a reader of the output has to work out.
        """
        return os.path.abspath(self.surface)

    @property
    def code_root(self) -> str:
        stated = self.get("roots.code")
        if not isinstance(stated, str):
            raise TypeError(f"roots.code is {type(stated).__name__}, not a path")
        return os.path.normpath(os.path.join(self.skills_root, stated))

    @property
    def root_keys(self) -> list[str]:
        """The names § 1's roots are addressed by, in the order stated."""
        return list(self.views)

    def root(self, key: str) -> "Config":
        """One of § 1's roots by name, or a stop naming the ones there are.

        ⛔ The stop is § 1's: a role handed a root this project does not carry
        reports it rather than falling back to whichever root is first. The key
        reaching here is the name § 1's collection gives a root -- from a
        person, from an invocation, or from `root_for` below, which is where an
        item's own answer is turned into one.
        """
        if key in self.views:
            return self.views[key]
        raise ConfigError(
            "roots.code",
            f"carries no root named {key!r}. It carries "
            f"{', '.join(repr(k) for k in self.views) or 'none'} (§ 1).",
        )

    def root_for(self, values: list[str]) -> "Config":
        """§ 1's root the item itself names, by § 4.7's facet, or a stop.

        `values` is what the item carries on whichever carrier the facet names:
        every label on it, the named field's value, or its title. ⛔ **One
        implementation, so two roles cannot disagree** -- the alternative is
        each role matching a prefix for itself, which is the divergence § 4.7's
        mapping exists to close, one facet over from the branch name's.

        The refusals are § 4.7's, and both directions are stops: an item naming
        no root and an item naming two are each reported rather than resolved,
        because the permissive reading of either is this project's work landing
        in the wrong repository.
        """
        # ⛔ A view is refused rather than answered, and it is told apart from a
        # single-root project by its own key and not by the number of roots it
        # carries: `_resolve` narrows every view to itself, so both hold one.
        # Reviewed on this change: a view answered with *its* root whatever the
        # item said, which is the silent pick this method exists to refuse, one
        # caller further in than § 1's own refusal reaches.
        if self.root_key is not None:
            raise ConfigError(
                "work_item.code_root",
                f"cannot be resolved against the root `{self.root_key}` alone: this "
                "configuration has already been narrowed to one root, so the "
                "question *which root does this item name* has been answered by "
                "whoever narrowed it. Ask the project (§ 4.7).",
            )
        # One root is the case § 4.7 refuses the facet in, so there is nothing
        # on the item to read and nothing to disagree with. ⚠️ Reported as the
        # one root rather than refused: a role calling this on a single-root
        # project is correct, and what it needs back is the root.
        if len(self.views) < 2:
            return self.only_root
        carrier = self.get("work_item.code_root.carrier")
        if carrier == "none":
            stated = " ".join(str(self.get("work_item.code_root.absent_reason")).split())
            raise ConfigError(
                "work_item.code_root.carrier",
                "is `none`, so no item here states which repository it belongs to "
                f"and the project's stated reason is: {stated!r}. The root arrives "
                "on the invocation instead, and a role takes neither the first of "
                f"{', '.join(repr(k) for k in self.views)} nor a guess (§ 4.7).",
            )
        mapping = as_block(self.get("work_item.code_root.roots"))
        held = [v for v in values if isinstance(v, str) and v.strip()]
        prefix = as_text(self.get("work_item.code_root.label_prefix"))
        # ⛔ A carrier an item holds one of is handed one value, and several is a
        # stop rather than a search through them. Reviewed on this change: a title
        # handed over unquoted arrives word-split, and one *word* of it opening
        # with a mapped value resolved the item -- so the permissive reading of a
        # longer list is the wrong root reached through a shell quirk.
        if carrier in ONE_VALUE_CARRIERS and len(held) > 1:
            raise ConfigError(
                "work_item.code_root",
                f"was handed {len(held)} values for the `{carrier}` carrier, which "
                f"an item holds one of: {', '.join(repr(v) for v in held)}. A title "
                "or a field value is one string, and a list of them is a value that "
                "was split on the way in (§ 4.7).",
            )
        matched: set[str] = set()
        for key, value in mapping.items():
            for carried in held:
                # Each carrier matched the way § 4.7 states it is held: a label
                # is the mapped value behind the axis's prefix, a field is the
                # value itself, and a title prefix opens the title as a whole
                # word -- never as a bare `startswith`, which is the finding
                # `_opens_with` above carries.
                if carrier == "label":
                    found = carried.startswith(prefix) and carried[len(prefix):] == value
                elif carrier == "title_prefix":
                    found = isinstance(value, str) and _opens_with(carried, value)
                else:
                    found = carried == value
                if found:
                    matched.add(key)
        if len(matched) == 1:
            return self.views[next(iter(matched))]
        shown = ", ".join(repr(v) for v in held) or "nothing"
        if not matched:
            # ⚠️ The two cases are named apart, because their remedies are: an
            # item holding nothing needs the value added, and an item holding
            # something no root answers to needs that value corrected or the
            # mapping extended. Reviewed on this change, where one message said
            # *not stated on this item* about an item that stated something.
            raise ConfigError(
                "work_item.code_root",
                ("is not stated on this item at all" if not held else
                 f"names no root this project carries: the item holds {shown}")
                + f", and the facet's carrier `{carrier}` holds "
                f"{', '.join(f'{v!r} for {k}' for k, v in mapping.items())} (§ 4.7). "
                "⛔ The first root is not the answer -- a role stops here rather "
                "than landing the work in whichever repository is written first.",
            )
        # ⚠️ The roots are named and their number is not: the mapping may hold
        # more than two, and a message saying *two* would be wrong on a project
        # this reader accepts.
        raise ConfigError(
            "work_item.code_root",
            f"resolves to {', '.join(sorted(matched))} on this item, which carries "
            f"{shown}. An item belongs to one repository (§ 4.7), and which of the "
            "roots it names is meant is not this reader's to choose.",
        )

    def grouping(self, name: str | None = None) -> Block:
        """§ 4.8's grouping, by name where the project carries several.

        Returns the block with the name it resolved under beside it, so a role
        can say *which* grouping it read as well as what it says — § 1's rule
        that a role states what it resolved, at the facet where a project
        legitimately holds two.

        ⛔ **Every failure is a stop.** A project planning in no grouping, a name
        this project does not carry, and a role asking for one of several
        without naming it are three refusals rather than three defaults: the
        permissive reading of the last is an item filed into whichever grouping
        happens to be first, which is the one wrong value § 4.8 says is
        invisible on the item itself.
        """
        if not self.groupings:
            stated = " ".join(str(self.get(f"{GROUPING_KEY}.absent_reason")).split())
            raise ConfigError(
                f"{GROUPING_KEY}.carrier",
                "is `none`, so this project plans its items into no grouping and "
                f"there is none to read. Its stated reason is: {stated!r}. A role "
                "that needs one asks for it rather than choosing (§ 4.8).",
            )
        if name is None:
            # ⛔ One answer is handed back and several is a stop, never the first
            # of them -- § 1's rule that a fact some entry states is refused at
            # the project level, which is what keeps a role from planning work
            # into the release scope because it was written above the iteration.
            if len(self.groupings) > 1:
                raise ConfigError(
                    GROUPING_KEY,
                    "carries "
                    f"{', '.join(repr(k) for k in sorted(self.groupings))}, so which "
                    "one is meant is not this reader's to choose. Name it (§ 4.8).",
                )
            name = next(iter(self.groupings))
        if name not in self.groupings:
            raise ConfigError(
                GROUPING_KEY,
                f"carries no grouping named {name!r}. It carries "
                f"{', '.join(repr(k) for k in sorted(self.groupings))} (§ 4.8).",
            )
        return {"name": name, **self.groupings[name]}

    def grouping_ref(self, value: str, name: str | None = None) -> str | None:
        """The ref § 4.8's `ref_prefix` composes from one grouping value, or `None`.

        ⛔ **The one composition**, read by every role that needs the branch a
        grouping's value names: § 5's `grouping_ref_exists` asks whether it is
        on the remote, and § 10's claim is cut from it. Two compositions are two
        answers free to disagree, and the disagreement is a claim cut from one
        branch after the gate confirmed another.

        `None` is the grouping stating no `ref_prefix`, which is § 10's default
        arm and not a failure. Which grouping is meant is `grouping`'s answer,
        with every one of its stops.
        """
        prefix = self.grouping(name).get("ref_prefix")
        return f"{prefix}{value}" if prefix else None

    def grouping_ref_absent(self, name: str | None = None) -> str:
        """§ 4.8's `ref_absent`: `default` or `refuse`, `refuse` where unset.

        What a claim is cut from where the remote answered and holds no branch at
        the composed ref. A remote that could not be read refuses under either.
        """
        return str(self.grouping(name).get(REF_ABSENT_KEY) or REF_ABSENT_REFUSE)

    def grouping_default(
        self,
        name: str | None = None,
        *,
        from_value: str | None = None,
        given: str | None = None,
    ) -> Block:
        """§ 4.8's value for one item's grouping: given, mapped, or asked for.

        ⛔ The source value is the one handed over or already on the item, and
        this method never works it out -- § 4.6's rule for a tier, which a map
        from the tier does not lift. Where nothing answers, the answer is `ask`
        and never the first grouping, the map's commonest value, or a blank.
        """
        block = self.grouping(name)
        at = grouping_at(block["name"])
        answer: Block = {"grouping": block["name"], "value": None}
        if given is not None and str(given).strip():
            return {**answer, "value": given, "source": "given",
                    "report": "the value given on the request, which wins over any map (§ 4.8)"}
        source, mapping = block.get(DEFAULT_FROM_KEY), as_block(block.get(DEFAULT_MAP_KEY))
        if source is None:
            if block.get("current") == "discoverable":
                return {**answer, "source": "discoverable",
                        "report": "the tracker names the current grouping; read it there (§ 4.8)"}
            return {**answer, "source": "ask",
                    "report": f"`{at}` states no default, so the grouping is asked for (§ 4.8)"}
        if from_value is None or not str(from_value).strip():
            return {**answer, "source": "ask",
                    "report": f"`{at}.{DEFAULT_FROM_KEY}` maps from `{source}`, and no "
                    f"`{source}` value was handed or is on the item; it is never "
                    "derived (§ 4.6), so the grouping is asked for (§ 4.8)"}
        if from_value not in mapping:
            return {**answer, "source": "ask",
                    "report": f"`{at}.{DEFAULT_MAP_KEY}` carries no entry for `{source}` "
                    f"{from_value!r}, so the grouping is asked for (§ 4.8)"}
        value = mapping[from_value]
        if block.get(DEFAULT_BY_KEY) == BY_POSITION:
            # ⛔ The reader holds no tracker, so the position is handed on rather
            # than counted here: a value worked out from a list this module never
            # read would be the guess § 4.8 forbids.
            return {**answer, "source": BY_POSITION, "position": value,
                    "rule": {"from": source, "value": from_value,
                             "entry": f"{at}.{DEFAULT_MAP_KEY}"},
                    "report": f"mapped from `{source}` {from_value!r} to the {value} "
                    f"open grouping by `{at}.{DEFAULT_MAP_KEY}`; the position is "
                    "counted over the tracker's open groupings by `port.py "
                    "--default-of` (§ 4.8)"}
        return {**answer, "value": value, "source": "map",
                "rule": {"from": source, "value": from_value, "entry": f"{at}.{DEFAULT_MAP_KEY}"},
                "report": f"mapped from `{source}` {from_value!r} to {value!r} by "
                f"`{at}.{DEFAULT_MAP_KEY}` (§ 4.8)"}

    def tier(self, name: str, against_target: str | None = None) -> Block:
        """§ 31's suites classified under one tier, and what each needs.

        The reading the launching role is owed, performed here for the reason
        `person_for` below is one implementation: a role parsing this facet for
        itself is a second reader of it, free to disagree about what the project
        wrote. ⛔ And it **renders** every key an entry carries rather than only
        the ones the caller asked about, which is what holds them: a field no
        output prints is a field nothing asserts, so `refused_on` and
        `selection_held_by` would otherwise be validated and then unread.

        ⛔ Three answers, and never two. A tier the project states as unable to
        run comes back with its suites; a tier it does not state comes back
        `stated: false` with its suites empty -- which is § 31's *what is absent
        from the list is a suite with nothing to lack* and ⛔ never *a tier that
        failed*; and a facet the project states absent comes back
        `carried: false` with the project's own reason, which is
        [§ 2](#2-code-host)'s absence-of-signal rule arriving where a role would
        otherwise read *no suites* as *nothing to run*.

        ⚠️ `verdict` is reported as the pair it is -- where it came from and what
        it is read out of -- and a suite that states neither comes back
        `source: null`, which the launching role reads as **no answer** and never
        as green. That is the one arm of this facet that must not weaken, so it
        is carried in the shape of the answer rather than left to a reader.

        ⛔ `against_target` answers the refusal rather than describing it. § 31
        makes the refusal the reviewing role's **act**, and an act performed on
        `refused_on` read by the role is that role matching § 33's names for
        itself -- a second resolution of a vocabulary this reader already holds,
        free to disagree with it about a name's case, its spacing or its
        presence. So the question *is this suite refused on this target* is
        asked here and comes back per suite as `refused`, and ⛔ the name is
        held to § 33's own list before any suite is read: a target nothing
        deploys to is a stop and never an answer of `false`, which is the
        reading that would run a refused suite against every target there is.
        """
        names = vocabulary(self.facts, "test_tiers.tier", "a tier")
        if name not in names:
            raise ConfigError(
                "test_tiers.tier",
                f"is asked about as {name!r}; the surface states "
                f"{' | '.join(names)}. ⛔ A project's own word for a tier never "
                "enters, so a reading asked under one answers about no tier at "
                "all rather than about the nearest one (§ 31).",
            )
        # ⛔ Before the carrier is read, and before any suite is: the name is
        # § 33's and the question asked under one it does not state is asked
        # about no target at all. ⚠️ Stopping here rather than answering `false`
        # is the direction that matters -- a misspelled target answered *not
        # refused* runs the one suite the project refused on it.
        if against_target is not None:
            stated_targets = [
                target_name
                for target in as_list(self.get("deploy"))
                if isinstance(target, dict) and isinstance(target_name := target.get("name"), str)
            ]
            if against_target not in stated_targets:
                raise ConfigError(
                    "deploy",
                    f"states no target named {against_target!r}. It states "
                    f"{', '.join(repr(n) for n in sorted(stated_targets)) or 'no target'}; "
                    "§ 31 resolves a tier's refusal against § 33's own names, so a "
                    "refusal asked about a word nothing deploys to is asked about "
                    "no target rather than answered.",
                )
        if self.get("test_tiers.carrier") == "none":
            stated = " ".join(str(self.get("test_tiers.absent_reason")).split())
            return {
                "tier": name,
                "carried": False,
                "stated": False,
                "against_target": against_target,
                "suites": [],
                "absent_reason": stated,
                "report": [
                    "No test tier is carried (`test_tiers.carrier: none`), so "
                    f"whether a {name!r} suite here could fail to run is "
                    "**unavailable** rather than answered. ⛔ Not a project with "
                    "no such suite, and not a suite that passed.",
                ],
            }
        suites = [
            dict(entry)
            for entry in as_list(self.get("test_tiers.tiers"))
            if isinstance(entry, dict) and entry.get("tier") == name
        ]
        out: list[Block] = []
        for entry in suites:
            source: Block | None = None
            if entry.get("workflow"):
                source = {"from": "host.checks", "workflow": entry["workflow"]}
            elif entry.get("command"):
                source = {"from": "checks_local", "command": entry["command"]}
            elif name == PERSON_JUDGED_TIER:
                # ⛔ The person-judged tier is **answered**, by § 13's own
                # person-answered check, and its sourceless shape is the only one
                # it has. ⚠️ Reported as `null` it was indistinguishable from an
                # unanswered machine tier, and the report line below said it was
                # never green -- which § 31 explicitly denies. Found by review,
                # firing on every project that states such a suite.
                source = {"from": "done", "answered_by": "human"}
            out.append(
                {
                    "tier": name,
                    "needs": list(as_list(entry.get("needs"))),
                    "stood_up_by": entry.get("stood_up_by"),
                    "started": entry.get("started"),
                    "selects": entry.get("selects"),
                    "selection_held_by": entry.get("selection_held_by"),
                    "selection_held": "selection_held_by" in entry,
                    "refused_on": list(as_list(entry.get("refused_on"))),
                    # ⚠️ `null` where no target was asked about, and never
                    # `false`: a suite nobody asked the question of is not a
                    # suite cleared to run against everything.
                    "refused": (
                        None
                        if against_target is None
                        else against_target in as_list(entry.get("refused_on"))
                    ),
                    "verdict": source,
                    # ⛔ Every need with the way it is established, `null` where
                    # the suite states none -- which `needs.py` reports
                    # unestablished rather than read as met.
                    "establish": {
                        need: as_block(entry.get("establish")).get(need)
                        for need in as_list(entry.get("needs"))
                        if isinstance(need, str)
                    },
                    # § 55's way of running exactly the tests an item names,
                    # `null` where the suite states none.
                    "named": entry.get("named"),
                    "affected": entry.get(AFFECTED_KEY),
                }
            )
        report: list[Value] = []
        for entry in out:
            if name == PERSON_JUDGED_TIER:
                report.append(
                    f"A {name!r} suite is answered by a person, through § 13's "
                    "own person-answered check, and never by a run — so it "
                    "states no verdict source and ⛔ that is **not** the "
                    "no-answer shape (§ 31)."
                )
            elif entry["verdict"] is None:
                report.append(
                    f"A {name!r} suite states no verdict source, so it reports "
                    "**no answer** and is never green (§ 31)."
                )
            if not entry["selection_held"]:
                report.append(
                    f"A {name!r} suite states no `selection_held_by`, so its "
                    "criterion is reported **unheld** (§ 31): nothing compares "
                    "what it selects against the suite, in either direction."
                )
            if entry["refused_on"]:
                report.append(
                    f"A {name!r} suite is refused on "
                    f"{', '.join(repr(t) for t in as_list(entry['refused_on']))} — ⛔ a "
                    "refusal to perform rather than a note, and the target "
                    "vocabulary is not this facet's."
                )
            if entry["refused"] is True:
                report.append(
                    f"A {name!r} suite is refused against {against_target!r}: ⛔ "
                    "the refusal is performed **before any case runs**, and a "
                    "suite stopped this way reports refused with this rule rather "
                    "than reporting nothing (§ 31)."
                )
            elif entry["refused"] is False:
                report.append(
                    f"A {name!r} suite is not refused against {against_target!r}, "
                    "so nothing here stops it — ⚠️ which is not a precondition "
                    "met: what it needs is `needs` above, and a tier that could "
                    "not run is never folded into a verdict (§ 31)."
                )
            if entry["started"] == "asked":
                report.append(
                    f"A {name!r} suite is opt-in (`started: asked`), so it is "
                    "never started without being asked for, and § 19's guard is "
                    "what performs the asking."
                )
            unstated = [
                need for need, way in as_block(entry["establish"]).items() if way is None
            ]
            if unstated and name != PERSON_JUDGED_TIER:
                report.append(
                    f"A {name!r} suite states no way to establish "
                    f"{', '.join(repr(n) for n in unstated)}, so `needs.py` reports "
                    "each of those unestablished and the suite is not launched "
                    "(§ 31)."
                )
        if not suites:
            report.append(
                f"This project states no {name!r} suite that needs anything, so "
                "there is nothing here that could fail to run. ⛔ Not a project "
                "with no such suite: § 31 states the list as the suites that "
                "need something rather than an inventory of every suite there is."
            )
        return {
            "tier": name,
            "carried": True,
            "stated": bool(suites),
            "against_target": against_target,
            "suites": [*out],
            "report": report,
        }

    def commitment(self) -> Block:
        """§ 4.2's commitment: who writes each carried value, and who makes the move.

        ⛔ A value stating no writer takes the `ready` status's, so a project
        stating nothing answers exactly as the all-or-nothing rule did -- and a
        status stating `writers` gives it nobody, there being no one writer before
        any work exists. The gating role writes what comes back `procedure` and
        reports every other writer by name; this answer is the one place that
        reads the three keys.
        """
        status = _committed_status(self.get("statuses"))
        if status is None:
            return {
                "status": None,
                "values": [],
                "move": None,
                "report": [
                    f"No status maps the `{COMMITTED_ROLE}` role, so nothing gates an "
                    "item here and no commitment is written (§ 4.2)."
                ],
            }
        if STATUS_WRITERS in status:
            mover, why = None, (
                "the status states a writer per class, and no item has a class "
                "before its work exists"
            )
        else:
            mover, why = status.get("writer") or "procedure", "the status's own"
        values: list[Block] = []
        report: list[Value] = []
        waiting: list[str] = []
        for value in COMMITMENT_VALUES:
            carrier = self.get(f"work_item.{value}.carrier")
            if carrier in (None, "none"):
                values.append({"value": value, "carried": False})
                continue
            stated = self.get(f"work_item.{value}.writer")
            writer = stated if stated is not None else mover
            values.append({
                "value": value,
                "carried": True,
                "carrier": carrier,
                "writer": writer,
                "from": "stated" if stated is not None else f"the `{COMMITTED_ROLE}` status",
                "gate_writes": writer == "procedure",
            })
            if writer != "procedure":
                waiting.append(value)
                report.append(
                    f"The {value} is written by {f'`{writer}`' if writer else 'nobody'} "
                    "here, so the gating role reports it rather than writing it."
                )
        # ⛔ The move waits for every carried value the gate does not write: an
        # item admitted without its commitment reads as gated to every role after
        # it, which is the gating role's own not-admitted rule.
        if mover != "procedure":
            report.append(
                f"The move into `{status.get('name')}` is made by "
                f"{f'`{mover}`' if mover else 'nobody named'} ({why}), so the gating "
                "role reports it as still to be made, naming that writer."
            )
        elif waiting:
            report.append(
                f"The move into `{status.get('name')}` is the procedure's, and it waits "
                f"for the {' and the '.join(waiting)}, which the gating role does not "
                "write here: an item admitted without its commitment reads as gated."
            )
        return {
            "status": status.get("name"),
            "values": [*values],
            "move": {
                "writer": mover,
                "from": why,
                "gate_moves": mover == "procedure" and not waiting,
                "waits_for": [*waiting],
            },
            "report": report,
        }

    def person_for(self, role: str) -> Block:
        """§ 27's identity for one role, looked up in the project's own map.

        Returns the identity, the role asked for, the pointer it was read out
        of, and § 27's axis with whichever discriminator that axis needs -- so a
        report can say where the answer came from as well as what it is, which
        is § 1's rule that a role states what it resolved, arriving at the one
        facet whose value this toolkit may not hold.

        ⛔ **Every failure here is a stop, and not one of them falls back to the
        identity this session authenticates as.** That is the whole of § 27's
        *never resolve a role through who am I*: asking who is running answers a
        different question, the two coincide only while one person runs
        everything, and the check reading this then becomes *assigned to
        whoever is asking* -- green on every item including the ones on the
        wrong person. So an absent facet, an unreadable pointer, a map naming no
        such role and an entry with nothing under `key` are four refusals rather
        than four defaults.

        ⚠️ One implementation, so two roles cannot disagree -- `root_for`'s rule
        one facet over, and it bites harder here: the alternative is each role
        parsing a project's map for itself, and two parsings are free to name
        two people for one role.
        """
        carrier = self.get(f"{PEOPLE_KEY}.carrier")
        if carrier == "none":
            stated = " ".join(str(self.get(f"{PEOPLE_KEY}.absent_reason")).split())
            raise ConfigError(
                f"{PEOPLE_KEY}.carrier",
                f"is `none`, so who holds {role!r} here is **unestablished** -- never "
                "nobody, and never whoever is running this (§ 27). The project's own "
                f"stated reason for carrying no map is: {stated!r}.",
            )
        key = self.get(f"{PEOPLE_KEY}.key")
        source = self.get(f"{PEOPLE_KEY}.source")
        path, tried = _untracked_source(self.skills_root, source)
        try:
            with open(path, encoding="utf-8") as handle:
                mapping = _load_yaml(handle.read(), f"{PEOPLE_KEY}.source")
        except OSError as error:
            raise ConfigError(
                f"{PEOPLE_KEY}.source",
                f"names {source!r}, which did not open {_tried(tried)} "
                f"({error.__class__.__name__}). The pointer is the whole of what this "
                "facet carries (§ 27), so one that does not resolve is reported -- the "
                "map is not guessed at and the running user is not read instead.",
            ) from None
        if not isinstance(mapping, dict) or not mapping:
            raise ConfigError(
                f"{PEOPLE_KEY}.source",
                f"names {source!r}, which read as {type(mapping).__name__} rather than "
                "a mapping of role to identity (§ 27). A document is not read here: a "
                "reader guessing at a table's columns would be guessing in the one "
                "facet that may not, so a project keeping the fact in prose writes a "
                "mapping beside it.",
            )
        if role not in mapping:
            raise ConfigError(
                f"{PEOPLE_KEY}.source",
                f"names no role {role!r}. The map at {source!r} is keyed by "
                f"{', '.join(repr(name) for name in mapping)}, and a role it does not "
                "name is **unanswered** rather than nobody (§ 27, § 11): the "
                "permissive reading of a missing entry is every item passing.",
            )
        entry = mapping[role]
        identity = (
            (entry.get(key) if isinstance(key, str) else None)
            if isinstance(entry, dict) else entry
        )
        # ⛔ One identity, and a collection is a stop rather than the text of
        # one. § 4.7's rule for a carrier an item holds one of, arriving one
        # facet over and failing the same way: the permissive reading renders a
        # list or a block as its own repr, which matches nobody on any tracker --
        # so the comparison answers *the person is somebody else* about a map
        # that may well have named the right people. ⚠️ Reproduced on this
        # change: a role held by two people answered `['one', 'another']`, a
        # plausible-looking identity and a wrong verdict rather than a refusal.
        if isinstance(identity, (list, tuple, dict)):
            raise ConfigError(
                f"{PEOPLE_KEY}.source",
                f"gives {type(identity).__name__} for {role!r} in {source!r}, and § 27 "
                "states an entry as the identity itself or a block one is read out of "
                "under `key` -- one identity either way. A collection is a stop and "
                "never its own text: the rendering matches nobody, and the comparison "
                "then reports the wrong person rather than no answer. A role two people "
                "hold is two roles, or a map this reader cannot resolve.",
            )
        if identity is None or (isinstance(identity, str) and not identity.strip()):
            raise ConfigError(
                f"{PEOPLE_KEY}.key",
                f"is {key!r}, and the entry for {role!r} in {source!r} carries nothing "
                "under it. `key` is how a person is identified on an item, so an entry "
                "with no identity of that kind leaves the comparison nothing to "
                "compare like with like (§ 27).",
            )
        # ⛔ Where on the item to read the person is returned beside the identity
        # and is not left to the calling role to look up again: § 27's `key` is
        # the axis and `field`/`label_prefix` are its discriminators, and a role
        # that re-read them would be the second reading of one mapping this whole
        # facet exists to delete. ⚠️ Null under the axis that needs neither.
        return {
            "role": role,
            "key": key,
            "field": self.get(f"{PEOPLE_KEY}.field"),
            "label_prefix": self.get(f"{PEOPLE_KEY}.label_prefix"),
            "source": source,
            "identity": str(identity),
        }

    def assignee_roles(self) -> list[str]:
        """The roles `readiness`'s `assignee_matches_role` entries name, in gate order, once each.

        ⛔ The one reading of which role the gate compares an item's person against, for the
        writer of that person as much as for the gate: a writer scanning the gate for itself is
        a second reader of the check's spelling, free to disagree with this one (§ 27, § 5).
        """
        roles: list[str] = []
        for _index, entry in _gate_entries({"readiness": self.get("readiness")}, ASSIGNEE_CHECK):
            role = entry.get("role")
            if isinstance(role, str) and role.strip() and role not in roles:
                roles.append(role)
        return roles

    def open_questions(self) -> Block:
        """§ 5's open questions, with the mark resolved off the gate.

        ⛔ The label is read off the one `label_absent` entry and never stated
        here: the load has already refused `file_marked` with none or several,
        so the answer carries the gate's own label and its stop. ⚠️ Null under
        `ask`, where the filing role sets no mark.
        """
        mode = self.get(f"{OPEN_QUESTIONS_KEY}.mode")
        marks = _marks({"readiness": self.get("readiness")})
        marked = mode == OPEN_QUESTIONS_MARKED
        return {
            "mode": mode,
            "label": marks[0][1].get("label") if marked else None,
            "stop": marks[0][1].get("stop") if marked else None,
            "written_on": self.get(f"{OPEN_QUESTIONS_KEY}.written_on") if marked else None,
            "heading": self.get(f"{OPEN_QUESTIONS_KEY}.heading") if marked else None,
        }

    def route_for(self, values: list[str]) -> Block:
        """§ 7's route for an item, from every label it carries and its type.

        ⛔ **Every failure is a stop and none of them falls back to the loop's
        own implementing leg**: two routes naming different carriers, and a
        carrier whose file is not where its kind puts it, are each refused. A
        route the item matches is a statement that the work is not the loop's
        to do, so entering the loop's leg instead would do the work the project
        routed away.

        ⚠️ **A namespaced carrier is unestablished rather than present**: where
        a plugin is installed is the harness's to know, so the answer says so
        and the starting role's invocation is the test.
        """
        held = {str(value) for value in values}
        # ⚠️ Under a `label` carrier the type an item carries *is* the prefixed
        # label, so the bare word is a different label and matches nothing.
        prefix = (
            str(self.get("work_item.type.label_prefix") or "")
            if self.get("work_item.type.carrier") == "label" else ""
        )
        matched: list[tuple[int, Block, str]] = []
        for index, entry in enumerate(as_blocks(self.get(ROUTES_KEY))):
            # ⛔ Which half an entry routes on is the one it states a value for,
            # as the reader decided it at load -- never whichever key is present,
            # a `label: null` beside a `type` being a type route.
            on = "label" if entry.get("label") is not None else "type"
            wanted = str(entry[on]) if on == "label" else f"{prefix}{entry[on]}"
            if wanted in held:
                matched.append((index, entry, on))
        if not matched:
            return {
                "routed": False,
                "carrier": None,
                "detail": "no route matches the item, so its work is entered "
                "through `carriers.implement` (§ 7).",
            }
        # ⛔ Who a route hands the work to is its carrier, or the person where its
        # kind is `person` and it names none: a person's route beside a carrier's
        # is two answers, and stops as two carriers do.
        carriers = {
            PERSON_KIND if entry.get("kind") == PERSON_KIND else entry["carrier"]
            for _, entry, _ in matched
        }
        if len(carriers) > 1:
            raise ConfigError(
                ROUTES_KEY,
                "routes this item to "
                + " and to ".join(
                    f"`{entry.get('carrier') or 'the person'}` (entry {index}, by {on})"
                    for index, entry, on in matched
                )
                + ". Which carrier the work belongs to is the project's to state, "
                "so this is a stop rather than the first of them (§ 7).",
            )
        index, entry, on = matched[0]
        if entry.get("kind") == PERSON_KIND:
            # ⛔ No file is read: the person is no carrier under the skills root,
            # and the implementing leg is not entered in the person's place.
            return {
                "routed": True,
                "carrier": None,
                "kind": PERSON_KIND,
                "by": {on: entry[on]},
                "present": None,
                "read_at": None,
                "detail": (
                    "the item's work is the person's, by hand: the starting role gates and "
                    "claims it, enters neither `carriers.implement` nor a pipeline, writes "
                    "nothing into the tree and ends on the person's working brief (§ 7)."
                ),
            }
        carrier, kind = as_text(entry["carrier"]), as_text(entry["kind"])
        present: str | bool
        where: str | None
        if ":" in carrier:
            present, where = "unestablished", None
        else:
            # ⛔ The name goes into the place's own parts and never into the
            # joined path, which carries the skills root and whatever it spells.
            where = os.path.join(
                self.skills_root,
                *(part.format(name=carrier) for part in ROUTE_PLACES[kind]),
            )
            present = os.path.isfile(where)
        if present is False:
            raise ConfigError(
                f"{ROUTES_KEY}[{index}].carrier",
                f"names the {kind} `{carrier}`, and nothing is at {where!r}. A route "
                "to a carrier that is not there is a stop naming it, never the "
                "loop's own leg entered in its place (§ 7).",
            )
        return {
            "routed": True,
            "carrier": carrier,
            "kind": kind,
            "by": {on: entry[on]},
            "present": present,
            "read_at": where,
            "detail": (
                f"the item is handed to the {kind} `{carrier}` after the gate and "
                "the claim, in place of `carriers.implement` (§ 7)."
                + (" Its install is the harness's to know, so the invocation is "
                   "the test and a refused one is the stop."
                   if present == "unestablished" else "")
            ),
        }

    def commit_rule_for(
        self, paths: Sequence[object], branch: str, ahead: list[str] | None = None
    ) -> Block:
        """§ 6's answer on one commit: which of its staged paths a branch admits.

        Every rule whose `branches` matches applies, and a path has to be
        admitted by each. Returns the verdict, the paths to commit and whether
        that commit is pushed, whether a push carrying the commits through
        review may be made, the paths committed after the first and never pushed,
        the paths that were not admitted, and which rules decided it -- so a
        committing role names what it left out or kept local without deriving
        any of it.

        `ahead` is every path the branch's unpushed commits already carry, for
        a rule that keeps commits local: a push publishes the branch's whole
        history, so a commit pushed over a kept one would publish it too.
        """
        held = _changed_paths(paths, BRANCH_RULES_PATH)
        # ⛔ An empty list is refused rather than admitted: every path of
        # nothing is admitted vacuously, which answers about a commit nobody
        # described.
        if not held:
            raise ConfigError(
                BRANCH_RULES_PATH,
                "was handed no staged path, so there is no commit to hold against "
                "a rule. ⛔ Not answered as admitted: every path of an empty list "
                "is admitted vacuously (§ 6).",
            )
        if not isinstance(branch, str) or not branch.strip():
            raise ConfigError(
                BRANCH_RULES_PATH,
                f"was handed {branch!r} as the branch, which names none. ⛔ Not "
                "answered as unruled: a commit with no branch would match no rule "
                "and be admitted whole (§ 6).",
            )
        rules = as_blocks(self.get(BRANCH_RULES_PATH))
        applying = [
            (index, rule)
            for index, rule in enumerate(rules)
            if any(_matches(branch, glob) for glob in as_texts(rule["branches"]))
        ]
        answer: Block = {
            "verdict": UNRULED,
            "branch": branch,
            "rules": [index for index, _ in applying],
            "commit": [*held],
            "push": True,
            "push_for_review": True,
            "local": [],
            "left_out": [],
            "why": "",
        }
        if not applying:
            answer["why"] = (
                f"No rule under `{BRANCH_RULES_PATH}` matches `{branch}`, so the "
                "commit carries what was staged, as it does today (§ 6)."
            )
            return answer
        named = ", ".join(f"[{index}]" for index, _ in applying)
        keeps = any(rule.get("otherwise") == OTHERWISE_KEEPS for _, rule in applying)
        if ahead is None and keeps:
            raise ConfigError(
                BRANCH_RULES_PATH,
                f"keeps commits local on `{branch}` under {named}, and was handed no "
                "unpushed path. ⛔ Not answered as nothing unpushed: a push publishes "
                "every commit under it, so the answer needs what the branch already "
                "holds unpushed. Pass `--ahead`, with no path where there is none "
                "(§ 6).",
            )
        ahead = _changed_paths(ahead, BRANCH_RULES_PATH) if ahead else []

        def refusing(path: str) -> list[Value]:
            return [
                rule.get("otherwise")
                for _, rule in applying
                if "paths" in rule and not any(_matches(path, g) for g in as_texts(rule["paths"]))
            ]

        stopped = [p for p in held if OTHERWISE_STOPS in refusing(p)]
        left = [p for p in held if OTHERWISE_LEAVES in refusing(p)]
        # ⛔ A path refused by a rule that leaves it out and by one that keeps it
        # is left out: adding a rule can only narrow what a branch takes.
        kept = [p for p in held if refusing(p) and p not in left]
        never = any(rule.get("push") == PUSH_NEVER for _, rule in applying)
        if stopped:
            refused = [p for p in held if refusing(p)]
            answer.update(
                verdict=STOPPED, commit=[], push=False, push_for_review=False,
                left_out=[*refused],
            )
            answer["why"] = (
                f"`{branch}` admits none of {', '.join(refused)} under "
                f"`{BRANCH_RULES_PATH}` {named}, and a rule refusing one says "
                "`stop`: no commit is made (§ 6)."
            )
            return answer
        answer["left_out"] = [*left]
        local = kept
        commit = [p for p in held if p not in left and p not in kept]
        answer["local"] = [*local]
        answer["commit"] = [*commit]
        reasons = []
        if left:
            answer["verdict"] = LEFT_OUT
            reasons.append(
                f"`{branch}` admits none of {', '.join(left)} under "
                f"`{BRANCH_RULES_PATH}` {named}, so they are left out and stay in "
                "the tree."
            )
        elif kept:
            answer["verdict"] = KEPT_LOCAL
        else:
            answer["verdict"] = ADMITTED
            reasons.append(
                f"Every staged path is admitted on `{branch}` by "
                f"`{BRANCH_RULES_PATH}` {named}."
            )
        # Paths an earlier commit kept local: pushing over them publishes them.
        unpushed = [p for p in ahead if refusing(p)]
        if never:
            reasons.append(
                f"A rule says `push: {PUSH_NEVER}` on `{branch}`, so nothing is "
                "pushed and every commit stays local."
            )
        elif unpushed:
            reasons.append(
                f"The branch already holds {', '.join(unpushed)} in an unpushed "
                "commit, and a push would publish it too, so nothing is pushed and "
                "every commit stays local."
            )
        if never or unpushed or not commit:
            # ⛔ Nothing is published, so a split buys nothing: what is committed
            # goes in one local commit.
            commit = commit + local
            local = []
            answer["commit"] = [*commit]
            answer["local"] = []
            answer["push"] = False
        if kept and not (never or unpushed):
            them = "it" if len(kept) == 1 else "them"
            reasons.append(
                f"{', '.join(kept)} {'is' if len(kept) == 1 else 'are'} not admitted "
                f"for publishing on `{branch}`, so "
                + (f"a second commit carries {them} after the pushed one"
                   if local else f"the one commit carries {them}")
                + " and is never pushed; the reply names that commit."
            )
        # A push that puts the commits in front of review -- a change's own
        # branch -- carries a kept commit through review, and only `never` stops it.
        answer["push_for_review"] = not never and bool(commit)
        if not commit:
            reasons.append(
                "⚠️ Nothing is left to commit, so no commit is made rather than an "
                "empty one."
            )
        answer["why"] = " ".join(reasons) + " (§ 6)"
        return answer

    def exempt_for(self, paths: Sequence[object], kind: str | None = None) -> Block:
        """§ 30's verdict on one change: does it go through the loop or not.

        `paths` is the change's own files, repository-relative. `kind` is what
        the change **is**, for a class that states one -- absent where nobody has
        answered that yet, which is the third verdict rather than a default.

        Returns the verdict, every class that matched, the destination branch an
        exempt change is committed to, and the paths that fell outside every
        class -- so the run report § 30 requires can say *which class and why*
        without the calling role re-deriving any of it.

        ⛔ **No count of anything reaches this method.** Not the number of
        changed paths, not a diff size, not a line total: § 30's axis is what a
        change is, and the failure of the other axis is a release whose
        unticketed tooling work is *larger* than the ticketed product changes
        beside it. So a change wholly inside a class is exempt at one line and
        at two hundred files alike, which is a property of this signature rather
        than of a rule written below it.

        ⛔ **One implementation, so two roles cannot disagree** -- `root_for`'s
        and `person_for`'s rule arriving at the facet where the permissive
        reading is a commit that skipped every check the loop owns.
        """
        held = _changed_paths(paths, EXEMPT_CLASSES_PATH)
        # ⛔ A decision with no changed path is a stop and never *exempt*: the
        # permissive reading of an empty list is a class whose `paths` are
        # vacuously all matched, which exempts every change a caller forgets to
        # describe. § 11's rule in the direction that costs.
        if not held:
            raise ConfigError(
                EXEMPT_CLASSES_PATH,
                "was handed no changed path, so there is nothing to hold against a "
                "class. ⛔ Not answered as exempt: a class's `paths` are matched "
                "against every changed path, and an empty list meets that vacuously "
                "-- which would exempt whatever a caller failed to describe (§ 30).",
            )
        # ⛔ The kind is held to § 30's closed set here as well as in `validate`,
        # and for a different reason: a configuration's kinds are checked where it
        # is read, while *this* value arrives from a role at decision time. A
        # misspelling answered `through_the_loop` -- which is safe and silent, and
        # drops the exemption the project configured with nothing said.
        published = vocabulary_list(
            self.facts, EXEMPT_KINDS_PATH, "a change kind handed to a decision"
        )
        if kind is not None and kind not in published:
            raise ConfigError(
                EXEMPT_KINDS_PATH,
                f"was handed {kind!r}, which § 30 does not publish: "
                f"{' | '.join(published)}. ⛔ Not answered as *not exempt*: that is "
                "the safe-looking reading, and what it does is drop the exemption "
                "the project configured without saying a word.",
            )
        classes = as_blocks(self.get(EXEMPT_CLASSES_PATH))
        destination = self.get(EXEMPT_DESTINATION_PATH)
        answer: Block = {
            "verdict": THROUGH_THE_LOOP,
            "classes": [],
            "destination": None,
            "paths": [*held],
            "outside": [],
            "asked_of": None,
            "kind": kind,
            "why": "",
        }
        if not classes:
            answer["why"] = (
                f"`{EXEMPT_CLASSES_PATH}` is empty, so every change this project "
                "makes goes through the loop (§ 30)."
            )
            return answer

        matched: list[str] = []
        pending: list[tuple[str, list[str]]] = []
        covered: set[str] = set()
        # ⛔ Whether any class states `paths` at all, because `outside` is
        # meaningless without one: with every class decided by its kind, a path
        # is outside nothing, and reporting the whole change as outside would
        # name the wrong reason -- the kind is what excluded it. Found by the
        # suite beside this, where a kind-excluded change reported every one of
        # its paths as the cause.
        held_to_paths = False
        # ⛔ Whether one single class covered **every** changed path, which is a
        # different fact from the union of the classes covering them and is what
        # separates the last two reasons below. Found by review on this change:
        # the *covered between the classes* reason was keyed on the union, so a
        # change whose paths one class covers whole and whose **kind** that class
        # excludes was reported as a split -- naming the paths, which were not the
        # reason, and inverting the defect the reason was added to fix.
        wholly = False
        for entry in classes:
            name = as_text(entry.get("name"))
            globs = as_texts(entry.get("paths"))
            kinds = as_texts(entry.get("kinds"))
            if globs:
                held_to_paths = True
                inside = {p for p in held if any(_matches(p, g) for g in globs)}
                covered |= inside
                # ⛔ `every` and not `any`: a change touching an exempt path and
                # a non-exempt one is not exempt, which is the case § 30 names as
                # the one that waves code through under cover of a documentation
                # edit. ⚠️ **What the duplicate case turns on is the dedup above
                # and not this line**: the first form measured a set's size
                # against the list's, so one path named twice read as one path
                # missing -- and with `held` deduplicated the two forms agree.
                # Sets either side anyway, as the direct expression of *every
                # changed path is inside*, and the suite holds the dedup.
                if inside != set(held):
                    continue
                wholly = True
            if kinds:
                if kind is None:
                    pending.append((name, kinds))
                    continue
                if kind not in kinds:
                    continue
            matched.append(name)

        outside = [p for p in held if p not in covered] if held_to_paths else []
        answer["outside"] = [*outside]
        if matched:
            # ⛔ `outside` is cleared on this verdict rather than carried: it is
            # the *reason* a change went through the loop, and a change that is
            # exempt has no residue to name. Carried onto an exemption it reads
            # as a caveat on a verdict that has none.
            answer.update(
                verdict=EXEMPT,
                classes=[*sorted(matched)],
                outside=[],
                destination=destination,
                # ⚠️ *Wholly inside*, and not *every changed path is inside*,
                # which is what this said first: a class may state no `paths` at
                # all, and that wording claimed a path test the class never ran.
                why="the change is wholly inside "
                + ", ".join(repr(n) for n in sorted(matched))
                + (f" and its kind is {kind!r}" if kind else "")
                + " (§ 30).",
            )
            return answer
        if pending:
            # ⚠️ Reported before the not-exempt arm below, because an unanswered
            # question is not a verdict: the paths have already settled their
            # half, and what is missing is the kind nobody has stated.
            asks = self.get(BORDERLINE_PATH) == BORDERLINE_ASKS
            answer.update(
                verdict=ASK,
                classes=[*sorted(name for name, _ in pending)],
                destination=destination,
                asked_of="person" if asks else "session",
                # ⚠️ *Exclude none of*, for the reason the arm above says
                # *wholly inside*: a kinds-only class states no glob, so a
                # message about the paths being inside it describes a test that
                # did not run. What is true of both shapes is that nothing in
                # the changed paths rules the class out.
                why="the changed paths exclude none of "
                + ", ".join(
                    f"{name!r}, which covers "
                    + ", ".join(repr(k) for k in sorted(kinds))
                    for name, kinds in sorted(pending)
                )
                + f", and the change's kind is not stated. `{BORDERLINE_PATH}` is "
                + f"{self.get(BORDERLINE_PATH)!r}"
                # ⛔ The residue named rather than left to contradict `outside`:
                # the paths below fell outside every class that states any, and a
                # report carrying that list beside a sentence saying the paths
                # exclude nothing said two opposite things. Found by review.
                + (
                    "; these changed paths are outside every class that states "
                    "paths: " + ", ".join(repr(p) for p in outside)
                    if outside
                    else ""
                )
                + " (§ 30).",
            )
            return answer
        # ⛔ Three reasons and not two, because *covered between them* is its own
        # case: exemption needs **one** class to cover every changed path, so a
        # change whose paths are split across two classes is outside none of them
        # and inside none of them either. Found by review, where it reported an
        # empty `outside` and blamed a kind that had decided nothing.
        #
        # ⛔ And the split is read from `wholly` rather than from the union, which
        # is the second review's finding on the same three lines: keyed on the
        # union alone this arm fired wherever the classes *jointly* covered the
        # change, so a class covering every path and excluding the **kind** was
        # reported as a split -- naming the paths that were not the reason, and
        # for a single changed path naming a split that cannot exist. ⚠️ With
        # `wholly` in it the arm needs two paths to reach at all, since one path
        # the union covers is one some single class covers.
        answer["why"] = (
            (
                "these changed paths are outside every class: "
                + ", ".join(repr(p) for p in outside)
            )
            if outside
            else (
                "no single class covers every changed path -- "
                + ", ".join(repr(p) for p in held)
                + " are covered between the classes rather than by one of them"
                if held_to_paths and covered >= set(held) and not wholly
                else (
                    f"no class covers a change of kind {kind!r}"
                    if kind
                    else "no class covers this change"
                )
            )
        ) + " (§ 30)."
        return answer

    @property
    def only_root(self) -> "Config":
        """This project's one root, or a stop naming the several it has."""
        if self.root_key is not None:
            return self
        if len(self.views) == 1:
            return next(iter(self.views.values()))
        raise ConfigError(
            "roots.code",
            f"carries {len(self.views)} named roots -- "
            f"{', '.join(repr(k) for k in self.views)} -- and this read wants one. "
            "Name the root (§ 1); a role with no key for it stops rather than "
            "taking the first.",
        )

    @property
    def tracker_kind(self) -> str:
        return as_text(self.get("tracker.kind"))

    @property
    def has_tracker(self) -> bool:
        return self.tracker_kind != "none"

    @property
    def answering(self) -> "Config":
        """The object a read of this configuration is answered from.

        Itself, except for § 1's collection carrying **one** root, where it is
        that root's view. A collection of one is the only form that can state
        `command_roots` beside a root's other per-root blocks under one entry, and
        it has one answer to every per-root question -- so a project-level read
        refused there with *there is no one answer to give* would be false, and
        every consumer written against the single form would stop on a
        configuration the reader accepted. ⚠️ The view and not this object's own
        dict: the per-root blocks are inside the entry, and only the view lifts
        them to where every accessor below reads them.
        """
        if self.root_key is None and len(self.views) == 1 and self.overridden:
            return next(iter(self.views.values()))
        return self

    def standing_in(self, where: str | None) -> "Config":
        """The root a call standing in `where` addresses, or a stop naming why not.

        One root answers whatever `where` is: there is no second root a call
        could mean. Several answer by the deepest code root `where` is inside,
        compared on resolved paths, and a call standing in none of them is a
        stop naming the roots and the directory -- never the first root, by
        § 1's rule that a role with no key for a root stops rather than taking
        the first.
        """
        if self.root_key is not None or len(self.views) < 2:
            return self.only_root
        at = os.path.realpath(where or ".")
        inside = [
            (len(root), key)
            for key, view in self.views.items()
            for root in [os.path.realpath(view.code_root)]
            if at == root or at.startswith(root.rstrip(os.sep) + os.sep)
        ]
        if inside:
            return self.views[max(inside)[1]]
        raise ConfigError(
            "roots.code",
            f"carries {len(self.views)} named roots -- "
            f"{', '.join(f'{k!r} at {v.code_root!r}' for k, v in self.views.items())} "
            f"-- and {at!r} is inside none of them, so which root this call "
            "addresses has no answer. Stand in one of them, or name the root "
            "(§ 1).",
        )

    def per_root(self, path: str) -> list[str]:
        """The per-root facts a project-level read of `path` would cross.

        Empty for a project whose code is one repository written as one path,
        which is why every consumer written against that shape reads on
        unchanged, and empty for a collection of one root, which `answering`
        reads through its one view. Non-empty only where some entry of § 1's
        collection of several states the fact itself -- `host.kind` stated once
        above two roots is still one answer, and is not refused.
        """
        if self.root_key is not None or self.answering is not self:
            return []
        return sorted(
            crossed
            for crossed in self.overridden
            if path == crossed
            or path.startswith(f"{crossed}.")
            or crossed.startswith(f"{path}.")
        )

    @property
    def private_keys(self) -> list[str]:
        """§ 28's listed keys, or none. Held to the surface's marks at load."""
        if self._private_listed is None:
            self._private_listed = _private(self.data, self.facts)
        return self._private_listed

    def _private_layer(self) -> Block:
        """The private file, read once and held. Every failure is a stop.

        ⛔ **Resolved here and not at load**, which is § 27's shape one facet
        over: the file is outside the repository, so a configuration that merely
        validates -- an example, a project read on another machine -- must load
        without it, and a value is read when something actually needs it.

        ⛔ **And not one failure falls back to an empty value.** A missing layer
        resolving to nothing is a day measured from no chats, which under-reports
        the work and reports success, so an unopenable pointer, a file that is
        not a mapping, a listed key the file omits and a key the list does not
        name are four refusals (§ 28).
        """
        if self._private_read is not None:
            return self._private_read
        listed = self.private_keys
        source = self.get(PRIVATE_SOURCE_PATH)
        values = _read_private_file(self.skills_root, source, listed)
        for key in listed:
            if key not in values:
                raise ConfigError(
                    PRIVATE_SOURCE_PATH,
                    f"names {source!r}, which carries no {key!r} -- a key "
                    f"`{PRIVATE_KEYS_PATH}` says it supplies (§ 28). The paths are "
                    "written absolutely, from the top of the configuration, and the "
                    "two halves are compared as written.",
                )
            # ⛔ And carrying the key is not answering it. A listed key is the
            # project's statement that the layer answers that path, so a null or
            # an empty value there is the layer failing to answer while looking
            # like an answer -- which is the fall-back to nothing this facet
            # exists to refuse, reached through the one gate that was asking
            # about presence instead. ⚠️ The test is `_valued`, the same one the
            # tracked half is held to, so the two halves cannot disagree about
            # what counts as an answer. A project wanting the key unanswered
            # does not list it.
            if not _valued(values[key]):
                raise ConfigError(
                    PRIVATE_SOURCE_PATH,
                    f"names {source!r}, which carries {key!r} with nothing under it "
                    f"({values[key]!r}). A key named in `{PRIVATE_KEYS_PATH}` is the "
                    "project's statement that this file answers it, so an empty "
                    "value here is a layer that did not answer (§ 28) -- and the "
                    "permissive reading is a day measured from no chats, or every "
                    "committer read as the log's owner. A key meant to be "
                    "unanswered is left off the list.",
                )
        # ⚠️ A named block is an entry of the same file, already read and held to
        # its own rules at load, so it is the one unlisted key that is not extra.
        extra = sorted(set(values) - set(listed) - set(self.private_blocks))
        if extra:
            raise ConfigError(
                PRIVATE_KEYS_PATH,
                f"does not name {extra[0]!r}, which {source!r} carries (§ 28). The "
                "list is the bound on what may be resolved privately: a key the "
                "tracked file does not name is one that could move a rule out of "
                "review, which is the reading § 28 rejects.",
            )
        self._private_read = values
        return values

    def get(self, path: str, default: Value = None) -> Value:
        if self.answering is not self:
            return self.answering.get(path, default)
        crossed = self.per_root(path)
        if crossed:
            raise ConfigError(
                path,
                f"is stated per code root here ({', '.join(crossed)}), and this "
                f"read is the project's. {len(self.views)} roots carry it -- "
                f"{', '.join(repr(k) for k in self.views)} -- so there is no one "
                "answer to give and the first of them is not it (§ 1).",
            )
        # § 28, before the tracked file is read: a listed key's value is in the
        # private layer, and what the tracked file carries for it is at most the
        # key's shape -- so reading here first is what keeps every consumer of
        # this accessor unchanged by the facet.
        if path in self.private_keys:
            return self._private_layer()[path]
        # ⛔ And a read of a *block* holding one of those keys is refused rather
        # than answered from the tracked shape alone, which is the per-root
        # refusal above arriving one axis over: a block read is idiomatic here --
        # `carriers`, `statuses`, `day_log.evidence` -- and answering one would
        # hand back every listed key under it resolved to nothing, with no stop.
        # ⚠️ The leaves are what the layer answers, so the remedy is to read
        # them, which the refusal names.
        under = [key for key in self.private_keys if key.startswith(f"{path}.")]
        if under:
            raise ConfigError(
                path,
                f"holds {', '.join(under)}, which `{PRIVATE_KEYS_PATH}` resolves from "
                f"`{PRIVATE_SOURCE_PATH}` (§ 28). A block read here would answer with "
                "the tracked file's shape, so every one of those keys would come back "
                "empty with nothing saying so. Read the keys themselves.",
            )
        return _get(self.data, path, default)

    def mirrors(self) -> list[Block]:
        """§ 2's `host.checks` as a consumer reads it -- one record per command.

        An accessor rather than a read of `self.data`, for the reason the class
        opens with: every refusal the facet carries is in the walk, and a
        consumer reaching past this would be a second reading of the one
        statement § 2 exists to be. ⚠️ `[]` here is the project's stated
        absence and not an empty answer -- what that means is `unavailable()`'s
        to say, and `host_checks.py` answers *no answer* from it rather than
        *not covered*.

        ⚠️ Read per root where § 1's collection states the checks per root, by
        the refusal `get` carries: one flat list across two repositories would
        be a single answer made of two disjoint check sets, which is the shape
        that grain exists against.
        """
        self.get("host.checks")
        return mirrored_runs(self.answering.data)

    def local_tests(self) -> Block:
        whole = self.get(FULL_SUITE_LOCALLY) is True
        before_push = self.run_checks_locally()
        if self.get("test_tiers.carrier") != "list":
            return {
                "carried": False,
                "full_suite_locally": False,
                "suites": [],
                "says": "No test tier is carried (`test_tiers.carrier: none`), so no "
                "suite here has tests a session could run.",
            }
        suites: list[Value] = [
            self._local_suite(index, entry, whole, before_push)
            for index, entry in enumerate(as_blocks(self.get("test_tiers.tiers")))
        ]
        unit = any(as_block(suite).get("tier") == "unit" for suite in suites)
        return {
            "carried": True,
            "full_suite_locally": whole,
            "suites": suites,
            "says": None if unit else "No `unit` suite is stated (`test_tiers.tiers`), so "
            "no unit test runs locally on this project's word.",
        }

    def end_to_end(self) -> Block:
        suites: list[Value] = [
            {
                "suite": index,
                "name": as_text(entry.get("workflow")) or as_text(entry.get("command"))
                or f"test_tiers.tiers[{index}]",
                "command": entry.get("command"),
                "named": entry.get("named"),
                "workflow": entry.get("workflow"),
                "needs": list(as_list(entry.get("needs"))),
                "establish": dict(as_block(entry.get("establish"))),
                "refused_on": list(as_list(entry.get("refused_on"))),
                "started": entry.get("started"),
                STARTS_COPY: entry.get(STARTS_COPY) is True,
                SMOKE_SCENARIOS: list(as_list(entry.get(SMOKE_SCENARIOS))),
            }
            for index, entry in enumerate(as_blocks(self.get("test_tiers.tiers")))
            if entry.get("tier") == END_TO_END_TIER
        ]
        return {
            "remote": self.get(REMOTE_END_TO_END) is True,
            "carried": bool(suites),
            "suites": suites,
        }

    def release_suites(self) -> Block:
        block = as_block(self.get(AT_RELEASE))
        why = block.get("no_tests")
        listed = as_blocks(block.get("full_suite"))
        out: Block = {
            "owed": self.get("release.carrier") == "list" or bool(block),
            "stated": bool(why) or bool(listed),
            "no_tests": " ".join(why.split()) if isinstance(why, str) else None,
            "suites": [], "elsewhere": [],
        }
        if not listed:
            return out
        here = {run["workflow"] for run in self.defined_runs()}
        steps = {as_text(record[STEP]): record["workflow"] for record in self.mirrors()
                 if record[STEP] is not None}
        smoke = block.get("smoke")
        tiers = as_blocks(self.get("test_tiers.tiers"))
        suites: list[Value] = []
        elsewhere: list[Value] = []
        for entry in listed:
            kind = next(iter(entry))
            value = as_text(entry[kind])
            if kind == "check":
                if value in steps:
                    suites.extend(self._released(
                        None, {"workflow": steps[value], "check": value}, False))
                else:
                    elsewhere.append(value)
                continue
            held: list[tuple[int | None, Block]] = [
                (index, tier) for index, tier in enumerate(tiers)
                if (tier.get("tier") == value if kind == "tier"
                    else isinstance(tier.get(kind), str)
                    and _normalised_command(as_text(tier[kind])) == _normalised_command(value))]
            for index, tier in held or [(None, {kind: value})]:
                workflow = tier.get("workflow")
                if workflow is not None and workflow not in here:
                    elsewhere.append(workflow)
                    continue
                found = self._released(index, tier, smoke is not None and tier.get("tier") == smoke)
                suites.extend(found)
                if not found:
                    elsewhere.append(tier.get("command"))
        out["suites"], out["elsewhere"] = suites, elsewhere
        return out

    def _released(self, index: int | None, entry: Block, smoke: bool) -> list[Value]:
        workflow, command = entry.get("workflow"), entry.get("command")
        named = as_block(entry.get("named"))
        shown = (as_text(entry.get("check")) or as_text(workflow) or as_text(command)
                 or as_text(named.get("command"))
                 or f"test_tiers.tiers[{index}]")
        out: Block = {
            "suite": index, "name": shown, "tier": entry.get("tier"), "smoke": smoke,
            "kind": RELEASE_END_TO_END if entry.get("tier") == END_TO_END_TIER
            else RELEASE_WORKFLOW if workflow else RELEASE_COMMAND,
            "workflow": workflow, "check": entry.get("check"),
            "command": command, "named": entry.get("named"),
            COMMAND_ROOT_REF: None, "runs": command, "runs_in": None, "invoke": None,
            "invalidate": None,
            "needs": list(as_list(entry.get("needs"))),
            "establish": dict(as_block(entry.get("establish"))),
            "refused_on": list(as_list(entry.get("refused_on"))),
            "started": entry.get("started"),
            STARTS_COPY: entry.get(STARTS_COPY) is True,
        }
        if not isinstance(command, str):
            return [out]
        stated = [local for local in as_blocks(self.get("checks_local"))
                  if _normalised_command(as_text(local.get("command")))
                  == _normalised_command(command)]
        found: list[Value] = []
        for local in stated:
            if local.get(COMMAND_ROOT_REF) is not None \
                    and local.get(COMMAND_ROOT_REF) not in self.command_roots():
                continue
            resolved = command_in(self.command_roots(), local.get(COMMAND_ROOT_REF), command,
                                  COMMAND_ROOT_REF)
            root = resolved[COMMAND_ROOT_REF]
            found.append({
                **out, "name": f"{shown} (in {root})" if len(stated) > 1 and root else shown,
                COMMAND_ROOT_REF: root, "runs": resolved["command"],
                "runs_in": resolved["path"], "invoke": resolved["invoke"],
                "invalidate": local.get("invalidate"),
            })
        return found

    def _local_suite(self, index: int, entry: Block, whole: bool, before_push: bool) -> Block:
        tier = as_text(entry.get("tier"))
        named = f"the {tier} suite (`test_tiers.tiers[{index}]`)"
        out: Block = {
            "suite": index, "tier": tier, "started": entry.get("started"),
            "needs": list(as_list(entry.get("needs"))), "basis": LOCAL_NOT_COVERED,
            "workflow": entry.get("workflow"),
            "runs": [], "admits": [], "key": None, "says": "", "before_push": False,
        }
        affected = as_block(entry.get(AFFECTED_KEY))
        if tier not in LOCAL_TIERS or (tier != "unit" and not affected):
            out["says"] = (
                f"{named} is not run locally: "
                + ("it states no affected-tests command." if tier in LOCAL_TIERS
                   else "it needs a deployed system.")
            )
            return out
        data = self.answering.data
        workflow = entry.get("workflow")
        if workflow is not None and workflow not in {run["workflow"] for run in defined_runs(data)}:
            out["says"] = f"{named} is another code root's: its workflow is not one of this one's."
            return out
        whole_runs, unread = self._whole_suite(entry)
        in_the_pass = before_push and workflow is not None and bool(whole_runs)
        out["before_push"] = in_the_pass
        reached: list[Value] = []
        if affected:
            command = as_text(affected.get("command"))
            resolved = command_in(command_roots(data), affected.get(COMMAND_ROOT_REF), command,
                                  COMMAND_ROOT_REF)
            reached = [{
                "command": command,
                COMMAND_ROOT_REF: resolved[COMMAND_ROOT_REF],
                "runs": resolved["command"],
                "runs_normalised": _normalised_command(as_text(resolved["command"])),
                "parts_run": [],
                "runs_in": resolved["path"],
                "invoke": resolved["invoke"],
            }]
        if in_the_pass and not reached:
            out.update({"basis": LOCAL_BEFORE_PUSH,
                        "says": f"{named} is run whole, or named as not run, by the checks "
                        f"before a push (`{RUN_CHECKS_LOCALLY}`), and not here."})
        elif whole and whole_runs and not in_the_pass:
            out.update({"basis": LOCAL_WHOLE_SETTING, "runs": whole_runs,
                        "admits": [*whole_runs, *reached],
                        "says": f"{named} runs whole: `{FULL_SUITE_LOCALLY}` is on."})
        elif reached:
            out.update({"basis": LOCAL_AFFECTED, "runs": reached, "admits": reached,
                        "says": f"{named} runs the tests this change affects."
                        + (f" `{FULL_SUITE_LOCALLY}` is on and the suite states no whole "
                           "command to run." if whole and not whole_runs else "")
                        + (" The checks before a push run it whole." if in_the_pass else "")})
        elif whole_runs:
            out.update({"basis": LOCAL_WHOLE_UNSTATED, "runs": whole_runs, "admits": whole_runs,
                        "says": f"{named} runs whole: no affected-tests command is stated "
                        f"(`test_tiers.tiers[{index}].{AFFECTED_KEY}.command`)."})
        else:
            key = f"test_tiers.tiers[{index}].{AFFECTED_KEY}.command"
            out.update({"basis": LOCAL_NO_WAY, "key": key,
                        "says": f"{named} has no way to run locally: {unread}. State `{key}`. "
                        "It is not passed."})
        return out

    def _whole_suite(self, entry: Block) -> tuple[list[Value], str]:
        data = self.answering.data
        workflow, command = entry.get("workflow"), entry.get("command")
        if isinstance(workflow, str):
            roots = command_roots(data)
            found: list[Value] = [
                {
                    "command": record["command"],
                    COMMAND_ROOT_REF: record[COMMAND_ROOT_REF],
                    "runs": record["runs"],
                    "runs_normalised": record["runs_normalised"],
                    "parts_run": record["parts_run"],
                    "runs_in": record["runs_in"],
                    "invoke": as_block(roots.get(as_text(record[COMMAND_ROOT_REF]))).get("invoke")
                    if record[COMMAND_ROOT_REF] else None,
                }
                for record in mirrored_runs(data) if record["workflow"] == workflow
            ]
            return found, f"it states no `affected`, and its workflow {workflow!r} mirrors no command"
        if isinstance(command, str):
            wanted = _normalised_command(command)
            stated = [
                local for local in as_blocks(_get(data, "checks_local"))
                if _normalised_command(as_text(local.get("command"))) == wanted
            ]
            if len(stated) > 1:
                return [], (f"it states no `affected`, and {len(stated)} `checks_local` entries "
                            f"state its command {command!r}, so which root it runs in is not "
                            "established")
            if stated:
                resolved = command_in(command_roots(data), stated[0].get(COMMAND_ROOT_REF),
                                      command, COMMAND_ROOT_REF)
                return [{
                    "command": command,
                    COMMAND_ROOT_REF: resolved[COMMAND_ROOT_REF],
                    "runs": resolved["command"],
                    "runs_normalised": _normalised_command(as_text(resolved["command"])),
                    "parts_run": [],
                    "runs_in": resolved["path"],
                    "invoke": resolved["invoke"],
                }], ""
        return [], "it states no `affected`, no `workflow` and no `command`"

    def command_roots(self) -> dict[str, Block]:
        """§ 1's command roots for this code root, or `{}` where it declares none.

        ⚠️ `{}` is the ordinary case and not an empty answer: § 1 makes the
        absence keep today's meaning, every command running at the code root.
        ⛔ Read through `get`, so a project-level read where some entry declares
        its own is refused rather than answered from the first of them.
        """
        self.get(COMMAND_ROOTS)
        return command_roots(self.answering.data)

    def command(self, command: str, root: str | None = None) -> Block:
        """One command resolved against § 1: what to run, where, and whether it is there.

        ⛔ The whole public face of the facet, and the only place a command and a
        root are joined: a role or a guard composing one itself would be the
        per-consumer reading the facet exists to delete, one key further on from
        the directory flag buried in a command string.
        """
        roots = self.command_roots()
        # ⛔ § 1's flag, applied **here** and nowhere earlier: this is a role
        # about to run a command, which is the act the flag stops. The facet's
        # own walk does not apply it, for the reason stated at `command_in`.
        stops_at_the_code_root(
            roots, runs_nothing_at_the_code_root(self.answering.data), root, COMMAND_ROOT_REF
        )
        resolved = command_in(roots, root, command, COMMAND_ROOT_REF)
        return {**self._where(resolved["path"], resolved["invoke"]), **resolved}

    def command_root(self, name: str) -> Block:
        """One of § 1's command roots as a report names it, or the lookup's own stop."""
        root = self.command_roots()
        if name not in root:
            # ⛔ The same stop a resolution gives, through the same function: a
            # second refusal written here would be a second answer to *this
            # project declares no such root*.
            command_in(root, name, COMMAND_PLACEHOLDER, COMMAND_ROOT_REF)
        return {
            COMMAND_ROOT_REF: name,
            "path": root[name].get("path"),
            "invoke": root[name].get("invoke"),
            **self._where(root[name].get("path"), root[name].get("invoke")),
        }

    def _where(self, path: Value, invoke: Value) -> Block:
        """The directory a command root resolves to, and whether it is there.

        ⛔ `reachable` is three-valued and the third value is not a `false`. A
        root stated as a `path` is a directory this reader can test; a root
        reached through an `invoke` form alone is **unestablished**: it can be a
        path inside a running container that no test here reaches and that it
        would be wrong to call absent. ⛔ A role that cannot reach such a root
        reports it against the root and never retries at the code root (§ 1).
        """
        at = (
            os.path.normpath(os.path.join(self.code_root, str(path)))
            if path is not None
            else self.code_root
        )
        return {
            "runs_at": at,
            # ⚠️ Asked now rather than read off the load, which is not a second
            # statement of the load-time arm: `check_paths` is off for a
            # configuration read as text, and a role asking this question wants
            # the answer as the tree stands.
            "reachable": None if path is None and invoke else os.path.isdir(at),
        }

    def defined_runs(self) -> list[Block]:
        """§ 2's `host.checks` as one record per entry, the run rather than the command.

        The accessor beside `mirrors()` and the same single walk behind both.
        ⚠️ **An entry mirroring nothing is here and not there**: § 2 makes the
        facet the single statement of which runs exist, so a run with no local
        counterpart is still a run -- which the check holding this facet to the
        host's own definitions has to see, and which a per-command view
        legitimately drops.
        """
        self.get("host.checks")
        return defined_runs(self.answering.data)

    def runner(self) -> Block | None:
        """§ 2's `host.runner`, or `None` where this project states none.

        The accessor beside the two above, and the facet's whole public face:
        an installer writing a workflow file reads the label, the budget and the
        supersession group from here and ⛔ **writes no literal of its own**, and
        the check holding the facet to the host's own definitions reads the same
        record. ⚠️ `None` is the project's stated absence -- the host kind's own
        default answers, and what that default is lives where the per-kind
        template does rather than on this surface.
        """
        self.get("host.runner")
        return host_runner(self.answering.data)

    def run_checks_locally(self) -> bool:
        self.get(RUN_CHECKS_LOCALLY)
        return host_run_checks_locally(self.answering.data)

    def local_environment(self) -> str | None:
        self.get(LOCAL_ENVIRONMENT)
        return host_local_environment(self.answering.data)

    def pull_request_title(self) -> Block | None:
        """§ 2's `host.pull_request_title`, or `None` where this project states none.

        The facet's whole public face, and both of its readers come through
        here: the finishing role writing a title and the step installing the
        gate that refuses one. ⚠️ `None` is the project's stated absence —
        titles here open with no reference, so there is no rule for a gate to
        enforce and none for a role to render, which is a configuration rather
        than a gap.
        """
        self.get("host.pull_request_title")
        return host_pull_request_title(self.answering.data)

    def landing_bases(self) -> list[str]:
        """§ 2's `host.landing.bases`: the branch globs a change lands on beside the
        integration branch, empty where the project lands on that branch alone."""
        self.get("host.landing.bases")
        return host_landing_bases(self.answering.data)

    def classification_for(self, labels: list[str]) -> Block:
        """§ 4.9's verdict on every label one item carries."""
        self.get(CLASSIFICATION_KEY)
        return classification_for(self.answering.data, labels)

    def release(self) -> Block | None:
        """§ 34's `release`, or `None` where no file here carries a version.

        The facet's whole public face, and the carrier beside this module is its
        one reader. ⚠️ `None` is the project's **stated** absence — nothing here
        is versioned, so there is no file to edit and no version to cut, which is
        a configuration rather than a gap and never a statement about whether
        somebody cuts a release by hand.
        """
        if self.get("release.carrier") != "list":
            return None
        return {
            "files": [dict(entry) for entry in as_blocks(self.get("release.files"))],
            "publishes_packages": self.get("release.publishes_packages"),
            "changelog_ci_owned": self.get("release.changelog_ci_owned"),
            # ⚠️ `None` where the project states no post-cut step, which is the
            # key's absent reading on the surface: a cut writes the version cut
            # and nothing after it (§ 34).
            "development": (
                dict(as_block(self.get("release.development")))
                if self.get("release.development") is not None else None
            ),
            "announce": (
                dict(as_block(self.get(RELEASE_ANNOUNCE)))
                if self.get(RELEASE_ANNOUNCE) is not None else None
            ),
        }

    def verify(self) -> Block | None:
        """§ 41's `verify`, or `None` where nothing here is judged on a target.

        The facet's whole public face, and the carrier beside this module is its
        one reader. ⚠️ `None` is the project's **stated** absence — no criterion
        of an item here is measurable on an environment, or no status maps the
        `accepted` role, so the accepting role runs nothing and is asked for no
        verdict. ⛔ Never a statement about whether anybody looks at a running
        copy by hand, which this facet reports nothing about.

        ⚠️ `identity` is handed back keyed exactly as the project wrote it. The
        keys are § 33's target names, held to that list at load, so a caller
        resolves a target by the name it already has rather than by a second
        spelling of it.
        """
        if self.get("verify.carrier") != "list":
            return None
        return {
            "identity": dict(as_block(self.get("verify.identity"))),
            "baseline": dict(as_block(self.get("verify.baseline"))),
            "breakpoints": list(as_list(self.get("verify.breakpoints"))),
            # ⚠️ `{}` where no target states an instrument, which the carrier
            # reports as no browser reading rather than as one that passed.
            "browser": dict(as_block(self.get("verify.browser"))),
        }

    @property
    def billing(self) -> Block | None:
        """§ 37's `billing`, or `None` where this project bills nobody.

        ⚠️ `None` is the project's **stated** absence — no period is assembled
        here, which is a configuration rather than a gap, and never a statement
        about whether the day is measured (§ 9's facet) or whether somebody
        invoices by hand.

        ⛔ **`rates` is handed back as the reader resolved it**, which under
        § 28's layer means a value this module read out of an untracked file. It
        is the one value on this surface that is money, and the carrier beside
        this module is its one reader: nothing here renders it, reports it or
        writes it anywhere a report goes.

        ⛔ **And its shape is held here, which is the only place it can be.**
        `_validate_billing` reads the tracked file, so for the arm § 37 actually
        recommends -- the key named in § 28's list and carried nowhere in the
        tracked file -- its shape rule is unreachable: that layer checks only
        that a listed key was answered, never with what. ⚠️ **Measured**: a flat
        rate answered as a number, a list, or a string each came out of this
        property as a bare `TypeError` or `ValueError` naming no key, which is
        the one failure this module's own promise forbids.
        """
        if self.get("billing.carrier") != "period":
            return None
        rates = self.get("billing.rates")
        if rates is not None:
            _rates_shaped(rates)
        return {
            "projects": list(as_list(self.get("billing.projects"))),
            "rates": dict(as_block(rates)),
        }

    @property
    def documents(self) -> Block | None:
        """§ 38's `documents`, or `None` where no document here is held.

        The facet's whole public face, and the carrier beside this module is its
        one reader. ⚠️ `None` is the project's **stated** absence -- no graph,
        so a reader asked what holds a document answers *nothing is stated*
        rather than *the documents are consistent*, which is the one
        mis-report this facet's absence invites.

        ⛔ **The rows come back as the configuration wrote them and are not
        normalised here.** A path rewritten on the way out is a path the project
        cannot find in its own refusal, and the three keys of a row are each
        read by a different arm of the check.
        """
        if self.get("documents.carrier") != "list":
            return None
        return {
            "files": list(as_list(self.get("documents.files"))),
            "entry_points": list(as_list(self.get("documents.entry_points"))),
            "graph": [dict(entry) for entry in as_blocks(self.get("documents.graph"))],
            "forbidden": [dict(entry) for entry in as_blocks(self.get("documents.forbidden"))],
            "quoted": [dict(entry) for entry in as_blocks(self.get("documents.quoted"))],
            # Absent is `[]`: an omitted exemption list exempts nothing.
            "exempt_targets": list(as_list(self.get("documents.exempt_targets"))),
            # Absent is `None`: the copy report is off, and no length is defaulted.
            "copied_words": self.get("documents.copied_words"),
            # ⛔ A key under `documents` that may be absent, and absence comes
            # back as `None` rather than as a block reading `held: false`: the
            # carrier reports *no diagram is held* either way, and a reader
            # handed a fabricated block could not say which the project wrote.
            "box_diagrams": (
                dict(as_block(self.get("documents.box_diagrams")))
                if self.get("documents.box_diagrams") is not None else None
            ),
            # ⛔ Absent comes back as `None`, `box_diagrams`'s reason: the
            # carrier prints the footprint and refuses nothing, and a fabricated
            # empty budget could not be told from one a project wrote.
            "budget": (
                dict(as_block(self.get("documents.budget")))
                if self.get("documents.budget") is not None else None
            ),
        }

    @property
    def spec_corpus(self) -> Block | None:
        """§ 39's `spec_corpus`, or `None` where this project keeps none.

        ⚠️ `None` is the project's **stated** absence, and it is the one absence
        on this surface whose mis-report is a *verdict*: a role that read it as
        *no contradiction was found* would be saying a corpus it never opened
        agrees with the request. § 39 states that pair and the carrier beside
        this module keeps it apart; what this property owes is the honest
        `None`.

        ⛔ **`grouping` comes back resolved to the entry's own name and the
        prefix it carries**, rather than as the word the configuration wrote: the
        read is taken at `ref_prefix` joined onto the value the item carries, so
        a caller handed the name alone would have to look the prefix up a second
        time -- and § 4.8's single form has no name to look up at all.
        """
        if self.get(SPEC_CORPUS_CARRIER) != SPEC_CORPUS_REPOSITORY:
            return None
        # ⛔ `grouping()` and not a second resolution of § 4.8's two forms: it
        # resolves the single form to one entry, stops where a project carrying
        # several is asked without a name, and stops where the name is not
        # carried -- all three of which `validate` has already refused by the
        # time any caller is handed this object, so the call here cannot raise
        # and reads one shape either way.
        named = self.get(SPEC_CORPUS_GROUPING)
        grouping = self.grouping(named if isinstance(named, str) else None)
        working = as_block(self.get(f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}"))
        return {
            "files": list(as_list(self.get(f"{SPEC_CORPUS_KEY}.files"))),
            "load_bearing": list(as_list(self.get(f"{SPEC_CORPUS_KEY}.load_bearing"))),
            "grouping": grouping["name"],
            "ref_prefix": grouping.get("ref_prefix"),
            # ⛔ The filing role first and always: § 39 has it read wherever a
            # corpus is carried, so a caller asks this list rather than knowing
            # that rule a second time.
            "readers": [FILING_READER, *as_list(working.get("roles", []))],
            "narrowed_to": list(as_list(working["files"])) if "files" in working else None,
        }

    def deploy_target(
        self, target: str, chosen: list[str] | None = None, grouping: str | None = None
    ) -> Block:
        """One § 33 target as a run would invoke it, its choices resolved.

        `chosen` is `name=value` strings, a name repeated where its choice may
        take several. ⛔ Every refusal is made here, ahead of any go: what comes
        back is the whole of what the go shows and the whole of what is run.

        `grouping` is the grouping's own value the go names, placed where the
        command states `{deploy:grouping}`. ⚠️ A command placing it with no value
        handed comes back unfilled and with `grouping_unhanded` set, so a reader
        after the tree or the choices alone is answered; ⛔ whatever runs the
        command refuses that answer (§ 33).
        """
        entries = as_blocks(self.get("deploy"))
        entry = next((one for one in entries if one.get("name") == target), None)
        if entry is None:
            raise ConfigError(
                "deploy",
                f"names no target {target!r}. It names "
                f"{', '.join(repr(one.get('name')) for one in entries) or 'none'} (§ 33).",
            )
        refusal = _not_implemented_refusal(entry)
        if refusal is not None:
            raise refusal
        grouping = _grouping_word(target, entry, grouping)
        choices = {as_text(choice["name"]): choice for choice in as_blocks(entry.get("choices"))}
        asked: dict[str, list[str]] = {}
        for stated in chosen or ():
            name, equals, value = stated.partition("=")
            if not equals:
                raise ConfigError(
                    "deploy.choices", f"was handed {stated!r}; a choice is `name=value` (§ 33)."
                )
            if name not in choices:
                raise ConfigError(
                    "deploy.choices",
                    f"names no choice {name!r} on the target {target!r}. It names "
                    f"{', '.join(repr(one) for one in choices) or 'none'} (§ 33).",
                )
            allowed = as_list(choices[name]["values"])
            if value not in allowed:
                raise ConfigError(
                    f"deploy.choices.{name}",
                    f"does not allow {value!r}. It allows "
                    f"{', '.join(repr(one) for one in allowed)} (§ 33).",
                )
            held = asked.setdefault(name, [])
            if value in held:
                raise ConfigError(
                    f"deploy.choices.{name}", f"was handed {value!r} twice (§ 33)."
                )
            if held and "joined_by" not in choices[name]:
                raise ConfigError(
                    f"deploy.choices.{name}",
                    "takes one value, its choice stating no `joined_by`, and was "
                    f"handed {held[0]!r} and {value!r} (§ 33).",
                )
            held.append(value)
        shown: list[Block] = []
        sent: dict[str, str] = {}
        for name, choice in choices.items():
            default = choice["default"]
            pool: list[Value] = [*asked.get(name, [])] or (
                default if isinstance(default, list) else [default]
            )
            taken = [value for value in as_texts(choice["values"]) if value in pool]
            sent[name] = as_text(choice.get("joined_by", "")).join(taken)
            warnings = as_block(choice.get("warnings"))
            shown.append(
                {
                    "name": name,
                    "value": sent[name],
                    "chosen": name in asked,
                    "warnings": [warnings[value] for value in taken if value in warnings],
                }
            )
        answer: Block = {
            "target": target,
            "not_live": entry["not_live"],
            # ⚠️ Not `invoke`: the command's own resolution carries a key of that
            # name for § 1's form, and the two are different facts.
            "reached_by": entry["invoke"],
            DEPLOY_CODE_ROOT: entry.get(DEPLOY_CODE_ROOT),
            "choices": [*shown],
            "grouping": grouping,
            "grouping_unhanded": False,
            # ⚠️ Empty where the entry states none, which is a stated absence the
            # carrier reading it reports rather than a list of conditions all met.
            "tree": [dict(one) for one in as_blocks(entry.get("tree"))],
        }
        if entry["invoke"] != "command":
            # ⚠️ The two halves cannot meet: a name in both is refused at the load.
            # ⛔ A choice a live data step's side places is the step's, performed
            # here, and is sent to the host as no input (§ 35).
            sided = _side_choices_of(entry)
            return {
                **answer,
                "workflow": entry["workflow"],
                "ref": entry["ref"],
                "inputs": {
                    **as_block(entry.get("inputs")),
                    **{name: value for name, value in sent.items() if name not in sided},
                },
            }
        command = as_text(entry["command"])
        if choices:
            command = _sub_words(_CHOICE_PLACED, command, sent)
        if grouping is not None:
            command = _place_grouping(command, grouping, f"deploy[{target}].command")
        elif f"{{deploy:{BATCH_GROUPING}}}" in command:
            answer["grouping_unhanded"] = True
        root = entry.get(DEPLOY_CODE_ROOT)
        view = self.root(root) if isinstance(root, str) else self.only_root
        # ⚠️ `None` where the entry states no background run, which is the
        # foreground invocation every target had before the key existed.
        background = dict(as_block(entry["background"])) if "background" in entry else None
        ref = entry.get(COMMAND_ROOT_REF)
        return {
            **answer,
            "background": background,
            **view.command(command, ref if isinstance(ref, str) else None),
        }

    def deploy_batch(
        self,
        target: str,
        chosen: list[str] | None = None,
        commit: str | None = None,
        grouping: str | None = None,
    ) -> Block:
        """One § 33 target's `batch` command, as each of its purposes runs it.

        ⛔ The choices are the run's, resolved by `deploy_target` and refused
        there, so the batch is handed exactly the values the go shows. What the
        command is handed on its input is the caller's -- the tracker's answer,
        which no reader of this file holds.
        """
        shown = self.deploy_target(target, chosen, grouping)
        entry = next(one for one in as_blocks(self.get("deploy")) if one.get("name") == target)
        answer: Block = {
            "target": target,
            "advances": entry.get("advances"),
            "requires_role": entry.get("requires_role"),
            "grouping": entry.get("grouping"),
            "excludes": dict(as_block(entry.get(EXCLUDES))),
            "choices": shown["choices"],
            "commit": commit,
        }
        stated_batch = entry.get("batch")
        if stated_batch is None:
            return {**answer, "batch": None, "purposes": []}
        batch = as_text(stated_batch)
        placed_names: list[str] = _BATCH_PLACED.findall(batch)
        placed = set(placed_names)
        if commit is not None and not _OBJECT_NAME.fullmatch(commit):
            raise ConfigError(
                "deploy.batch",
                f"was handed the commit {commit!r}, which is not an object name "
                "(§ 33): seven to sixty-four lowercase hexadecimal characters.",
            )
        if BATCH_COMMIT in placed and commit is None:
            raise ConfigError(
                "deploy.batch",
                f"places {{deploy:{BATCH_COMMIT}}} on the target {target!r}, and no "
                "commit was handed over (§ 33). The commit is the one this deploy "
                "serves, as the run established it.",
            )
        if entry.get("choices"):
            values = {
                as_text(one["name"]): as_text(one["value"]) for one in as_blocks(shown["choices"])
            }
            batch = _sub_words(_CHOICE_PLACED, batch, values)
        shown_grouping = shown["grouping"]
        batch = _place_grouping(
            batch, shown_grouping if isinstance(shown_grouping, str) else None, "deploy.batch"
        )
        root = entry.get(DEPLOY_CODE_ROOT)
        view = self.root(root) if isinstance(root, str) else self.only_root
        # ⚠️ The command root is `command`'s, which a `command` target alone may
        # state: a batch runs where the target's own act runs.
        ref = entry.get(COMMAND_ROOT_REF)
        where = ref if isinstance(ref, str) and entry.get("invoke") == "command" else None
        purposes: list[Block] = []
        for purpose in batch_purposes(entry):
            words = {BATCH_TARGET: target, BATCH_COMMIT: commit or "", BATCH_PURPOSE: purpose}
            text = _sub_words(_BATCH_PLACED, batch, words)
            purposes.append({"purpose": purpose, **view.command(text, where)})
        return {**answer, "batch": entry["batch"], "purposes": [*purposes]}

    def live_data_step(
        self, target: str, chosen: list[str] | None = None, grouping: str | None = None
    ) -> Block:
        """§ 35's block on one § 33 target, with which answer it is said out loud.

        ⛔ **Three answers and not two**, because the two absences are not the
        same fact and a caller that collapsed them would report a step it never
        looked for. `found` is the block; `target` is `None` where this project
        states no such target at all, which is a stop naming the names it does
        state; and a target that exists and carries no block is a deploy exactly
        as § 33 leaves it, which the report says rather than leaving a reader to
        read silence as a step that found nothing to do.

        ⚠️ **`reads_record` is the liveness pairing and is answered here rather
        than by whoever asks**: the forbidding gate reads a released set from live
        targets only, a store the session is the only user of being one it can
        rebuild — and a target is live unless the configuration says otherwise
        (§ 35).

        ⛔ **`chosen` is the run's § 33 choices**, `name=value` strings resolved by
        `deploy_target` and refused there, so a step whose side is a choice is
        handed back with the side this run takes in place of the placement --
        and with `side_chosen` naming each such choice, its value, whether the run
        chose it and its warnings, for the go to show (§ 35). A step stating fixed
        sides is handed back exactly as stated, and `side_chosen` is empty.

        `grouping` is the grouping value the go names, placed in each command
        `LIVE_DATA_GROUPED` lists. ⚠️ A step placing it with no value handed comes
        back unfilled, its paths under `grouping_unhanded`, so a check reading
        `record` alone is answered; ⛔ the carrier refuses to plan or run that step.
        """
        stated = [
            entry
            for entry in as_list(self.get("deploy"))
            if isinstance(entry, dict) and entry.get("name") == target
        ]
        if not stated:
            return {
                "target": None,
                "found": None,
                "steps": [],
                "reads_record": False,
                "names": [
                    entry.get("name")
                    for entry in as_list(self.get("deploy"))
                    if isinstance(entry, dict)
                ],
                "report": [
                    f"No deploy target is named {target!r} here (§ 33), so there "
                    "is no live data step to read and none is improvised."
                ],
            }
        entry = stated[0]
        block = entry.get("live_data_step")
        if not isinstance(block, (dict, list)):
            return {
                "target": dict(entry),
                "found": None,
                "steps": [],
                "reads_record": False,
                "names": [target],
                "report": [
                    f"The target {target!r} states no live data step "
                    "(`live_data_step` omitted), so reaching it writes no live "
                    "data through this procedure and the deploy is exactly what "
                    "§ 33 states. ⛔ Not a step that found nothing to do."
                ],
            }
        # ⛔ One shape for every caller, whichever the target states: a single
        # block is one step whose name is `None`, and a list is its steps in the
        # order stated -- each with the side every phase falls on, derived once
        # (§ 35).
        listed: list[Value] = block if isinstance(block, list) else [block]
        resolved = self.deploy_target(target, chosen, grouping)
        shown: Block = (
            {as_text(one["name"]): one for one in as_blocks(resolved["choices"])}
            if entry.get("choices")
            else {}
        )
        resolved_grouping = resolved["grouping"]
        steps = live_data_steps(
            listed, shown, resolved_grouping if isinstance(resolved_grouping, str) else None
        )
        return {
            "target": dict(entry),
            "found": block,
            "steps": steps,
            "listed": isinstance(block, list),
            # ⚠️ `is False` rather than `not`: a target that said nothing about
            # being live is refused at the load, so the only two readings here are
            # the two the configuration states — and a truthy read would make an
            # absent key mean *live*, which is the right answer by accident.
            "reads_record": entry.get("not_live") is False,
            "names": [target],
            "report": [],
        }

    def advance(self, target: str, readings: dict[str, str]) -> Block:
        """§ 33's verdict on whether a deploy's verification holds its advance.

        `readings` maps a check's name -- a tier's or a reading's -- to the
        outcome the role read for it. ⛔ **A required check nothing reported is
        `unread`, never passed**, and an outcome outside § 33's table is refused
        rather than read: a word this carrier did not recognise and a check that
        passed must not come out alike.

        ⚠️ What a hold withholds is the advance of the batch and never the target
        or the grouping's mark; that is § 33's rule and is said in the report
        rather than enforced here, the deploy having been made before this runs.
        """
        stated = [
            entry
            for entry in as_list(self.get("deploy"))
            if isinstance(entry, dict) and entry.get("name") == target
        ]
        if not stated:
            names = [
                entry.get("name")
                for entry in as_list(self.get("deploy"))
                if isinstance(entry, dict)
            ]
            raise ConfigError(
                "deploy",
                f"names no target {target!r} (§ 33), so there is no advance to "
                "hold or release. The targets stated are: "
                + (", ".join(repr(name) for name in names) if names else "none")
                + ".",
            )
        for name, outcome in readings.items():
            if outcome not in ADVANCE_OUTCOMES:
                raise ConfigError(
                    f"deploy[{target}].{ADVANCE_REQUIRES}",
                    f"was handed {outcome!r} for {name!r}; the outcomes § 33 "
                    f"states are {' | '.join(ADVANCE_OUTCOMES)}. An outcome this "
                    "carrier does not recognise is refused rather than read as one "
                    "it does.",
                )
        entry = stated[0]
        refusal = _not_implemented_refusal(entry)
        if refusal is not None:
            raise refusal
        named = entry.get(ADVANCE_REQUIRES)
        by_name = isinstance(named, list)
        required: list[tuple[str, str]] = []
        if isinstance(named, list):
            for check in as_blocks(named):
                (kind, value), = check.items()
                required.append((kind, as_text(value)))
        checks: list[Block] = []
        for kind, name in required:
            outcome = readings.get(name, ADVANCE_UNREPORTED)
            checks.append({
                "name": name,
                "kind": kind,
                "required": True,
                "outcome": outcome,
                "holds": outcome != ADVANCE_RELEASES,
            })
        required_names = {name for _, name in required}
        for name, outcome in readings.items():
            if name in required_names:
                continue
            checks.append({
                "name": name,
                "kind": None,
                "required": False,
                "outcome": outcome,
                # ⛔ The stated default, read only where the target names no
                # check: a target that names some has said which ones its
                # advance rests on, and the rest hold nothing.
                "holds": (not by_name) and outcome == ADVANCE_DEFAULT_HOLDS,
            })
        holding = [check["name"] for check in checks if check["holds"]]
        report: list[str] = []
        if not by_name:
            report.append(
                f"The target {target!r} names no check its advance requires "
                f"(`{ADVANCE_REQUIRES}` omitted), so § 33's default governs: a "
                f"`{ADVANCE_DEFAULT_HOLDS}` outcome holds the advance, and every "
                "other outcome is reported and holds nothing."
            )
        for check in checks:
            if check["holds"]:
                report.append(
                    f"{check['name']!r} came back `{check['outcome']}` and holds the "
                    "advance of every item in the batch -- never the target, which "
                    "is already deployed, and never the grouping's mark."
                )
            elif check["outcome"] != ADVANCE_RELEASES:
                report.append(
                    f"{check['name']!r} came back `{check['outcome']}`; it is not a "
                    "check this target's advance rests on, so it is reported and "
                    "holds nothing."
                )
        return {
            "target": target,
            "names_checks": by_name,
            "checks": [*checks],
            "held": bool(holding),
            "holding": holding,
            "report": [*report],
        }

    def after_verified(
        self,
        target: str,
        readings: dict[str, str],
        chosen: list[str] | None = None,
        commit: str | None = None,
        outcomes: dict[str, str] | None = None,
        grouping: str | None = None,
    ) -> Block:
        """§ 33's steps run once a deploy's verification is clean, in order.

        ⛔ **Clean is `advance`'s verdict and not a second reading of it**: the
        same outcomes are handed over, and a verification holding the advance
        runs no step at all. `chosen` is the run's selection, resolved and
        refused by `deploy_target` exactly as the go showed it, and `commit` the
        commit this deploy serves.

        `outcomes`, where handed, is what each performed step came back with, and
        turns the plan into the report: the first step that did not come back
        `done` is where the sequence stopped, every step after it is `not_run`,
        and ⛔ **the deploy is reported delivered whatever they say** -- what a
        step's failure leaves standing is named, and the target already serves
        the commit.
        """
        verdict = self.advance(target, readings)
        shown = self.deploy_target(target, chosen, grouping)
        entry = next(one for one in as_blocks(self.get("deploy")) if one.get("name") == target)
        steps = as_blocks(entry.get(AFTER_VERIFIED))
        if commit is not None and not _OBJECT_NAME.fullmatch(commit):
            raise ConfigError(
                f"deploy.{AFTER_VERIFIED}",
                f"was handed the commit {commit!r}, which is not an object name "
                "(§ 33): seven to sixty-four lowercase hexadecimal characters.",
            )
        for name, outcome in (outcomes or {}).items():
            if name not in {step["name"] for step in steps}:
                raise ConfigError(
                    f"deploy[{target}].{AFTER_VERIFIED}",
                    f"was handed an outcome for {name!r}, which names no step of "
                    "this target. It names "
                    + (", ".join(repr(step["name"]) for step in steps) or "none")
                    + " (§ 33).",
                )
            if outcome not in STEP_OUTCOMES:
                raise ConfigError(
                    f"deploy[{target}].{AFTER_VERIFIED}",
                    f"was handed {outcome!r} for {name!r}; the outcomes § 33 states "
                    f"are {' | '.join(STEP_OUTCOMES)}.",
                )
        clean = not verdict["held"]
        values = {
            as_text(one["name"]): as_text(one["value"]) for one in as_blocks(shown["choices"])
        }
        shown_grouping = shown["grouping"]
        grouping_value = shown_grouping if isinstance(shown_grouping, str) else None
        root = entry.get(DEPLOY_CODE_ROOT)
        view = self.root(root) if isinstance(root, str) else self.only_root
        # ⚠️ A step runs where the target's own act runs, which is `batch`'s rule.
        ref = entry.get(COMMAND_ROOT_REF)
        where = ref if isinstance(ref, str) and entry.get("invoke") == "command" else None
        resolved: list[Block] = []
        stopped_at: Value = None
        for step in steps:
            text = as_text(step["command"])
            placed_names: list[str] = _BATCH_PLACED.findall(text)
            placed = set(placed_names)
            if clean and BATCH_COMMIT in placed and commit is None:
                raise ConfigError(
                    f"deploy[{target}].{AFTER_VERIFIED}",
                    f"the step {step['name']!r} places {{deploy:{BATCH_COMMIT}}} and no "
                    "commit was handed over (§ 33). The commit is the one this "
                    "deploy serves, as the run established it.",
                )
            text = _sub_words(_CHOICE_PLACED, text, values)
            # ⚠️ Refused only where the step would run, which is the commit's rule:
            # a verification holding the advance runs none and needs no value.
            if clean:
                text = _place_grouping(
                    text, grouping_value,
                    f"deploy[{target}].{AFTER_VERIFIED}.{step['name']}",
                )
            words = {BATCH_TARGET: target, BATCH_COMMIT: commit or "",
                     BATCH_GROUPING: grouping_value or ""}
            text = _sub_words(_BATCH_PLACED, text, words)
            one: Block = {
                "name": step["name"],
                "performed_by": step["performed_by"],
                "runs": clean,
                **view.command(text, where),
            }
            if outcomes is not None:
                if not clean or stopped_at is not None:
                    one["outcome"] = STEP_NOT_RUN
                else:
                    one["outcome"] = outcomes.get(as_text(step["name"]), STEP_UNREPORTED)
                    if one["outcome"] != STEP_DONE:
                        stopped_at = step["name"]
            resolved.append(one)
        report: list[str] = []
        if not steps:
            report.append(
                f"The target {target!r} states no step after its verification "
                f"(`{AFTER_VERIFIED}` omitted), so nothing runs after it but the "
                "advance of its items."
            )
        elif not clean:
            report.append(
                f"The verification of {target!r} is not clean -- "
                + ", ".join(repr(name) for name in as_list(verdict["holding"]))
                + " held it -- so none of its "
                f"{len(steps)} step(s) after the verification runs (§ 33)."
            )
        if stopped_at is not None:
            done = [one["name"] for one in resolved if one.get("outcome") == STEP_DONE]
            failed = next(one for one in resolved if one["name"] == stopped_at)
            left = [one["name"] for one in resolved if one.get("outcome") == STEP_NOT_RUN]
            report.append(
                f"The step {stopped_at!r} came back `{failed['outcome']}`, so the "
                "sequence stopped there. The deploy stands: the target serves "
                + (f"{commit}" if commit else "what was delivered")
                + ", and it is not reported failed. Left standing: "
                + (
                    "the step(s) " + ", ".join(repr(name) for name in done) + " done"
                    if done
                    else "no step done"
                )
                + (
                    "; not run: " + ", ".join(repr(name) for name in left)
                    if left
                    else ""
                )
                + "."
            )
        return {
            "target": target,
            "clean": clean,
            "holding": verdict["holding"],
            "commit": commit,
            "choices": shown["choices"],
            "steps": [*resolved],
            "stopped_at": stopped_at,
            # ⛔ Constant and stated: no outcome of a step reaches the deploy's own
            # verdict, which was read before any step ran.
            "deploy_failed": False,
            "report": [*report],
        }

    def _report_roots(self) -> "list[tuple[str, Config]]":
        """(what to prefix a line with, the root to read it from).

        ⛔ Every arm of the report below that reads a per-root fact reads it
        through this, because an absence is the root's rather than the
        project's: a project with two code repositories whose first runs
        workflows and whose second runs none has one of each answer, and a
        single line would state whichever came first. Where there is one root
        the prefix is empty and the line is exactly the line it was before § 1
        carried a collection at all.
        """
        if len(self.views) <= 1:
            return [("", self.only_root)]
        return [(f"`{key}`: ", view) for key, view in self.views.items()]

    def _memory_report(self) -> list[str]:
        """§ 25's own report, for a project that runs the memory third.

        ⛔ **What this names is what the store's carrier leaves open, never that
        the third is unavailable.** Before § 25 the third had no store at all and
        the whole of it was reported absent; what is reported now is narrower and
        has to stay narrower, because a third reported unavailable is a third the
        role is told to skip.

        ⚠️ **The `path` arm is not reported**, by the rule the rest of this
        method follows: a store the project pinned is a store the procedure
        writes, which is a behaviour rather than an absence.
        """
        out: list[str] = []
        carrier = self.get(f"{MEMORY_KEY}.carrier")
        # ⛔ Reached only where the third runs, so this cannot be `none` without
        # the reader having refused the configuration first -- and the `none` case
        # is reported by the generic absent-carrier arm below, exactly like every
        # other facet's. A second line for it here would be the same absence
        # stated twice, free to drift from the one every other facet gets.
        if carrier == "none":
            return out
        # ⛔ Compared against the value rather than read as a boolean, and never
        # defaulted here: § 25 gives this key no default, so a configuration that
        # reaches this method has stated one of the two words.
        write_from = self.get(f"{MEMORY_KEY}.write_from")
        if carrier == "derived":
            out.append(
                "The memory store is the harness's own (`memory.carrier: "
                "derived`), so the procedure composes no path to it and resolves "
                "nothing inside it. ⛔ What that leaves open is reported rather "
                "than closed (§ 25): "
                + "; ".join(DERIVED_LEAVES_OPEN)
                + "."
            )
        if write_from == "main_tree":
            out.append(
                "The memory third runs from the shared checkout alone "
                "(`memory.write_from: main_tree`), so a save standing in a tree "
                "**refuses** that third and names the refusal rather than writing "
                "the tree's own store (§ 25)."
            )
        # ⛔ Asked of every root rather than of one, `branch_model` being a block
        # § 1 lets a named root carry: a project whose first repository cuts trees
        # and whose second does not has a key that decides something, and a line
        # read off whichever root came first would state the opposite for half of
        # it.
        if not any(
            view.get("branch_model.kind") == "worktree" for view in self.views.values()
        ):
            out.append(
                "No code root here cuts a tree per item, so `memory.write_from` "
                "decides nothing: there is no second working directory for the "
                "memory third to run from. A stated key rather than an inert one "
                "-- the branch model is the project's and may change under a "
                "configuration that already carries this (§ 25)."
            )
        return out

    def undecided(self) -> list[str]:
        """Each key the surface marks `# suggested` that this project neither states nor declines.

        ⛔ Reported and never refused here: a configuration written before a key was marked keeps
        every role running (ruling 91's division), and setup's write is what refuses one. A
        declined key is one whose block states `absent_reason` in its place.
        """
        return [path for path in sorted(self.facts["suggested"])
                if self.get(path) is None
                and self.get(declined_by(path)) is None]

    def outliving_directories(self) -> dict[str, str | None]:
        """Each directory § 40 says outlives a checkout, by key, as this project states it.

        ⛔ Only under the carrier that reads it, and `None` where the value could not be read --
        a listed key whose private layer is absent is unestablished rather than clean (§ 11).
        """
        out: dict[str, str | None] = {}
        for key, carrier, words in OUTLIVING_DIRECTORIES:
            try:
                if self.get(carrier) not in words:
                    continue
                value = self.get(key)
            except (ConfigError, OSError):
                out[key] = None
                continue
            if isinstance(value, str) and value.strip():
                out[key] = value.strip()
        return out

    def harness_derived_directories(self) -> dict[str, str]:
        """What to say about each such directory the harness derived, or that went unread.

        ⛔ Names the key and never the value, the key being one § 28 may keep out of a report.
        """
        out: dict[str, str] = {}
        for key, value in self.outliving_directories().items():
            if value is None:
                out[key] = (
                    f"`{key}` could not be read, so whether it names a directory the agent "
                    "harness derived is unestablished (§ 40)."
                )
                continue
            if not derived_by_the_harness(value):
                continue
            out[key] = (
                f"`{key}` names a directory inside the agent harness's own per-project "
                "store. That folder's name encodes the whole path of one checkout, the "
                "account included, so a moved or renamed checkout, a tree and another "
                "machine each derive a different one and the value goes stale. Write a "
                "directory that depends on neither, such as "
                f"`{offered_directory(key, None)}`"
                + ("; or, where the harness's own store is what is meant, "
                   f"`{MEMORY_KEY}.carrier: derived`" if key == f"{MEMORY_KEY}.store" else "")
                + " (§ 40)."
            )
        return out

    def unavailable(self) -> list[str]:
        """What this configuration cannot support, and why.

        A role prints this rather than failing: every entry is a stated
        decision or a legitimate absence, never a broken install.
        """
        out = []
        roots = self._report_roots()
        if not self.has_tracker:
            out.append(
                "No tracker is configured (`tracker.kind: none`). Branching, the "
                "pull request, the review and the day log do not need one. What "
                "that leaves each tracker operation doing is the port's to report, "
                "never this reader's: a capability is the adapter's fact."
            )
        # Which § 4 facets have a real absent case is the surface's
        # `# absent_reason` marker, not a triple written here: a fourth one is
        # reported the moment it is declared, and the old list would have left
        # it invisible to this report and to validation together.
        for path in sorted(self.facts.get("absent_reason", {})):
            facet = path.rpartition(".")[2]
            if path.startswith("work_item.") and self.get(f"{path}.carrier") == "none":
                reason = self.get(f"{path}.absent_reason")
                out.append(f"No {facet} is carried (`{path}.carrier: none`): "
                           f"{' '.join(str(reason).split())}")
        # ⛔ The collection form's absent entries, which the loop above cannot
        # reach: it compares the one absolute path `work_item.grouping.carrier`,
        # and the collection form's distinguishing feature is not having it. ⚠️
        # Measured reporting **nothing** for a collection whose every entry was
        # `none` — the facet absent and the report silent, which is the reading
        # § 4.8's absent case exists to prevent one level down.
        written = self.get(GROUPING_KEY)
        if isinstance(written, dict) and "carrier" not in written:
            for name in sorted(written):
                entry = written[name]
                if not isinstance(entry, dict) or entry.get("carrier") != "none":
                    continue
                reason = " ".join(str(entry.get("absent_reason")).split())
                out.append(
                    f"The grouping named {name!r} is carried by nothing "
                    f"(`{GROUPING_KEY}.{name}.carrier: none`), so no item is "
                    f"planned into it and no role reads it: {reason}"
                )
        if self.get(WINDOW_THRESHOLD) is None:
            declined = self.get(WINDOW_DECLINED)
            out.append(
                f"No window threshold is stated (`{WINDOW_THRESHOLD}`), so no hook reads how "
                "full a session's window is and nobody is told to save before it compacts (§ 11)."
                + (f" Declined (`{WINDOW_DECLINED}`): {' '.join(str(declined).split())}"
                   if declined is not None else
                   f" State it, or decline it with `{WINDOW_DECLINED}`.")
            )
        if self.get(RADIUS_MODE) is None:
            reason = self.get(declined_by(RADIUS_MODE))
            out.append(
                f"No mode is stated for a change's radius (`{RADIUS_MODE}`), so every change is "
                "planned and reviewed at the same level (§ 57)."
                + (f" Declined (`{declined_by(RADIUS_MODE)}`): {' '.join(str(reason).split())}"
                   if reason is not None else
                   f" State it, or decline it with `{declined_by(RADIUS_MODE)}`.")
            )
        if (self.get("context.artifacts.carrier") == "file"
                and self.get("context.artifacts.max_age_minutes") is None):
            out.append(
                "No artifact age is stated (`context.artifacts.max_age_minutes`), so no hook "
                "reads whether a stop leaves a landed item or work no item holds with no save, "
                "and nobody is told a save is owed when one does (§ 11)."
            )
        if self.get("context.artifacts.carrier") == "none":
            reason = self.get("context.artifacts.absent_reason")
            out.append(
                "No artifact store is carried (`context.artifacts.carrier: "
                "none`), so no save is kept in a file here: "
                f"{' '.join(str(reason).split())}"
            )
        if not self.get("statuses"):
            out.append(
                "No status is configured (`statuses: []`), so the procedure never "
                "asks the port to advance an item and reports no missing state as a fault."
            )
        # § 32, and the stated absence of a list rather than of a carrier, for the
        # reason § 20's is: the behaviour with `[]` is the behaviour before the
        # facet existed, so what the key buys is the difference between a project
        # that decided no status of its own moves backwards and one that never
        # asked.
        # ⛔ Reported as the procedure performing no reverse move, never as an
        # item that cannot step back -- a person and the tracker's own automation
        # both still can, and that is the case § 32 exists against.
        if not self.get("reversals"):
            out.append(
                "No reverse edge is ruled (`reversals: []`), so the procedure "
                "performs no backwards move and an ask for one is refused with "
                "the key named. ⛔ Not an absence of signal: the project states "
                "it, and an item can still be stepped back by a person or by the "
                "tracker's own automation, which this reports nothing about "
                "(§ 32)."
            )
        # § 33, and the stated absence of a list for the reason § 32's above is:
        # `[]` is the behaviour the procedure had before the facet existed, so
        # what the key buys is the difference between a project that deploys
        # nothing and one that never looked. ⛔ Reported as no target rather than
        # as no deploy -- a project may well deploy by hand, which this reports
        # nothing about, and that is the case the facet exists against.
        if not self.get("deploy"):
            out.append(
                "No deploy target is stated (`deploy: []`), so the deploy role "
                "stops with this key named and nothing here is deployed through "
                "the procedure. ⛔ Not an absence of signal: the project states "
                "it, and it says nothing about a deploy somebody makes by hand "
                "(§ 33)."
            )
        for entry in as_list(self.get("deploy")):
            if isinstance(entry, dict) and _not_implemented_refusal(entry):
                out.append(
                    f"The deploy target {entry.get('name')!r} is not implemented "
                    f"(`invoke: {NOT_IMPLEMENTED}`): "
                    f"{' '.join(str(entry.get(NOT_IMPLEMENTED_REASON)).split())} "
                    "Asking for it stops with that reason, and nothing is run, "
                    "batched or advanced for it (§ 33)."
                )
        if not self.get("readiness"):
            out.append("The readiness gate is empty (`readiness: []`), so there is nothing "
                       "to gate.")
        if not self.get("done"):
            out.append(
                "The done list is empty (`done: []`), so what finished means here is the "
                "merge and whatever the host already runs, and no further check "
                "is asked for. That is a stated configuration (§ 13)."
            )
        # § 15. Reported for the reason the ordering below is: a role that would
        # have asked whether a change is covered end to end learns that the
        # project decided it runs nothing end to end, rather than meeting a key
        # that is not there. ⛔ And the complement is not reported: a project that
        # *does* carry the facet has a check to run, which is a verdict rather
        # than an absence.
        if self.get("e2e_register.carrier") == "none":
            reason = self.get("e2e_register.absent_reason")
            out.append(
                "No end-to-end register is carried (`e2e_register.carrier: "
                "none`), so no case list and no register are compared and a "
                "change is held to neither: "
                f"{' '.join(str(reason).split())}"
            )
        # § 16, and reported for the reason § 15's is: a role that would have
        # asked what a tier executed learns that this project has no tier whose
        # dependency a run stands up, rather than meeting a key that is not
        # there. ⛔ And the count is never reported as a zero — absence of signal
        # is not an answer, and zero executed is the failure this facet names, so
        # reporting it for a project that declared nothing would be the one wrong
        # answer available here.
        # § 34, and reported for the reason § 15's is: a role that would have cut
        # a version learns that this project writes none, rather than meeting a
        # key that is not there. ⛔ Reported as no file carrying a version and
        # never as nothing to release -- a project may well cut a release by
        # hand, which this reports nothing about, and that is the case the facet
        # exists against.
        if self.get("release.carrier") == "none":
            reason = self.get("release.absent_reason")
            out.append(
                "No file carries a version (`release.carrier: none`), so the "
                "release role stops with this key named and nothing here is "
                "versioned through the procedure. ⛔ Not a statement about "
                "whether anybody cuts one by hand: "
                f"{' '.join(str(reason).split())}"
            )
        # § 54, and reported for the reason § 15's is: a role that would have
        # read the type check learns that the project decided to run none,
        # rather than meeting a key that is not there. ⛔ Reported as no static
        # check on the code mjolnir runs and never as code that type-checks.
        if self.get(TYPE_CHECK_CARRIER) == "none":
            reason = self.get(f"{TYPE_CHECK_KEY}.absent_reason")
            out.append(
                f"No static type check is carried (`{TYPE_CHECK_CARRIER}: none`), so "
                "the code mjolnir runs here is held to no checker and the done list "
                "carries no `type_check` check. ⛔ Not a statement that the code "
                f"type-checks (§ 54): {' '.join(str(reason).split())}"
            )
        if self.get("executed.carrier") == "none":
            reason = self.get("executed.absent_reason")
            out.append(
                "No executed count is carried (`executed.carrier: none`), so "
                "what a run executed is **unavailable** here rather than zero, "
                "and no run is held to a floor: "
                f"{' '.join(str(reason).split())}"
            )
        # § 41, and reported for the reason § 34's is: a role that would have
        # judged a deployed item learns that nothing here is judged on a target,
        # rather than meeting a key that is not there. ⛔ Reported as no judgement
        # being taken through the procedure and never as work that goes unjudged
        # -- a change here is still reviewed, and whether anybody looks at a
        # running copy by hand is something this facet says nothing about.
        if self.get("verify.carrier") == "none":
            reason = self.get("verify.absent_reason")
            out.append(
                "Nothing is judged on a deploy target (`verify.carrier: none`), "
                "so the accepting role runs nothing here and is asked for no "
                "verdict. ⛔ Not a statement about whether the work is judged at "
                "all, nor about anybody looking at a running copy by hand: "
                f"{' '.join(str(reason).split())}"
            )
        # § 37, and reported for the reason § 34's is: a role that would have
        # assembled a period learns that this project bills nobody, rather than
        # meeting a key that is not there. ⛔ Reported as no period being
        # assembled and never as no hours -- the hours may well be measured and
        # recorded here, which is a different facet, and a report conflating the
        # two would say this project has no day log.
        if self.get("billing.carrier") == "none":
            reason = self.get("billing.absent_reason")
            out.append(
                "No billing period is assembled (`billing.carrier: none`), so "
                "the billing role stops with this key named and no project's "
                "hours are read for an invoice. ⛔ Not a statement about "
                "whether the day is measured here, which is § 9's facet, nor "
                "about whether anybody invoices by hand: "
                f"{' '.join(str(reason).split())}"
            )
        # § 38, and reported for the reason § 34's is: a check that would have
        # held this project's documents learns that none is governed, rather
        # than meeting a key that is not there. ⛔ Reported as nothing being
        # stated and never as documents that agree -- there is no graph to
        # stand down from, and *the documents are consistent* is the one answer
        # an absent facet must not be read as.
        if self.get("documents.carrier") == "none":
            reason = self.get("documents.absent_reason")
            out.append(
                "No document is governed (`documents.carrier: none`), so no "
                "graph, no forbidden name and no block structure is held here, "
                "and a reader asked what holds a document answers ⛔ **nothing "
                "is stated** rather than that the documents agree: "
                f"{' '.join(str(reason).split())}"
            )
        # § 39, and reported for the reason § 38's is: the filing role learns
        # that this project keeps no corpus of its own, rather than meeting a key
        # that is not there. ⛔ Reported as *no corpus is configured* and never as
        # *no contradiction was found* -- the second is a verdict and this is the
        # absence of a subject for one, and a role printing the verdict here
        # would be claiming that a corpus nothing opened agrees with the request.
        if self.get(SPEC_CORPUS_CARRIER) == "none":
            reason = self.get(f"{SPEC_CORPUS_KEY}.absent_reason")
            out.append(
                "No specification corpus is carried (`spec_corpus.carrier: "
                "none`), so the filing role reads none and files normally, and "
                "its report says ⛔ **no corpus is configured** rather than that "
                "nothing contradicts the request: "
                f"{' '.join(str(reason).split())}"
            )
        # § 31, and reported for the reason § 15's and § 16's are: a role that
        # would have asked which tiers could not run learns that no suite here
        # can fail to run, rather than meeting a key that is not there. ⛔ And it
        # is never reported as a project with no tiers: § 31 states the list as
        # the suites that *need something*, so the absence is about what can
        # lack and says nothing about what a project covers -- reporting it as
        # coverage would be the one wrong answer available here.
        if self.get("test_tiers.carrier") == "none":
            reason = self.get("test_tiers.absent_reason")
            out.append(
                "No test tier is carried (`test_tiers.carrier: none`), so no "
                "suite here is stated as able to fail to run, nothing is asked "
                "about what a tier lacked, and ⛔ this is **not** a statement "
                "about what the project covers: "
                f"{' '.join(str(reason).split())}"
            )
        # § 25, and reported for the reason § 15's is: a role that would have
        # refreshed memory, or read it, learns that the project keeps none --
        # rather than meeting a block that is not there. ⛔ And it is reported as
        # *no store* and never as a store that is empty: a reading nobody could
        # take and a store with nothing in it license different next steps, and
        # the second is the one a later pass acts on.
        if self.get(f"{MEMORY_KEY}.carrier") == "none":
            reason = self.get(f"{MEMORY_KEY}.absent_reason")
            out.append(
                "No memory store is carried (`memory.carrier: none`), so the "
                "bookkeeping role's memory third does not run and a restoring "
                "pass has no store to check a recalled fact against: "
                f"{' '.join(str(reason).split())}"
            )
        # § 28, and reported for the reason § 15's is: a role learns that every
        # value this project states is in the tracked file, rather than meeting a
        # facet that is not there. ⛔ And the complement is not reported here: a
        # project that carries the layer has a pointer and a list, which `to_dict`
        # names beside the configuration -- an absence is what this report is for,
        # and a value's address is not an absence.
        if self.get(f"{PRIVATE_KEY}.carrier") == PRIVATE_NONE:
            reason = self.get(f"{PRIVATE_KEY}.absent_reason")
            out.append(
                f"No private layer is carried (`{PRIVATE_KEY}.carrier: "
                f"{PRIVATE_NONE}`), so every value this project states is in the "
                "tracked configuration and no key is resolved from outside the "
                f"repository: {' '.join(str(reason).split())}"
            )
        if self.get("ordering.carrier") == "none":
            reason = self.get("ordering.absent_reason")
            out.append(
                "No ordering is carried (`ordering.carrier: none`), so a role "
                "invoked with no item asks for one by number rather than "
                f"choosing: {' '.join(str(reason).split())}"
            )
        # § 40, and a different statement from the one above it rather than its
        # second half: that key says how an order is **read** and this says where
        # it is **kept**, so a project may carry one and not the other -- which is
        # the pair the shipped Trello example is written on. ⛔ Reported as a
        # record this toolkit cannot read or write, never as a project with no
        # order of work: the two read identically from here, and the project's own
        # reason is what tells them apart.
        if self.get("ordering.record.carrier") == "none":
            reason = self.get("ordering.record.absent_reason")
            out.append(
                "No ordering record is kept (`ordering.record.carrier: none`), so "
                "the closing-out role has nothing to bring the backlog and the "
                "relations into agreement with, and this project maps no such "
                f"role: {' '.join(str(reason).split())}"
            )
        # § 27, and reported for the reason § 15's is: a role that would have
        # asked who holds a role learns that the project keeps no map, rather
        # than meeting a block that is not there. ⛔ And it is reported as
        # **unestablished** and never as the identity this session
        # authenticates as -- that substitution is the whole of what § 27
        # forbids, and a reader that made it here would make it everywhere.
        if self.get(f"{PEOPLE_KEY}.carrier") == "none":
            reason = self.get(f"{PEOPLE_KEY}.absent_reason")
            out.append(
                f"No role-to-person map is carried (`{PEOPLE_KEY}.carrier: "
                "none`), so who holds a role here is **unestablished** rather "
                "than whoever is running the role, and § 5's "
                f"`{ASSIGNEE_CHECK}` cannot be configured: "
                f"{' '.join(str(reason).split())}"
            )
        # § 30, and the stated absence of a list rather than of a carrier: every
        # change goes through the loop whatever this says, so what `[]` buys is
        # the difference between a project that decided none of its changes
        # bypasses the loop and one that never asked. ⛔ Reported as no change
        # being exempt and never as an exemption a role may find for itself --
        # the permissive reading here is a commit that skipped every check the
        # loop owns, which is the whole of what the facet is written against.
        if not self.get(EXEMPT_CLASSES_PATH):
            out.append(
                f"No change is exempt from the loop (`{EXEMPT_CLASSES_PATH}: []`), "
                "so every change here is filed, gated, started, finished and "
                "reviewed. ⛔ Not an absence of signal: the project states it, and "
                "an unstated class is never an exemption a role grants itself "
                "(§ 30)."
            )
            # ⚠️ The destination reported the way § 25's `write_from` is under a
            # branch model that cuts no tree: a stated key rather than an inert
            # one, the class list being the project's and free to change under a
            # configuration that already carries this. ⛔ `borderline` is **not**
            # reported beside it: the surface marks it with a default, so it is
            # set in every configuration this reader resolves and naming it here
            # would report a project's own decision where there was none.
            if self.get(EXEMPT_DESTINATION_PATH) is not None:
                out.append(
                    f"With no exempt class, `{EXEMPT_DESTINATION_PATH}` decides "
                    "nothing: there is no change for it to route (§ 30)."
                )
        for where, root in roots:
            if not root.get("host.checks"):
                out.append(
                    f"{where}The host runs no checks (`host.checks: []`), so every "
                    "verdict is local and "
                    "`done`'s `gate_green` reads `checks_local` for its source "
                    "(§ 17). An empty check list reads as no answer, never as green."
                )
        # § 2. The runner statement's absence, reported for the reason § 15's is:
        # a role or an installer that would have asked where this project's jobs
        # run learns that the project declared the host kind's own default,
        # rather than meeting a key that is not there. ⛔ And it is reported as an
        # absence and never as a label -- the default is the host's, carried
        # nowhere on this surface, so naming one here would be this reader
        # inventing the fact the facet exists to have stated.
        for where, root in roots:
            if root.get("host.runner") is None:
                out.append(
                    f"{where}No runner is stated (`host.runner` is absent), so every "
                    "job of this project's workflows runs on the host kind's own "
                    "default, every job's budget is a run budget rather than a queue "
                    "budget, and nothing holds a workflow file to a label, a budget "
                    "or a supersession group (§ 2)."
                )
        # § 2. The title form's absence, reported for the same reason: the two
        # readers of that facet are a role that writes a title and a step that
        # installs the gate refusing one, and each of them would otherwise meet
        # a key that is not there. ⛔ Reported as the absence of a *rule* and
        # never as a permission -- a reader answering *any title is allowed*
        # would be stating a rule the project did not write.
        for where, root in roots:
            if root.get("host.pull_request_title") is None:
                out.append(
                    f"{where}No title form is stated (`host.pull_request_title` is "
                    "absent), so a pull request title here opens with no work-item "
                    "reference: the finishing role renders none, no title gate is "
                    "installed, and nothing holds a title to anything (§ 2)."
                )
        # § 23. Which thirds of the bookkeeping role this project does not run,
        # and the one third whose mechanism the surface does not carry yet. ⛔ The
        # memory arm is reported wherever the third is named, rather than the
        # third being dropped: a third that silently did not run reads exactly
        # like one that did, which is the failure direction § 11's
        # report-what-you-could-not-establish rule exists for.
        parts = as_texts(self.get("session.parts"))
        if not parts:
            out.append(
                "No bookkeeping role runs here (`session.parts: []`), so nothing "
                "brings the tracker current, refreshes memory or commits on that "
                "role's account. A stated decision rather than a partial install "
                "(§ 23)."
            )
        else:
            if MEMORY_THIRD in parts:
                out += self._memory_report()
            # The vocabulary is the surface's, read rather than listed: a fourth
            # third would otherwise be absent from this report alone.
            every = self.facts.get("lists", {}).get("session.parts", [])
            missing = [t for t in every if t not in parts]
            if missing:
                out.append(
                    "The bookkeeping role runs " + ", ".join(parts) + " here "
                    "(`session.parts`) and "
                    "not " + ", ".join(missing) + ", which is a configuration of "
                    "that role rather than a third of it going wrong (§ 23)."
                )
        # § 17, and the complement of the arm above: the two facets together are
        # every verdict there is, so an empty list here is reported for the
        # reason an empty `host.checks` is. ⛔ Where both are empty the project
        # has stated no verdict anywhere, which is reported as the two lines it
        # is rather than folded into one -- each is a separate decision, and a
        # project that acquires workflows tomorrow clears only one of them.
        if not self.get("checks_local"):
            out.append(
                "No local check is stated (`checks_local: []`), so no verdict is "
                "produced outside the host's own runs and a `local` done check "
                "has no source to read: a role reports it unanswered rather than "
                "inventing a command (§ 17)."
            )
        # § 18, and reported only where the facet above leaves it with nothing to
        # match. ⛔ The complement is not reported: a project whose host does run
        # checks has a guard that can refuse, which is a behaviour rather than an
        # absence -- and `never_guard: []` is not reported either, that being the
        # ordinary configuration rather than something a role cannot do.
        for where, root in roots:
            if not root.get("host.checks"):
                out.append(
                    f"{where}No command is guarded against a run the host has already "
                    "made (`host.checks: []`, § 18), so that guard matches nothing "
                    "here. A configuration rather than a partial install: there is no "
                    "mirrored command for a local run to duplicate."
                )
        # § 19, and the stated absence of a list rather than of a carrier: the
        # guard is installed in every project the install reaches, so what `[]`
        # buys is the difference between a project that decided no command of its
        # own spends and one that never asked. ⛔ The complement is not reported —
        # a project carrying entries has a guard that acts, which is behaviour
        # rather than an absence.
        if not self.get("spend_guard.deny"):
            out.append(
                "No command is denied as a spend (`spend_guard.deny: []`), so the "
                "spend guard is installed and refuses nothing here. ⛔ Not an "
                "absence of signal: the project states it (§ 19)."
            )
        # § 20, and the stated absence of a list rather than of a carrier: the
        # body is held to § 6 whatever this says, so what `[]` buys is the
        # difference between a project that decided no other role reads a
        # section of its bodies and one that never asked. ⛔ Reported as the
        # gate not being installed and never as a body that passed -- a run
        # asserting nothing is the shape the facet exists against.
        if not self.get("body_sections"):
            out.append(
                "No body section is required beyond § 6's (`body_sections: []`), "
                "so no body gate is installed and a body is held to the summary, "
                "the change's own plan and the closing reference alone (§ 20)."
            )
        # § 21, and the stated absence of a list rather than of a carrier, for the
        # reason § 19's is: the guard is installed in every project the install
        # reaches, so what `[]` buys is the difference between a project that
        # decided no command of its own leaves this machine and one that never
        # asked. ⛔ The complement is not reported -- a project carrying entries
        # has a guard that acts, which is behaviour rather than an absence.
        if not self.get("live_guard.session_tools"):
            out.append(
                "No command opens a session on another machine "
                "(`live_guard.session_tools: []`), so the live guard is installed "
                "and holds nothing here. ⛔ Not an absence of signal: the project "
                "states it (§ 21)."
            )
        # § 22, and two absences rather than one: the guard is installed in every
        # project the install reaches, so what each states is the difference
        # between a project that looked and one that never asked. ⛔ The
        # complement is not reported -- a project carrying entries or a limit has
        # a guard that acts, which is behaviour rather than an absence. ⛔ And
        # `never_bound: []` is not reported either, an exemption list with nothing
        # in it being the ordinary configuration rather than something a role
        # cannot do.
        if not self.get("context_guard.unbounded"):
            out.append(
                "No command produces output nothing bounds "
                "(`context_guard.unbounded: []`), so the context guard refuses and "
                "rewrites nothing here. ⛔ Not an absence of signal: the project "
                "states it (§ 22)."
            )
        if self.get("context_guard.result_limit_chars") is None:
            out.append(
                "No result is replaced by a path, a head and a tail "
                "(`context_guard.result_limit_chars` is absent), so every result "
                "reaches the window whole however long it is (§ 22)."
            )
        # § 9's own retired names. ⛔ Reported as a stated emptiness and never
        # left silent: a project whose history carries a command it no longer has
        # and states none here has every one of those turns counted as work, and
        # the symptom is a total that is quietly **high** -- the one direction the
        # deduction is otherwise built to avoid.
        if not self.get("day_log.ritual_retired"):
            out.append(
                "No retired command is carried (`day_log.ritual_retired: []`), so "
                "the bookkeeping deduction is the shared closed list alone and a "
                "command this project used to have is counted as work wherever it "
                "is still in a transcript. ⛔ Not an absence of signal: the "
                "project states it (§ 9)."
            )
        # § 9's chat source, reported the way § 3's trackerless kind is: a stated
        # decision that one stream has no implementation here. ⛔ Reported as the
        # stream being **absent** and never as a source that read nothing -- an
        # archive nobody could open and an archive with no messages in it license
        # different next steps, and the second is the one a role would act on.
        if self.get(CHAT_KIND_PATH) == NO_CHAT:
            out.append(
                f"No chat evidence is carried (`{CHAT_KIND_PATH}: {NO_CHAT}`), so "
                f"the `{CHAT_STREAM}` stream is absent here rather than empty and "
                "the day is measured from the streams that remain. What the "
                f"archive would have been read from is `{CHAT_BLOCK}.path`, which "
                "this project states no value for (§ 9)."
            )
        # § 26's own two absences, read the way § 3's are: the kind that addresses
        # nothing, and the key the configured kind cannot be addressed without.
        # ⛔ What each absence leaves the five operations doing is the port's to
        # report and never this reader's -- a capability is the adapter's fact --
        # so these name the configuration and stop there.
        destination = self.get(DESTINATION_KIND_PATH)
        if destination == NO_DESTINATION:
            out.append(
                "No destination is configured for the day log "
                f"(`{DESTINATION_KIND_PATH}: {NO_DESTINATION}`), so the role "
                "measures the day and has nowhere to record it. What that leaves "
                "each of § 26's operations doing is the port's to report."
            )
        elif destination == FILE_DESTINATION and self.get(OUT_DIR_PATH) is None:
            out.append(
                f"`{OUT_DIR_PATH}` is not set and "
                f"`{DESTINATION_KIND_PATH}` is `{FILE_DESTINATION}`, so the day "
                "log has no directory to write an entry into. § 26 states the key "
                "is not required -- a project that maps no `day_log` carrier needs "
                "no store -- so it is reported here rather than refused."
            )
        elif destination == SHEET_DESTINATION:
            # ⛔ Each absent key named, never the first one found. § 26 addresses
            # this kind by an identifier and a tab and configures its layout with
            # a mapping, so a project that stated one of the three hears about
            # the other two in the same reading rather than one per fix.
            #
            # ⛔ A key § 28's layer **answers** counts as stated, and the value is
            # not resolved to find out. That facet makes listing a key the
            # statement that the layer answers it, and a report that read the
            # value would stop on an unreadable private file while saying what
            # this configuration cannot do -- which is the one place a stop is
            # the wrong shape.
            listed = set(self.private_keys)
            for path in SHEET_KEYS:
                if path in listed or self.get(path) is not None:
                    continue
                out.append(
                    f"`{path}` is not set and `{DESTINATION_KIND_PATH}` is "
                    f"`{SHEET_DESTINATION}`, so the day log cannot address a row "
                    "of that spreadsheet. § 26 states the key is not required -- a "
                    "project that maps no `day_log` carrier needs no store -- so "
                    "it is reported here rather than refused."
                )
        # § 29's kind that addresses nothing, reported the same way. ⛔ Not read as
        # a second statement of `checks: []`, which this reader reports nowhere and
        # § 29 holds apart from it: one says the host defines no run this surface
        # states, the other that no run here can be listed, read or started.
        if self.get(RUNS_KIND_PATH) == NO_DESTINATION:
            out.append(
                f"No host run operations are configured (`{RUNS_KIND_PATH}: "
                f"{NO_DESTINATION}`), so no run here can be listed, read or "
                "started through the port: a role reports § 2's preconditions "
                "unanswered rather than green, and names what an operator must "
                "run by hand instead of dispatching. What that leaves each of "
                "§ 29's operations doing is the port's to report."
            )

        for role, status in (
            (s.get("role"), s) for s in as_blocks(self.get("statuses"))
        ):
            if status.get("writer") == "never":
                out.append(
                    f"The `{role}` status may not be written by the procedure "
                    "(`statuses` states `writer: never`):the credential acts as a person's own "
                    "account, so the move is reported instead of made."
                )
        # § 32, and the loop above is why this one exists rather than being read
        # off it: that loop answers who may write a status **going in**, and a
        # reverse edge carries its own writer, which § 32 says may legitimately
        # differ. ⛔ So a project whose forward writer is `procedure` and whose
        # reverse writer is anybody else reads, from the loop alone, as one the
        # procedure may move either way -- true going in and false coming back,
        # which is the one reading this facet must not leave a role with.
        # ⚠️ Reported for every writer that is not the procedure's and not for
        # `never` alone: unlike a status, a reverse edge has no second mechanism
        # a role could ask, so each of them is equally a move it may not make.
        for entry in as_list(self.get("reversals")):
            if not isinstance(entry, dict) or entry.get("writer") == "procedure":
                continue
            writer, to_role = entry.get("writer"), entry.get("to_role")
            out.append(
                f"The step back to `{to_role}` on `{entry.get('trigger')}` may "
                f"not be written by the procedure (`reversals` states `writer: {writer}`), "
                "whatever "
                "that status's forward writer is: the move is reported for "
                f"`{writer}` to make rather than made (§ 32)."
            )
        for path, value in sorted(self.unread.items()):
            out.append(
                f"`{path}` is stated as {value!r}, and no role on this surface acts "
                "on any value of it but its default, "
                f"{self.facts['defaults'][path]!r}: the default is what resolves, "
                "and the stated value does nothing "
                f"(§ {self.facts['unread'][path].partition('.')[0]})."
            )
        for path in self.undeclared():
            out.append(
                f"`{path}` is a key this configuration carries and the surface "
                "declares nowhere, so no role reads it and nothing here resolves "
                "it: declare it on the surface with what reads it, or take it "
                "out (§ A key the surface declares nowhere)."
            )
        return out

    def undeclared(self) -> list[str]:
        """Every key the project's file carries that the surface declares nowhere.

        ⛔ Reported in `unavailable` rather than refused, at any depth, by § A key
        the surface declares nowhere: a file written against a newer surface
        carries keys an older one does not declare. The derivation
        is the setup role's key inventory run the other way, so the two read one
        statement of what the surface declares. ⚠️ The project's own object
        answers; a view of one root carries a narrowed copy of the same file.
        """
        if self.root_key is not None:
            return []
        with open_surface(self.surface) as handle:
            surface_text = handle.read()
        return undeclared(surface_text, self.data, self.facts)

    def to_dict(self) -> Block:
        out: Block = {
            "skills_root": os.path.abspath(self.skills_root),
            "config_path": self.config_path,
            "surface_path": self.surface_path,
        }
        # § 1 has a role name the repository its configuration addresses before
        # it acts, so where there are several the report names each of them with
        # the root it belongs to. ⛔ `code_root` is emitted only where there is
        # one, rather than emitted as the first of several: a reader of this
        # output has no way to tell a single root from a silent pick, and that
        # key is the one every role's own report is written from.
        if len(self.views) == 1:
            out["code_root"] = os.path.abspath(self.only_root.code_root)
        out["code_roots"] = {
            key: {
                "code_root": os.path.abspath(view.code_root),
                "repo": view.get("host.repo"),
                # § 1's command roots, reported beside the code root they belong
                # to and never flattened across the project: the whole facet is
                # that these two senses of *root* are different, so a report
                # listing one set under no code root would state the confusion
                # the key names exist against. ⚠️ `{}` is the ordinary case.
                COMMAND_ROOTS: {
                    name: view.command_root(name) for name in view.command_roots()
                },
                CODE_ROOT_RUNS_NOTHING: runs_nothing_at_the_code_root(view.data),
            }
            for key, view in self.views.items()
        }
        out["config"] = self.data
        # § 4.8, resolved to one shape so a role reads the same thing whichever
        # form the project wrote. ⛔ Emitted keyed by name even where there is
        # one, which is what `code_roots` above does and for its reason: a reader
        # of a bare block cannot tell a project with one grouping from a pick out
        # of several, and the name is what a role states when it says what it
        # read. ⚠️ Empty under `carrier: none`, and what that *means* is in
        # `unavailable` below rather than guessed at from the emptiness.
        out["groupings"] = {
            key: dict(block) for key, block in sorted(self.groupings.items())
        }
        # § 28: each listed key is named **where it sits**, and ⛔ **never
        # valued**. A report goes somewhere this configuration does not, which is
        # § 26's rule for a store's address arriving at the values themselves --
        # so what a reader of this output learns is that the key is answered
        # elsewhere, and a role that needs the value reads it when it needs it.
        #
        # ⛔ The marker goes where the key sits because the
        # tracked file carries at most the key's shape, so a dump of it alone
        # shows a listed key as null or as an empty list -- which is the silent
        # empty value this facet exists to prevent, arriving in the report
        # instead of in the reader. A marker there cannot be read as a value
        # either: it replaces the whole of one, so a consumer that mistook it
        # would be handed a string where it expects a list.
        #
        # ⛔ **And the pointer and the list are not emitted a second time beside
        # the configuration.** The block the project wrote is already in this
        # output, so a summary of it here would be two statements of one fact in
        # one document -- free to disagree, and measured disagreeing: the summary
        # carried the reader's stripped spelling of each path while the block
        # carried the project's, so a list entry written with a trailing space
        # came back both ways in one report.
        # ⛔ A named block is masked whole, by the same rule: it reached `data`
        # from the private file, and a report goes where that file does not.
        if self.private_keys or self.private_blocks:
            shown = copy.deepcopy(self.data)
            for key in [*self.private_keys, *self.private_blocks]:
                _place_marker(shown, key, f"<private: {PRIVATE_SOURCE_PATH}>")
            out["config"] = shown
        out["unavailable"] = [
            *self.unavailable(), *self.harness_derived_directories().values()]
        # § 11: the save store resolved once, so no role expands `context.artifacts.dir` on its
        # own. `stated` says whether the path is the project's or the default.
        if _get(self.data, "context.artifacts.carrier") == "file":
            try:
                out["artifact_store"] = {"path": save_store(self),
                                         "stated": artifact_store(self) is not None}
            except ConfigError as refused:
                out["artifact_store"] = {"path": None, "stated": None}
                _must_list(out["unavailable"]).append(
                    f"No save store resolves (`{ARTIFACTS_DIR}`): {refused}")
        # § 2 → Which way history moves: the reader says what the landing method
        # admits, so the third method is stated rather than silently allowed.
        out["history"] = history_direction(_get(self.data, "host.landing.method"))
        return out

    def declared_facets(self) -> list[str]:
        """Every facet a role may ask the reader for by name (§ 7).

        The keys the surface states at the left margin of its fences, read off the
        surface and never off the project's file: a key the file carries and the
        surface declares nowhere is no facet, and a declared facet the file leaves
        out is one all the same. ⚠️ Not `facts["declared"]`'s top-level names, which
        carry the keys of list entries (`check`, `role`, `writer`) as though they
        stood at the top.
        """
        with open_surface(self.surface) as handle:
            surface_text = handle.read()
        names: set[str] = set()
        for _heading, block in _fences(surface_text):
            for line in block.splitlines():
                found = _MARGIN_KEY.match(line)
                if found:
                    names.add(found.group(1))
        return sorted(names)

    def scoped(self, asked: Sequence[str]) -> Block:
        """The report `to_dict` prints, narrowed to the facets a role reads (§ 7).

        ⛔ Narrows the output and nothing else: the configuration was resolved and
        validated whole before this runs, so a configuration refused for a facet
        outside `asked` is refused all the same. ⛔ A facet left out is named under
        `not_requested`, so a role reaching for it reads *not requested* and never a
        stated absence. An `unavailable` entry naming no declared facet is kept in
        every scope rather than dropped: one a role needed would otherwise vanish.
        """
        declared = self.declared_facets()
        unknown = [name for name in asked if name not in declared]
        if unknown:
            raise ConfigError(
                FACETS_ARGUMENT,
                "names " + ", ".join(f"`{name}`" for name in unknown)
                + ", which the surface declares as no facet. The facets are: "
                + ", ".join(declared) + " (§ 7).",
            )
        wanted = [name for at, name in enumerate(asked) if name not in asked[:at]]
        whole = self.to_dict()
        out: Block = {
            key: whole[key]
            for key in ("skills_root", "config_path", "surface_path", "code_root", "code_roots")
            if key in whole
        }
        out["facets"] = list[Value](wanted)
        shown = _must_block(whole["config"])
        out["config"] = {name: shown[name] for name in wanted if name in shown}
        if GROUPING_KEY.split(".")[0] in wanted:
            out["groupings"] = whole["groupings"]
        kept: list[Value] = []
        for entry in _must_list(whole["unavailable"]):
            named = facets_named(str(entry)) & set(declared)
            if not named or named & set(wanted):
                kept.append(entry)
        out["unavailable"] = kept
        if "host" in wanted:
            out["history"] = whole["history"]
        if "context" in wanted and "artifact_store" in whole:
            out["artifact_store"] = whole["artifact_store"]
        out[NOT_REQUESTED] = list[Value](name for name in declared if name not in wanted)
        return out


# --- validation ------------------------------------------------------------
#
# Each rule names the section of the surface it enforces. The rules are
# procedure -- the surface's own boundary rule puts them in a skill rather than
# in the configuration -- but every *value* and every *key* they test against is
# read from the surface above, so nothing here has to be edited when a
# vocabulary grows or a facet gains a key.

# ⛔ There is no table of required keys here, and there must not be one again.
# Requiredness is read off the surface's `# required` marker, exactly as a
# default is read off `# default` -- see `surface_facts`. What the table cost
# while it existed: its entries paraphrased the sections they cited, nothing
# could hold the paraphrase to the original, the judgement calls it encoded
# (`carriers` required, the day log's own directory not) were stated in no
# section, and the self-test generated its missing-key assertions from the table, so
# deleting an entry deleted the enforcement and its only assertion together --
# silently green. Adding a required key is now a marker on the surface and
# nothing here.

# Keys the surface used to declare and no longer does, each with where the fact
# lives now. A retired key is **refused**, not ignored: `roots.skills` was
# declared, written in every configuration and read by nothing, so a project
# that pointed it at a subdirectory was ignored in silence -- and a stale file
# that still carries it would be that same silence surviving the removal. The
# self-test holds each entry to the surface in both directions, so re-declaring
# one there reddens the build rather than making every configuration unreadable.
#
# ⛔ The **set** is held to the surface too, by `retired_keys` below, and that is
# a separate arm from holding each entry: without it, deleting an entry here
# deleted the refusal and its only assertion together and left the suite green --
# measured, with the reader accepting `version: 1` again. That is the defect the
# retired `REQUIRED` table demonstrated, in the one list still shaped like it.
RETIRED = [
    (
        "roots.skills",
        "the skills root is the directory the role was invoked in, which no "
        "configuration can state -- it is where this file is found. See § 1, "
        "`The skills root is where the role runs`. Delete the key",
    ),
    (
        "roots.code_is_own_repo",
        "whether a code root is a repository of its own is established at the "
        "root where a rule wants it -- `rev-parse --show-toplevel` there, with "
        "`.gitmodules` separating a submodule from an ignored nested repository "
        "-- and the two rules keyed to it are addressed to a person. No script "
        "and no role ever read the key. See § 1. Delete the key",
    ),
    (
        "version",
        "requiredness and the absent case are marked beside each key on the "
        "surface, so a configuration states its decision or is refused with the "
        "key named, and no revision is left to separate the two. See "
        "§ `The file itself`. Delete the key",
    ),
    (
        "done.run",
        "a done check carries no command. The command, what its pass proves, "
        "what defeats a cached pass, what it needs before it can run and when "
        "its verdict is the one to read are a `checks_local` entry's, and a "
        "`local` check reads that facet for its source. See § 17. Move the "
        "command to `checks_local` and delete the key",
    ),
    # § 9's three, retired together because they are one source's facets and
    # were written as three top-level keys describing a source the surface never
    # named. ⚠️ The stream's own retired name is **not** here and cannot be: it
    # was a member of `day_log.streams` rather than a key, and this list is
    # walked against the key paths a configuration carries. What refuses it is
    # the membership rule in `validate`, read off the surface's own list.
    (
        "day_log.evidence.chat_patterns",
        "the chats a day is measured from are a facet of the chat source rather "
        "than a key of their own, and the source is named by a `kind` the way a "
        "tracker is. See § 9. Move the value to `day_log.evidence.chat.patterns`",
    ),
    (
        "day_log.evidence.chat_exclude",
        "the chats left out are a facet of the chat source, for the reason its "
        "patterns are. See § 9. Move the value to `day_log.evidence.chat.exclude`",
    ),
    (
        "day_log.evidence.mixed_chats",
        "the chats carrying this project's work alongside something else are a "
        "facet of the chat source, for the reason its patterns are. See § 9. "
        "Move the value to `day_log.evidence.chat.mixed`",
    ),
    (
        "day_log.script",
        "the day log's evidence script is the plugin's, one copy, and takes every "
        "value § 9 states from configuration. The key pointed at each project's "
        "own copy, which was how the procedure came to be shared before the "
        "script was; a path stated now is a sixth copy. See § 9. Delete the key",
    ),
]

# A retired key sits at a path, and a path may cross a list: § 13's entries are
# list members, so the surface declares `done.run` once and a configuration
# writes it on whichever entry carries it. The indices come out before the
# comparison, and the refusal names the path the configuration actually carries
# -- `done[0].run` -- because that is what the person editing the file sees.
INDEX = re.compile(r"\[\d+\]")

# A facet whose carrier is `none` states why. This is the line between a
# deliberate absence and an unset value, and it is the whole reason the two can
# be told apart at all. ⛔ Which facets those are is **not** listed here either:
# it is the `# absent_reason` marker beside each `carrier` line on the surface,
# so a facet that grows a real absent case declares it once, where it is
# declared, and both this rule and `unavailable()` pick it up.

# Alternations the surface states for a *context* rather than for a key of its
# own: a status's `role` and `writer`, a readiness entry's `check` and
# `on_fail`, and the carrier any role may take. Each is enforced where that
# context occurs, below, so these are the only alternation paths this module
# names. Everything else the surface states as an alternation is enforced at
# the key that states it, derived rather than listed -- otherwise the surface's
# "the reader accepts what the alternation states and nothing else" would hold
# only as far as whoever last remembered to extend a list here. It did not:
# `day_log.round_ties`, `day_log.sections` and `work_item.estimate.unit` were
# each stated as a closed set and accepted anything.
# § 6's one conditional committing role, and the third of it that decides the
# condition. ⛔ Two names rather than a rule written out: the surface states that
# the bookkeeping role's commit is a third of that role
# ([§ 6](#what-staging-is-per-and-the-two-rules-that-hold-regardless)), and these
# are the spellings it states the role and the third under. A reader working the
# condition out of `carriers` alone would require a staging mode of a project
# whose bookkeeping role never commits.
SESSION_ROLE = "session"
COMMIT_THIRD = "commit"
# § 25's two spellings, which are the same string and are not the same fact: the
# first is the third's name inside `session.parts` and the second is the block's
# own key. ⛔ Apart on purpose, for the reason the pair above it is: a rule reading
# one of them where it means the other is the defect these constants exist
# against, and the two could legitimately diverge.
MEMORY_THIRD = "memory"
MEMORY_KEY = "memory"
# § 27's block, and the one readiness check that reads it. ⛔ Two names rather
# than one string, for the reason the pair above is two: the block's own key and
# the check's spelling in a project's gate are different facts that may
# legitimately diverge, and a rule reading one where it means the other is what
# keeping them apart is for.
PEOPLE_KEY = "people"
ASSIGNEE_CHECK = "assignee_matches_role"


# § 7: the argument a role names its facets on, and the key the scoped report
# names every other facet under, so one left out reads as not requested.
FACETS_ARGUMENT = "--facets"
NOT_REQUESTED = "not_requested"
_QUOTED_KEY = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*)")
_MARGIN_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")


def facets_named(entry: str) -> set[str]:
    """The leading name of every backticked span in an `unavailable` entry.

    ⚠️ Every name, not only facets: the caller intersects with the declared ones.
    An entry is about each facet whose key it quotes -- the empty host-checks line
    quotes `host.checks`, `done` and `checks_local`, and each of the three reads it.
    """
    return {found.group(1) for found in _QUOTED_KEY.finditer(entry)}


# § 7: the reader's flags that ask no question and print the whole report of the
# configuration, or of one root of it. A call carrying none but these is unscoped.
WHOLE_REPORT_FLAGS = frozenset({"--skills-root", "--no-check-paths", "--root", "--root-for"})
_READER_CALL = re.compile(r"python3\s+\S*scripts/config\.py[\"']?(?:\s|$)")
_FLAG = re.compile(r"(?:^|\s)(--[a-z][a-z-]*)")


def unscoped_reader_openings(plugin_root: str) -> list[str]:
    """Every shipped skill text running the configuration reader for its whole report (§ 7).

    ⛔ A role asks for the facets it reads, or asks a question; a call carrying no
    `--facets` and only `WHOLE_REPORT_FLAGS` prints the whole resolved configuration,
    or a whole root's, which is the person's view and never a role's. A command
    continued with a trailing backslash is read whole. Skill bodies and their
    references are both swept.
    """
    found: list[str] = []
    skills = os.path.join(plugin_root, "skills")
    texts: list[str] = []
    for name in sorted(os.listdir(skills)):
        texts.append(os.path.join(skills, name, SKILL_FILE))
        references = os.path.join(skills, name, "references")
        if os.path.isdir(references):
            texts += [os.path.join(references, one) for one in sorted(os.listdir(references))
                      if one.endswith(".md")]
    for text in texts:
        if not os.path.isfile(text):
            continue
        with open(text, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        for at, line in enumerate(lines):
            if not _READER_CALL.search(line):
                continue
            command, following = line, at
            while command.rstrip().endswith("\\") and following + 1 < len(lines):
                following += 1
                command = command.rstrip()[:-1] + " " + lines[following]
            call = _READER_CALL.search(command)
            if call is None:
                continue
            flags = {flag.group(1) for flag in _FLAG.finditer(command[call.end() - 1:])}
            if FACETS_ARGUMENT not in flags and flags <= WHOLE_REPORT_FLAGS:
                found.append(f"{os.path.relpath(text, plugin_root)}:{at + 1}")
    return found


def grouping_at(name: Value) -> str:
    """The path one grouping's block is stated at, which a refusal about it names.

    ⛔ One derivation for every reader: the single form is the facet's own path
    and a collection entry sits one segment below it, so a key composed by hand
    names a path the file does not hold in one of the two forms.
    """
    return GROUPING_KEY if name in (None, ONE_GROUPING) else f"{GROUPING_KEY}.{name}"


def _walked(value: Value) -> list[Value]:
    """What `for member in value or ()` walks, in order.

    Nothing for an absent or empty value, a list's items, a mapping's keys and a
    string's characters -- and a TypeError for any other scalar, which is what
    iterating one raises.
    """
    if not value:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, (dict, str)):
        return list(value)
    raise TypeError(f"'{type(value).__name__}' object is not iterable")


def _states(container: Value, key: str) -> bool:
    """`key in container`, with an absent container read as an empty mapping."""
    if container is None:
        return False
    if isinstance(container, (dict, list, str)):
        return key in container
    raise TypeError(f"argument of type '{type(container).__name__}' is not iterable")


IN_GROUPING_CHECK = "in_grouping"
GROUPING_REF_CHECK = "grouping_ref_exists"
# § 4.8's `ref_absent`: what a value whose composed branch the remote does not hold
# is cut from. `refuse` is the default and today's reading.
REF_ABSENT_KEY = "ref_absent"
REF_ABSENT_REFUSE = "refuse"
REF_ABSENT_DEFAULT = "default"
REF_ABSENT_VALUES = (REF_ABSENT_REFUSE, REF_ABSENT_DEFAULT)
# § 4.8's stated default: the facet it is read from, and the map from that
# facet's values to the grouping's.
DEFAULT_FROM_KEY = "default_from"
DEFAULT_MAP_KEY = "default_map"
# What each value of that map names: a grouping by its own value, or a position
# among the groupings the tracker holds open, counted in the tracker's order.
# ⛔ `value` is the reading where the key is absent, so a project stating nothing
# new reads its map exactly as before.
DEFAULT_BY_KEY = "default_by"
BY_VALUE, BY_POSITION = "value", "position"
DEFAULTS_BY = (BY_VALUE, BY_POSITION)
LAST_POSITION = "last"
POSITIONS = (
    "first", "second", "third", "fourth", "fifth",
    "sixth", "seventh", "eighth", "ninth", "tenth",
)

# The key an entry of either gate check names a grouping by, and the key a
# `field_present` entry names its field by. ⛔ Spelled here rather than at each
# use for the reason § 26's destination keys are: the collision rule below reads
# the second against the facet's own `field`, and a rule that spelled it twice
# could not say which half it found wrong.
GROUPING_ENTRY_KEY = "grouping"
FIELD_ENTRY_KEY = "field"
FIELD_PRESENT_CHECK = "field_present"

# § 39's facet, the carrier value that reads live, and the key that names which of
# § 4.8's groupings carries the corpus. ⛔ The grouping key is spelled off
# `GROUPING_ENTRY_KEY` rather than written again: § 39 states that it names one of
# § 4.8's own groupings, so the two spellings are one fact and a literal here
# would be free to disagree with the gate entry's.
SPEC_CORPUS_KEY = "spec_corpus"
BUILT_CHECK_KEY = "built_check"
BUILT_CHECK_POINTS_PATH = f"{BUILT_CHECK_KEY}.points"
# § 52's fit step: whether it runs at filing, and the design sources it reads.
FIT_CHECK_KEY = "fit_check"
FIT_CHECK_RUNS = f"{FIT_CHECK_KEY}.runs"
FIT_CHECK_SOURCES = f"{FIT_CHECK_KEY}.sources"
FIT_CHECK_CORPUS = f"{FIT_CHECK_KEY}.corpus"
# § 59's practices: the documents a project states them in, the record a person's
# preferences and corrections are kept in, and whether an unstated one is looked up.
PRACTICES_KEY = "practices"
PRACTICES_SOURCES = f"{PRACTICES_KEY}.sources"
PRACTICES_RECORD = f"{PRACTICES_KEY}.record"
PRACTICES_LOOKUP = f"{PRACTICES_KEY}.lookup"
# § 53's try-it facet: the not-live target a person's verification is handed
# with, the services on it, the command that stops it, and the standing steps.
TRY_IT_KEY = "try_it"
TRY_IT_TARGET = f"{TRY_IT_KEY}.target"
TRY_IT_SERVICES = f"{TRY_IT_KEY}.services"
TRY_IT_STEPS = f"{TRY_IT_KEY}.steps"
TRY_IT_ADDRESSES = f"{TRY_IT_KEY}.addresses"
TRY_IT_NONE = "none"
TRY_IT_SERVICE_KEYS = ("name", "address")
# Where `addresses` is stated a service carries its name alone: the command is the one
# source of every address, read for the tree a run is in (§ 53, #802).
TRY_IT_SERVICE_NAME_KEYS = ("name",)
# A standing step names a service's address by this form, so its command serves every tree.
TRY_IT_ADDRESS_PLACEHOLDER = re.compile(r"\{address:([^{}]+)\}")
TRY_IT_STEP_KEYS = ("name", "kind", "command", "expected")
# § 58's batch QA facet: whether a person is asked to QA landed work as a batch,
# where landings are counted from, and what closes one.
QA_BATCH_KEY = "qa_batch"
QA_BATCH_ASKED = f"{QA_BATCH_KEY}.asked"
QA_BATCH_SINCE = f"{QA_BATCH_KEY}.since"
QA_BATCH_ALONE = f"{QA_BATCH_KEY}.closes_alone"
QA_BATCH_ALONE_LABELS = f"{QA_BATCH_ALONE}.labels"
QA_BATCH_ALONE_LINES = f"{QA_BATCH_ALONE}.changed_lines"
QA_BATCH_BOUND = f"{QA_BATCH_KEY}.bound"
QA_BATCH_BOUND_ITEMS = f"{QA_BATCH_BOUND}.items"
QA_BATCH_BOUND_LINES = f"{QA_BATCH_BOUND}.changed_lines"
QA_BATCH_NEVER = "never"
QA_BATCH_ON_CLOSE = "on_close"
# § 5's open questions, and the one readiness check whose label is the mark the
# filing role sets under `file_marked`.
OPEN_QUESTIONS_KEY = "open_questions"
OPEN_QUESTIONS_MARKED = "file_marked"
OPEN_QUESTIONS_SECTION = "section"
MARK_CHECK = "label_absent"
# § 5's `yields` on a label entry: `never`, the label stopping the item whatever
# else is takeable, or once the item's grouping is exhausted. ⛔ A yielding
# label is never the mark: an item held for questions nobody answered is held
# however its grouping stands, so the mark is read off the entries that never
# yield.
YIELDS_KEY = "yields"
YIELDS_NEVER = "never"
# § 5's `clears_at` on the blocker entry: the status role a blocker clears at,
# `terminal` where unset.
BLOCKERS_CHECK = "no_open_blockers"
CLEARS_AT_KEY = "clears_at"
TERMINAL_ROLE = "terminal"
YIELDS_EXHAUSTED = "grouping_exhausted"
SPEC_CORPUS_CARRIER = f"{SPEC_CORPUS_KEY}.carrier"
SPEC_CORPUS_REPOSITORY = "repository"
SPEC_CORPUS_GROUPING = f"{SPEC_CORPUS_KEY}.{GROUPING_ENTRY_KEY}"
WHILE_WORKING = "while_working"
FILING_READER = "file"
WORKING_READERS = ("start", "implement")

# § 40's role key in `carriers`. ⛔ The only role key this module names, and it is
# named because this is the one role whose whole subject is a facet the reader
# resolves -- every other role's key is the project's to write and nothing here
# compares one. ⚠️ The facet's own paths are written out where they are read, the
# way every other block's are in this module: a constant for one of them and
# literals for the rest would be the mixed spelling a constant exists against.
CLOSE_OUT_ROLE = "close_out"

# § 4.2's classed form: the key several writers of one status are stated under,
# and the class that covers what no other entry does.
STATUS_WRITERS = "writers"
CLASS_REST = "rest"
CLASS_EMPTY = "empty"
# The writers that act on a change: none of them acts on an item answered with
# no change, so none may hold the `empty` class (§ 4 → An item answered with no
# change).
CHANGE_WRITERS = ("automation", "deploy", "sweep")

# § 4.2's workflow per item type: the key under `work_item.type` a type's own list of statuses
# is stated under, in place of `statuses` for an item of that type.
STATUSES_BY_TYPE = "statuses_by_type"

# § 30's block and the three keys under it. ⛔ The two facets a class is built out
# of are named here because a class entry's keys are **not** walked off the
# surface: `_walk_keys` reads a key line, and an entry's first key sits behind a
# `- ` that the walk cannot see. So the rules below are hand-written, as every
# other entry-shaped block's are, and these are the spellings they read.
LOOP_EXEMPT_KEY = "loop_exempt"
EXEMPT_CLASSES_PATH = f"{LOOP_EXEMPT_KEY}.classes"
EXEMPT_KINDS_PATH = f"{EXEMPT_CLASSES_PATH}.kinds"
BORDERLINE_PATH = f"{LOOP_EXEMPT_KEY}.borderline"
EXEMPT_DESTINATION_PATH = f"{LOOP_EXEMPT_KEY}.destination"
# The `borderline` member a rule turns on, which is the part the alternation
# beside it cannot state: under this value the question reaches a person, and
# under the other one the session answers it. ⛔ One sentinel and not two -- the
# other arm is *whatever is not this*, so a second constant would be a second
# place for the pair to disagree about which is which.
BORDERLINE_ASKS = "ask"
# ⛔ The glob form § 30 refuses, matched as a substring of a stated glob. The
# rule is that `*` already crosses a directory separator here, so this form means
# nothing different and reads as a second rule -- which is a refusal rather than
# a silent narrowing, the direction a reader cannot report on.
CROSSING_GLOB = "**"
# The three outcomes `exempt_for` answers with. ⛔ Three and not two: a class
# whose `kinds` the changed paths do not settle is **unanswered** until somebody
# answers it, and folding that into either verdict is the permissive reading in
# one direction and a refused commit in the other (§ 11, § 30).
#
# ⚠️ `ASK` and `BORDERLINE_ASKS` above are the same string and are not the same
# fact -- the pattern `MEMORY_THIRD` and `MEMORY_KEY` already have: one is a
# verdict this reader returns and the other a value a project writes, and they
# could legitimately diverge.
EXEMPT = "exempt"
THROUGH_THE_LOOP = "through_the_loop"
ASK = "ask"

# § 6's branch rules: what a commit may contain, by the branch it lands on. ⚠️
# Hand-checked for the reason § 30's classes are: an entry's first key sits behind
# a `- ` the walk cannot see.
BRANCH_RULES_PATH = "commit.branch_rules"
BRANCH_RULE_KEYS = ("branches", "paths", "otherwise", "push")
OTHERWISE_PATH = f"{BRANCH_RULES_PATH}.otherwise"
PUSH_PATH = f"{BRANCH_RULES_PATH}.push"
# The `otherwise` members the reader acts on. ⛔ The vocabulary itself is the
# surface's: these name the members whose meaning the code carries.
OTHERWISE_STOPS = "stop"
OTHERWISE_LEAVES = "leave_out"
OTHERWISE_KEEPS = "commit_local"
# The `push` member that pushes nothing; the other is today's push.
PUSH_NEVER = "never"
# The five answers `commit_rule_for` gives. `unruled` is a stated absence and
# not an admission: no rule matched, so the commit is today's.
UNRULED = "unruled"
ADMITTED = "admitted"
STOPPED = "stop"
LEFT_OUT = "leave_out"
KEPT_LOCAL = "commit_local"
# The flag a committing role asks before its commit, and which the suite looks for
# in every committing carrier.
COMMIT_RULE_FLAG = "--commit-rule-for"

# What `memory.carrier: derived` leaves open -- ⛔ **one list and not two**. This
# reader reports it in `unavailable()` and § 25's own carrier hands it back to a
# role, so a copy in either is a copy allowed to price the carrier differently:
# which is measurably what happened, both reports and the surface itself naming
# two while the carrier already left three open. ⛔ The remedy for a restated
# enumeration is to delete the copy and never to synchronise it, so the save
# carrier reads this rather than carrying its own. Found by review on the change
# that added the third.
#
# ⛔ **No count is written here or in either report.** A number beside a list is
# the restatement one level in, wrong by the next entry and green.
#
# ⚠️ Each entry is a fragment: the two readers that join them supply the
# punctuation and the citation, this list carrying the fact alone.
DERIVED_LEAVES_OPEN = [
    "the index two sessions contend on cannot be appended under a lock, the "
    "store's own directory being what this carrier must not guess at -- so "
    "concurrent entries can lose each other",
    "a checkout that is moved or renamed derives a different store and orphans "
    "the old one, with nothing said",
    "the write-time admission is unreachable, there being no store for the "
    "procedure to place a fact into -- so an entry a store in this state holds "
    "went through no admission, and a reading expects neither a provenance nor a "
    "premise while reporting per entry what each one actually states",
]

CONTEXTUAL = {
    "role",
    "writer",
    "check",
    "on_fail",
    "carriers.day_log",
    # § 13's two, written under the key they belong to rather than bare. That is
    # not decoration: a second `check` alternation would have been read as the
    # same context as § 5's and lost -- the first statement of a path wins -- so
    # the done library would have been enforced as the readiness one.
    "done.check",
    "done.answered_by",
}


# § 13 binds every check but one to an answerer and leaves `checklist_ticked`
# to the project. Spelled out here for the same reason the sentinels above are,
# and held to the surface by the same loop: which member of a set a rule turns on
# is the part an alternation cannot state. A check the surface adds without a
# binding simply does not appear here and is the project's to answer either way.
BOUND_ANSWERERS = {
    "gate_green": "procedure",
    "local": "procedure",
    "type_check": "procedure",
    "performance": "procedure",
    "human_verification": "human",
    "merged": "procedure",
}


def _normalised_command(command: str) -> str:
    """A command as written, with its runs of whitespace normalised.

    The whole of the normalisation, deliberately: § 13 states that the
    comparison is otherwise the command as both sides wrote it, so a project
    writing one command two genuinely different ways has two commands here.
    That errs towards accepting a duplicate rather than towards refusing a
    legitimate check, which is the direction a refusal has to err in.

    ⚠️ Whitespace is the one thing collapsed rather than merely trimmed, and the
    first form of this said *surrounding* whitespace while doing more: a command
    spelled with two spaces between its words is the same command to any shell,
    so treating it as a second one would refuse a duplicate the rule means to
    catch. § 13 says the same, having been corrected with this.
    """
    return " ".join(command.split())


# §§ 15 and 16's stated absences against § 2's own list: the carrier each facet's
# check is run by, and the flag that turns one into an assertion of itself.
# ⛔ Named here rather than read off the surface, because the rule those sections
# state is about what an entry's command *answers about* -- and what a reader can
# decide that for is an invocation of the carrier shipped beside it. An adopter's
# own command making the same judgement is the residue § 15 states rather than
# closes. ⚠️ The suite holds each of these names to a file that is there: a
# rename with this map left behind matches nothing and reports green.
ABSENT_FACET_CARRIERS = {
    "e2e_register": "check_e2e_register.py",
    "executed": "executed.py",
}
ASSERTS_ITSELF = "--self-test"

# The directory the carriers above sit in, read off this module rather than
# written down: it is the second half of what `_carrier_calls` matches, and a
# literal here would be a second statement of this repository's own layout.
CARRIER_DIR = os.path.basename(os.path.dirname(os.path.abspath(__file__)))


# What separates one command from another inside a `mirrors` string, and the
# quotation marks a path may be wrapped in. ⛔ Both are the review's measurement
# rather than a grammar: held on a plain whitespace split, `executed.py;`,
# `executed.py>out.txt`, `(executed.py)`, `"a-root/executed.py"` and
# `sh -c '…executed.py'` each ran the plain carrier and loaded clean, the
# punctuation leaving no word that ends in the file name.
SHELL_BREAKS = ";|&<>()"
SHELL_QUOTES = "\"'"


def _segments(command: str) -> list[list[str]]:
    """The command's words, grouped into the separate commands a shell runs.

    ⛔ Grouped rather than flattened, because the exemption is about the
    invocation that names the carrier and not about the string: measured by
    review, `echo --self-test && python3 …/executed.py` exempted an entry
    running the plain carrier, the flag having been read out of a command that
    was not the carrier's.
    """
    spaced = command
    for mark in SHELL_BREAKS:
        spaced = spaced.replace(mark, f" {mark} ")
    out: list[list[str]] = []
    current: list[str] = []
    for word in spaced.split():
        if set(word) <= set(SHELL_BREAKS):
            if current:
                out.append(current)
            current = []
            continue
        current.append(word.strip(SHELL_QUOTES))
    if current:
        out.append(current)
    return out


def _asserts_itself(word: str) -> bool:
    """Whether a word is the asserting flag, in any spelling that runs it.

    ⛔ A prefix and not an equality, because the carriers parse their arguments
    with one that accepts any prefix: measured by review, `--self` runs the
    assertion suite and an equality test refused the entry that wrote it -- a
    load-time refusal of the one pairing §§ 15 and 16 permit, which stops every
    role in that project. ⚠️ A prefix too short for that parser to resolve is
    exempted here and is a red check on the host, the command erroring out; of
    the two directions that is the self-correcting one, and a false refusal is
    not.
    """
    return word.startswith("--") and len(word) > 2 and ASSERTS_ITSELF.startswith(word)


def _carrier_calls(command: str, script: str) -> list[list[str]]:
    """Every command inside this string that runs the carrier named by `script`.

    Recognised by the carrier's **own directory and file name**, so where the
    plugin is installed does not decide the answer while a file that merely
    shares the name is not reached. ⛔ Measured by review: matched on the file
    name alone, an adopter's own `tools/executed.py` was refused at load time on
    a message saying it answers about a subject it has nothing to do with. A word
    carrying no directory at all is matched on the name, that being the one
    spelling which cannot say which file it means -- fail-closed, since § 2's
    rule for these facets is that absence of signal is not an answer. ⚠️ And
    `-m <module>` is read as naming it too, the same file reached without its
    suffix.

    ⚠️ Compared without case, which is fail-closed on a filesystem that keeps it
    -- a project whose own `<dir>/EXECUTED.PY` is a genuinely different file is
    refused there and reads the command back in the refusal.

    ⚠️ What stays open is stated rather than closed: this carrier vendored under
    a different file name is not reached, a command naming the path without
    running it is, and the asserting flag written as another option's *value*
    exempts the call -- no reading of a command string can resolve that last one
    without the carrier's own argument grammar, which is not this reader's to
    hold.
    """
    name = script.lower()
    want = (CARRIER_DIR + "/" + script).lower()
    stem = name[:-3] if name.endswith(".py") else name
    found: list[list[str]] = []
    for words in _segments(command):
        lowered = [word.lower() for word in words]
        by_path = any(
            word == name or word == want or word.endswith("/" + want)
            for word in lowered
        )
        by_module = any(
            word == "-m"
            and index + 1 < len(lowered)
            and lowered[index + 1].rsplit("/", 1)[-1] == stem
            for index, word in enumerate(lowered)
        )
        if by_path or by_module:
            found.append(words)
    return found


# § 31's derivation, as the one thing an alternation cannot state: which need a
# tier's own name obliges it to carry. Spelled out here for the reason
# `BOUND_ANSWERERS` above is -- the surface states the four names and the five
# needs, and *which name obliges which need* is the cross-product it draws in
# prose and a table. ⛔ `unit` is in the map with an empty obligation rather than
# left out, because its rule is the opposite one: it may carry no need at all,
# and an absence here would read as a tier with nothing to hold.
#
# ⚠️ `acceptance` carries `deploy` and not `material` or `money`: a person
# looking at a deployed system is the whole of the row, and anything further is
# that project's own and legitimately stated beside it.
TIER_OBLIGATIONS = {
    "unit": (),
    "integration": ("dependency",),
    "end_to_end": ("deploy",),
    "acceptance": ("deploy",),
}

# The one tier § 31 answers through § 13 rather than through a run, and the keys
# that are therefore refused on it: what starts a person looking is that
# section's record, and a machine verdict read for a person-judged tier is the
# failure § 13 calls **indistinguishable from success** -- a check only a person
# can answer, answered by reasoning about it. ⚠️ Not that section's *check
# somebody turns off*, which names the opposite mistake, a machine reading handed
# to a person; the inverted citation was written here first and corrected by
# review after it had reached the surface, the docs and two examples.
# ⛔ Stated here rather than derived from the table above, because what makes this
# tier different is its *answerer*, which is § 13's own and not a need this facet
# states.
PERSON_JUDGED_TIER = "acceptance"
PERSON_JUDGED_REFUSES = ("started", "workflow", "command")

# The keys an entry of § 31's list may carry. ⛔ A list of its own rather than a
# derivation, for the reason a member of a list sits at no path a marker can
# reach (§ 17): there is nothing on the surface for this to be read off, so an
# unknown key would otherwise load clean and state a rule nothing performs --
# which is the defect every marker on that surface exists to remove.
TIER_ENTRY_KEYS = {
    "tier",
    "needs",
    "stood_up_by",
    "started",
    "selects",
    "selection_held_by",
    "refused_on",
    "workflow",
    "command",
    "establish",
    "named",
    "affected",
    "starts_copy",
    "smoke_scenarios",
}

AFFECTED_KEY = "affected"
TIER_AFFECTED_KEYS = ("command", "command_root")

LOCAL_TIERS = ("unit", "integration")

FULL_SUITE_LOCALLY = "test_tiers.full_suite_locally"
REMOTE_END_TO_END = "test_tiers.remote_end_to_end"
AT_RELEASE = "test_tiers.at_release"
FULL_SUITE = f"{AT_RELEASE}.full_suite"
NO_TESTS = f"{AT_RELEASE}.no_tests"
RELEASE_COMMAND = "command"
RELEASE_WORKFLOW = "workflow"
RELEASE_END_TO_END = "end_to_end"
END_TO_END_TIER = "end_to_end"
STARTS_COPY = "starts_copy"
SMOKE_SCENARIOS = "smoke_scenarios"

LOCAL_AFFECTED = "affected"
LOCAL_WHOLE_UNSTATED = "whole: none stated"
LOCAL_WHOLE_SETTING = "whole: setting"
LOCAL_BEFORE_PUSH = "the checks before a push"
LOCAL_NO_WAY = "no way"
LOCAL_NOT_COVERED = "not covered"

# The keys of a suite's `named` (§ 55): the files its cases live in, and the
# command that runs exactly the node ids it is handed. Both are required where
# the key is written, since either alone runs nothing an item could name.
TIER_NAMED_KEYS = ("cases", "command")

# The one need § 31 establishes by reading rather than by a preflight: the
# commit a target serves, read through § 41's `identity`, compared with the
# change's head. Every other need an `establish` entry names is a command whose
# exit status answers.
ESTABLISHED_BY_IDENTITY = "deploy"


def _tier_text(entry: Block, key: str, where: str, what: str, required: bool) -> str | None:
    """One of § 31's prose-required strings, or a refusal naming what it is for.

    ⛔ Required-ness here is prose on the surface rather than a marker, which is
    § 17's reason beside `command` and `proves`: a marker names a key at a path,
    and these sit inside a list member. So the reader carries it, and the
    refusal cites the section instead of the marker.
    """
    if key not in entry:
        if required:
            raise ConfigError(f"{where}.{key}", f"required (§ 31): {what}")
        return None
    value = entry[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(
            f"{where}.{key}",
            f"is {value!r}, which states nothing (§ 31): {what} A key written "
            "blank satisfies a presence test and answers the question it was "
            "written for with nothing.",
        )
    return value


def _validate_establish(
    data: Block, entry: Block, where: str, tier: str, needs: list[Value]
) -> None:
    """§ 31's `establish`: how each of a suite's needs is established before it starts.

    ⛔ Every arm refuses a statement nothing could perform, which is the shape
    this key exists to remove: a need written as a word with no way to read it
    is reported unestablished whatever the project meant, so a way written
    against a target no command reads, or against a need the suite does not
    state, is that word again under a different key.

    ⚠️ A need with no entry here is not refused. It is reported unestablished
    when the suite comes to be launched, which is § 31's rule for a need nobody
    states a way to establish.
    """
    if "establish" not in entry:
        return
    at = f"{where}.establish"
    ways = entry["establish"]
    if not isinstance(ways, dict) or not ways:
        raise ConfigError(
            at,
            f"is {ways!r}; § 31 states it as a mapping from one of this suite's "
            "own needs to how it is established, and a non-empty one: a key "
            "written with nothing under it satisfies a presence test and "
            "establishes nothing.",
        )
    if tier == PERSON_JUDGED_TIER:
        raise ConfigError(
            at,
            f"is written on an `{PERSON_JUDGED_TIER}` suite (§ 31). Nothing launches "
            "that tier, its answerer being a person by the derivation, so a need "
            "established for a launch nobody makes is a reading nothing reads.",
        )
    stated_targets = {
        target_name
        for target in _walked(_get(data, "deploy"))
        if isinstance(target, dict) and isinstance(target_name := target.get("name"), str)
    }
    identity = _get(data, "verify.identity") if _get(data, "verify.carrier") == "list" else None
    identified = set(identity) if isinstance(identity, dict) else set()
    for need, way in ways.items():
        key = f"{at}.{need}"
        if need not in needs:
            raise ConfigError(
                key,
                f"names a need this suite does not state; its `needs` are "
                f"{needs!r} (§ 31). A way to establish something the suite does "
                "not lack is run before every launch and decides nothing.",
            )
        if not isinstance(way, str) or not way.strip():
            raise ConfigError(
                key,
                f"is {way!r}, which states nothing (§ 31). "
                + (
                    "`deploy` names the target whose `verify.identity` command "
                    "prints the commit it serves."
                    if need == ESTABLISHED_BY_IDENTITY
                    else "Every need but `deploy` names a preflight command whose "
                    "exit status answers."
                ),
            )
        if need != ESTABLISHED_BY_IDENTITY:
            continue
        if way not in stated_targets:
            raise ConfigError(
                key,
                f"is {way!r}, which no `deploy` entry names (§ 33). The project "
                f"states {', '.join(repr(n) for n in sorted(stated_targets)) or 'no target'}; "
                "a deploy established against a word nothing deploys to is "
                "established against nothing.",
            )
        if way not in identified:
            raise ConfigError(
                key,
                f"is {way!r}, and `verify.identity` states no command for that "
                f"target (§ 41){'' if identity is not None else ' -- the project judges nothing on a target, `verify.carrier` being `none`'}. "
                "The deploy need is established by comparing the commit that "
                "command prints with the change's head, so a target with no such "
                "command is one no comparison can be taken against.",
            )
        if way in as_list(entry.get("refused_on")):
            raise ConfigError(
                key,
                f"is {way!r}, a target this same suite is refused on (§ 31). A "
                "suite never run against a target cannot have its deploy "
                "established there: one of the two keys is wrong.",
            )


def _validate_starts_copy(entry: Block, where: str, tier: str) -> None:
    if STARTS_COPY not in entry:
        return
    key = f"{where}.{STARTS_COPY}"
    stated = entry[STARTS_COPY]
    if not isinstance(stated, bool):
        raise ConfigError(key, f"is {stated!r}; § 31 states it as true or false.")
    if tier != END_TO_END_TIER:
        raise ConfigError(
            key,
            f"is written on a suite of the `{tier}` tier (§ 31). It says that an "
            "end-to-end suite's own command starts the running system, and no other "
            "tier is run against one before its change is opened.",
        )
    if stated and "command" not in entry and "named" not in entry:
        raise ConfigError(
            key,
            "is `true` on a suite stating neither `command` nor `named` (§ 31), so "
            "there is no command of its own that could start the system. State one, or "
            "drop the key.",
        )


def _validate_smoke_scenarios(entry: Block, where: str, tier: str) -> None:
    if SMOKE_SCENARIOS not in entry:
        return
    key = f"{where}.{SMOKE_SCENARIOS}"
    stated = entry[SMOKE_SCENARIOS]
    if tier != END_TO_END_TIER:
        raise ConfigError(
            key,
            f"is written on a suite of the `{tier}` tier (§ 31). It names the end-to-end "
            "scenarios a change of a medium radius runs, and no other tier has one.",
        )
    if not isinstance(stated, list) or not stated:
        raise ConfigError(
            key,
            f"is {stated!r}; § 31 states it as a list of scenarios, each a file or "
            "`<file>::<id>`. Leave the key out where the suite has no smoke set.",
        )
    cases = as_block(entry.get("named")).get("cases")
    seen: set[str] = set()
    for index, scenario in enumerate(stated):
        at = f"{key}[{index}]"
        if not isinstance(scenario, str) or not scenario.strip():
            raise ConfigError(at, f"is {scenario!r}, which names no scenario (§ 31).")
        path, marked, inside = scenario.partition("::")
        if path != os.path.normpath(path) or os.path.isabs(path) \
                or path.split("/")[0] == os.pardir or (marked and not inside.strip()):
            raise ConfigError(
                at,
                f"is {scenario!r}; § 31 states it as a file by its path from the repository's "
                "top, or `<file>::<id>`.",
            )
        if scenario in seen:
            raise ConfigError(at, f"is {scenario!r}, which the list names already (§ 31).")
        seen.add(scenario)
        if isinstance(cases, str) and not fnmatch.fnmatch(path, cases):
            raise ConfigError(
                at,
                f"is {scenario!r}, which `named.cases`, {cases!r}, does not match (§ 31), so "
                "this suite would not be the one that runs it.",
            )


def _validate_named(entry: Block, where: str, tier: str) -> None:
    """§ 55's `named`: how a suite runs exactly the tests an item names.

    ⛔ Every arm refuses a statement nothing could perform. A glob alone holds
    a test nothing can run, a command alone runs tests no file list can be
    held against, and either written blank answers the question it was written
    for with nothing.
    """
    if "named" not in entry:
        return
    at = f"{where}.named"
    named = entry["named"]
    if tier == PERSON_JUDGED_TIER:
        raise ConfigError(
            at,
            f"is written on an `{PERSON_JUDGED_TIER}` suite (§ 55). That tier is "
            "answered by a person and launched by nothing, so a test an item "
            "names in it has no run to be read by.",
        )
    if not isinstance(named, dict):
        raise ConfigError(
            at,
            f"is {named!r}; § 55 states it as a mapping of `cases`, the glob the "
            "suite's case files match, and `command`, which runs the node ids "
            "handed to it and prints § 16's report.",
        )
    unknown = sorted(set(named) - set(TIER_NAMED_KEYS))
    if unknown:
        raise ConfigError(
            at,
            f"carries {unknown}, which § 55 does not state; its keys are "
            f"{', '.join(TIER_NAMED_KEYS)}. A key nothing reads states a rule "
            "nothing performs.",
        )
    for key in TIER_NAMED_KEYS:
        value = named.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{at}.{key}",
                f"is {value!r}, which states nothing (§ 55): "
                + (
                    "it is the glob, read from the repository's top, that a "
                    "file this suite's cases live in matches."
                    if key == "cases"
                    else "it is the command that runs exactly the node ids "
                    "appended to it and prints § 16's report."
                ),
            )


def _validate_affected(data: Block, entry: Block, where: str, tier: str) -> None:
    if AFFECTED_KEY not in entry:
        return
    at = f"{where}.{AFFECTED_KEY}"
    affected = entry[AFFECTED_KEY]
    if tier not in LOCAL_TIERS:
        raise ConfigError(
            at,
            f"is written on a suite of the `{tier}` tier (§ 31). A session runs "
            f"only a {' or an '.join(f'`{name}`' for name in LOCAL_TIERS)} suite on "
            "its own machine: this tier needs a deployed system, so no local run "
            "answers it.",
        )
    if not isinstance(affected, dict):
        raise ConfigError(
            at,
            f"is {affected!r}; § 31 states it as a mapping of `command`, which runs "
            "the tests a change reaches, and `command_root`, optional.",
        )
    unknown = sorted(set(affected) - set(TIER_AFFECTED_KEYS))
    if unknown:
        raise ConfigError(
            at,
            f"carries {unknown}, which § 31 does not state; its keys are "
            f"{', '.join(TIER_AFFECTED_KEYS)}. A key nothing reads states a rule "
            "nothing performs.",
        )
    command = affected.get("command")
    if not isinstance(command, str) or not command.strip():
        raise ConfigError(
            f"{at}.command",
            f"is {command!r}, which states nothing (§ 31): it is the command that "
            "runs the tests the change reaches, read from the files it is told.",
        )
    runs = defined_runs(data)
    workflow = entry.get("workflow")
    if workflow is not None and workflow not in {run["workflow"] for run in runs}:
        return
    resolved = command_in(command_roots(data), affected.get(COMMAND_ROOT_REF), command,
                          f"{at}.{COMMAND_ROOT_REF}")

    def ran(texts: list[str]) -> list[list[str]]:
        return [outermost(segment) for text in texts for segment in segments(text)]

    stated = ran(marked_calls(command))

    def holds(form: str) -> bool:
        wanted = ran(marked_calls(form)[:1])
        return bool(wanted) and any(
            stated[start:start + len(wanted)] == wanted
            for start in range(len(stated) - len(wanted) + 1))

    for record in mirrored_runs(data):
        if record[COMMAND_ROOT_REF] != resolved[COMMAND_ROOT_REF]:
            continue
        if any(holds(as_text(form)) for form in (record["normalised"], *as_list(record["parts"]))):
            raise ConfigError(
                f"{at}.command",
                f"is {command!r}, which {record['mirrored_by']} already mirrors "
                "whole (§ 2). An affected-tests command runs a part of a suite chosen "
                "by the change, and the guard on a mirrored command admits it (§ 18), "
                "so a whole command here would be admitted with "
                f"`{FULL_SUITE_LOCALLY}` off. State the narrower command, or that "
                "setting.",
            )


def _validate_test_tiers(data: Block, facts: Facts, workflows: set[str]) -> None:
    """§ 31's entries, which no marker on the surface can reach.

    Requiredness of `carrier` and of the list itself is marked and answered
    before this runs; what each entry has to *be* is here, which is the division
    § 15 and § 16 already have one facet over.

    ⛔ Every arm refuses rather than skipping. The direction matters more here
    than in either neighbour: this facet's whole subject is a tier that reports
    nothing being read as green, so an entry a reader could not make sense of and
    quietly passed over is that failure arriving through the facet written to
    prevent it.
    """
    # ⛔ The § 16 agreement is evaluated for **every** carrier, and the set of
    # stated needs is what varies: under the absence it is empty, which is the
    # strongest form of the violation § 31 refuses -- a project stating the
    # arithmetic while saying it has no such tier at all. ⚠️ Gated inside the
    # `list` arm this was the one form never reached, found by review: a
    # configuration pairing `executed.carrier: command` with
    # `test_tiers.carrier: none` loaded clean while deleting a single entry from
    # the list was refused.
    # ⛔ Two messages for one rule, because the two carriers leave the reader
    # different remedies. ⚠️ Written as one message first, and that was a defect
    # of its own: under the absence it named `test_tiers.tiers` -- a path no such
    # configuration contains, and one the arm below refuses outright -- so the
    # refusal pointed at a key the reader may not write and offered a fix this
    # same function rejects. Found by review, which is the shape this function
    # had already been corrected for once.
    def hold_against_executed(stated_needs: set[str], carried: bool) -> None:
        if _get(data, "executed.carrier") != "command":
            return
        if "dependency" in stated_needs:
            return
        if carried:
            raise ConfigError(
                "test_tiers.tiers",
                "names no suite whose `needs` carries `dependency`, and "
                "`executed.carrier: command` states the arithmetic for exactly "
                "that tier (§ 16). One of the two is wrong: either the suite "
                "with a dependency is missing from this list, or the count is "
                "configured for a tier this project does not have.",
            )
        raise ConfigError(
            "test_tiers.carrier",
            "is `none` while `executed.carrier: command` states the arithmetic "
            "for a tier whose dependency is stood up for the run (§ 16), so this "
            "project counts the cases of a tier it says it has none of. State "
            "the suite under `carrier: list`, or state `executed.carrier: none` "
            "with its own reason.",
        )

    whole_locally = _get(data, FULL_SUITE_LOCALLY)
    if whole_locally is not None and not isinstance(whole_locally, bool):
        raise ConfigError(
            FULL_SUITE_LOCALLY,
            f"is {whole_locally!r}; § 31 states it as true or false.",
        )
    remote = _get(data, REMOTE_END_TO_END)
    if remote is not None and not isinstance(remote, bool):
        raise ConfigError(
            REMOTE_END_TO_END,
            f"is {remote!r}; § 31 states it as true or false.",
        )
    carrier = _get(data, "test_tiers.carrier")
    if carrier == "none":
        if remote:
            raise ConfigError(
                REMOTE_END_TO_END,
                "is `true` beside `test_tiers.carrier: none` (§ 31). A project "
                "stating no suite has no end-to-end scenario to run anywhere, so the "
                "setting states a run nothing performs.",
            )
        if whole_locally:
            raise ConfigError(
                FULL_SUITE_LOCALLY,
                "is `true` beside `test_tiers.carrier: none` (§ 31). A project "
                "stating no suite has none to run whole, so the setting states a run "
                "nothing performs.",
            )
        # ⛔ The stated absence that also states a list, refused with the key
        # named -- § 16's arm one facet over, and the same reason: the shape
        # rules below are gated on the carrier, so without this a list of
        # entries loads clean under the absence and reads to the next person as
        # suites something holds.
        if _has(data, "test_tiers.tiers"):
            raise ConfigError(
                "test_tiers.tiers",
                "is written beside `test_tiers.carrier: none` (§ 31). The "
                "absence is the statement, so a suite here is one nothing reads: "
                "delete the key, or state the carrier it belongs to.",
            )
        _validate_at_release(data, [], workflows)
        hold_against_executed(set(), carried=False)
        return
    if carrier != "list":
        return

    tiers = _get(data, "test_tiers.tiers")
    if not isinstance(tiers, list) or not tiers:
        raise ConfigError(
            "test_tiers.tiers",
            f"is {tiers!r}; § 31 states it as the suites that need something — a "
            "list, and a non-empty one under this carrier. A project whose "
            "suites need nothing states `carrier: none`, which is a different "
            "fact from a carrier with nothing under it.",
        )

    names = vocabulary(facts, "test_tiers.tier", "a tier")
    allowed_needs = vocabulary_list(facts, "test_tiers.needs", "what a tier needs")
    standers = vocabulary(facts, "test_tiers.stood_up_by", "who stands a dependency up")
    starts = vocabulary(facts, "test_tiers.started", "how a suite is started")

    # ⛔ The union is the caller's to compute and is **required** rather than
    # defaulted: § 31's facet is the project's while `host` is a root's, so a
    # reference resolved against one view would refuse a suite naming a sibling
    # root's workflow. ⚠️ A default was written here first and was dead — one
    # call site, always passing the union — with a docstring naming callers that
    # do not exist. Found by review; a parameter nothing can omit cannot drift
    # from the rule.
    # ⚠️ The set is of command **texts** and carries no command root, which § 31
    # states as a limit rather than leaving to be found: where a project states
    # one text in two of § 1's command roots, a tier's reference resolves to the
    # text and names neither entry. What that costs is a tier whose root is
    # unestablished there -- never a tier whose verdict comes from nowhere, the
    # membership test below being unchanged.
    commands = {
        _normalised_command(local_command)
        for entry in _walked(_get(data, "checks_local"))
        if isinstance(entry, dict) and isinstance(local_command := entry.get("command"), str)
    }
    denies = _absent_as(_get(data, "spend_guard.deny"), [])

    seen_sources: dict[str, str] = {}
    # `(the kind of discriminator, its value) -> where it was first stated`.
    sourceless: dict[tuple[str, str], str] = {}
    stated_needs: set[str] = set()

    for index, entry in enumerate(tiers):
        where = f"test_tiers.tiers[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}; § 31 states each member as a suite — a mapping of "
                "the tier it is classified under and what it needs. A member of "
                "another shape names no suite and is read by nothing.",
            )
        unknown = sorted(set(entry) - TIER_ENTRY_KEYS)
        if unknown:
            raise ConfigError(
                f"{where}.{unknown[0]}",
                f"is not a key § 31 states for a suite. The keys are "
                f"{', '.join(sorted(TIER_ENTRY_KEYS))}. A key nothing reads "
                "states a rule nothing performs, which is what this surface's "
                "markers exist to remove — and a member of a list is the one "
                "place no marker can reach, so it is refused here instead.",
            )

        tier = entry.get("tier")
        if tier is None:
            raise ConfigError(
                f"{where}.tier",
                "required (§ 31): it is the tier this suite is classified under, "
                "and the half of the derivation this facet states. An entry with "
                "no tier is a suite a shared check asking *did this tier pass* "
                "can never be told about.",
            )
        if not isinstance(tier, str) or tier not in names:
            raise ConfigError(
                f"{where}.tier",
                f"is {tier!r}; the surface states {' | '.join(names)}. ⛔ A "
                "project's own word for a tier never enters: a browser suite "
                "called *the acceptance scenarios* is this surface's "
                "`end_to_end`, and taking the project's word for it files two "
                "different tiers under the person-judged name.",
            )

        if "needs" not in entry:
            raise ConfigError(
                f"{where}.needs",
                "required (§ 31): it is what this suite needs before it can run "
                "at all, and `[]` is the statement a suite needing nothing makes. "
                "A suite whose needs nobody wrote down and one that needs nothing "
                "read identically otherwise.",
            )
        needs = entry["needs"]
        if not isinstance(needs, list):
            raise ConfigError(
                f"{where}.needs",
                f"is {needs!r}; § 31 states it as what the suite needs — a list, "
                "even where there is one, and `[]` where there is none. Read as a "
                "sequence of characters it names no need this surface states and "
                "the refusal below would be about the wrong thing.",
            )
        for position, need in enumerate(needs):
            if need not in allowed_needs:
                raise ConfigError(
                    f"{where}.needs[{position}]",
                    f"is {need!r}; the surface states "
                    f"{', '.join(allowed_needs)}. ⚠️ `host_runnable` is "
                    "deliberately not among them and is refused by name "
                    "elsewhere: whether the host can run a tier is not a "
                    "property of the tier, which is what `stood_up_by` carries "
                    "instead.",
                )
        if len(set(needs)) != len(needs):
            raise ConfigError(
                f"{where}.needs",
                f"names a need twice: {needs!r}. One statement per need — a "
                "repeated one reads as two things to lack and is printed twice "
                "in the report of what the suite could not get.",
            )
        stated_needs.update(need for need in needs if isinstance(need, str))

        obliged = TIER_OBLIGATIONS.get(tier, ())
        for need in obliged:
            if need not in needs:
                raise ConfigError(
                    f"{where}.needs",
                    f"does not carry `{need}`, and § 31's derivation obliges it "
                    f"for a `{tier}` suite: the four tier names are the "
                    "cross-product of this key and § 13's `answered_by`, so a "
                    "name whose needs contradict it is a classification nothing "
                    "supports. Either state the need or classify the suite under "
                    "the tier it is.",
                )
        if tier == "unit" and needs:
            raise ConfigError(
                f"{where}.needs",
                f"is {needs!r} on a `unit` suite, and § 31's derivation states "
                "that tier as needing nothing the build does not already start. A "
                "suite that needs something is a suite in the tier past this one, "
                "and classifying it here is how a tier that could not run comes "
                "to be read as one that cannot fail to.",
            )

        if tier == PERSON_JUDGED_TIER:
            for key in PERSON_JUDGED_REFUSES:
                if key in entry:
                    raise ConfigError(
                        f"{where}.{key}",
                        f"is written on an `{PERSON_JUDGED_TIER}` suite, which "
                        "§ 31 refuses. That tier's answerer is a person by the "
                        "derivation, so what starts one looking is § 13's record "
                        "and a machine verdict read for it is the failure that "
                        "section calls indistinguishable from success — a check "
                        "only a person can answer, answered by reasoning about "
                        "it.",
                    )
            _validate_named(entry, where, tier)
            _validate_affected(data, entry, where, tier)
            _validate_starts_copy(entry, where, tier)
            _validate_smoke_scenarios(entry, where, tier)
            # ⛔ And the answerer it defers to is held to existing. Without this
            # the derivation's second column is a sentence rather than a rail: a
            # project classifying a suite as person-judged while its `done:` list
            # asks nobody has configured a tier no act answers, which reads as a
            # tier with an answerer because the name says so.
            answered = [
                check
                for check in _walked(_get(data, "done"))
                if isinstance(check, dict) and check.get("answered_by") == "human"
            ]
            if not answered:
                raise ConfigError(
                    f"{where}.tier",
                    f"is `{PERSON_JUDGED_TIER}` and this project's `done:` list "
                    "carries no check answered by a person (§ 13), so nothing "
                    "answers this tier. § 31's derivation reads that column as "
                    "the other half of the name: state the check, or classify the "
                    "suite under the tier a run answers.",
                )

        if "dependency" in needs:
            stood = entry.get("stood_up_by")
            if stood is None:
                raise ConfigError(
                    f"{where}.stood_up_by",
                    "required (§ 31) where `needs` carries `dependency`: it is "
                    "the split that replaced `host_runnable`, and the reason "
                    "*the host cannot run this tier* is not a value on this "
                    f"surface. The surface states {' | '.join(standers)}.",
                )
            if stood not in standers:
                raise ConfigError(
                    f"{where}.stood_up_by",
                    f"is {stood!r}; the surface states {' | '.join(standers)}. "
                    "⚠️ Neither value makes the tier unrunnable — § 16's "
                    "arithmetic reads the same either way — so a third value "
                    "would be a claim about the tier that facet has already "
                    "ruled out.",
                )
        elif "stood_up_by" in entry:
            raise ConfigError(
                f"{where}.stood_up_by",
                "is written on a suite whose `needs` does not carry "
                "`dependency` (§ 31), so it names who stands up something the "
                "suite does not need. Delete it, or state the need it is about.",
            )

        _tier_text(
            entry,
            "selects",
            where,
            "it is the criterion this suite's cases are chosen by, which is what "
            "keeps a count from standing alone — a partially run tier reports "
            "which cases were dropped and by what criterion.",
            required=True,
        )
        _tier_text(
            entry,
            "selection_held_by",
            where,
            "it is the comparison that holds that criterion to the suite; its "
            "absence is a real configuration, under which the criterion is "
            "reported unheld.",
            required=False,
        )

        refused = entry.get("refused_on")
        if refused is not None:
            if not isinstance(refused, list):
                raise ConfigError(
                    f"{where}.refused_on",
                    f"is {refused!r}; § 31 states it as the targets this suite is "
                    "never run against — a list, even where there is one. Read as "
                    "a sequence it refuses the suite on one target per character, "
                    "which refuses it everywhere and nowhere.",
                )
            # ⛔ § 33's own names, read there rather than taken on trust. The
            # list is the project's and its names are unique across it, so a
            # view carries the whole vocabulary -- which is why this resolves
            # here and § 33's reference into a *repository* does not.
            stated_targets = {
                target_name
                for target in _walked(_get(data, "deploy"))
                if isinstance(target, dict) and isinstance(target_name := target.get("name"), str)
            }
            for position, target in enumerate(refused):
                if not isinstance(target, str) or not target.strip():
                    raise ConfigError(
                        f"{where}.refused_on[{position}]",
                        f"is {target!r}, which names no target (§ 31). An entry "
                        "naming nothing is counted as a refusal and matches no "
                        "target, so the suite reads as refused somewhere and runs "
                        "everywhere.",
                    )
                if target not in stated_targets:
                    raise ConfigError(
                        f"{where}.refused_on[{position}]",
                        f"is {target!r}, which no `deploy` entry names (§ 33). The "
                        f"project states "
                        f"{', '.join(repr(n) for n in sorted(stated_targets)) or 'no target'}"
                        "; a tier refused on a word nothing deploys to reads as "
                        "refused somewhere and is run against every target there "
                        "is.",
                    )

        _validate_establish(data, entry, where, tier, needs)
        _validate_named(entry, where, tier)
        _validate_affected(data, entry, where, tier)
        _validate_starts_copy(entry, where, tier)
        _validate_smoke_scenarios(entry, where, tier)

        workflow = _tier_text(
            entry,
            "workflow",
            where,
            "it is the `host.checks` entry whose run is this suite's verdict.",
            required=False,
        )
        command = _tier_text(
            entry,
            "command",
            where,
            "it is the `checks_local` entry whose exit status is this suite's "
            "verdict.",
            required=False,
        )
        if workflow is not None and command is not None:
            raise ConfigError(
                f"{where}.command",
                "is written beside a `workflow` (§ 31). Two sources for one "
                "suite's verdict is the state in which *did this tier pass* has "
                "two answers and nothing says which is the one to read — so the "
                "two keys are exclusive, and a suite answered both ways is two "
                "suites.",
            )
        if workflow is not None and workflow not in workflows:
            raise ConfigError(
                f"{where}.workflow",
                f"is {workflow!r}, and no `host.checks` entry states that "
                "workflow (§ 2). ⛔ A suite names the verdict that already exists "
                "and never a second spelling of it, so a name resolving to "
                "nothing is a verdict nobody produces reported as one somebody "
                "does.",
            )
        if workflow is not None and workflow in _checks_by_group(data):
            raise ConfigError(
                f"{where}.workflow",
                f"is {workflow!r}, whose job several checks share (§ 2). A suite's count is "
                "read from its run's whole log, where the other checks print theirs, so give "
                "the suite a workflow of its own (§ 31).",
            )
        if command is not None and _normalised_command(command) not in commands:
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}, and no `checks_local` entry states that "
                "command (§ 17). ⛔ The comparison is the command as both sides "
                "wrote it with only its runs of whitespace normalised, so this is "
                "a second spelling or a verdict nothing runs — and § 17 is the "
                "single statement of every verdict the host does not produce.",
            )

        source = f"workflow {workflow!r}" if workflow else (
            f"command {_normalised_command(command)!r}" if command else None
        )
        if source is not None:
            if source in seen_sources:
                raise ConfigError(
                    f"{where}.{'workflow' if workflow else 'command'}",
                    f"names the same verdict as {seen_sources[source]} (§ 31). "
                    "The entry's identity is its verdict source, so one source "
                    "naming two suites is one run answering for both with nothing "
                    "saying which answer is which. A project wanting its tiers "
                    "answered apart states a source apart.",
                )
            seen_sources[source] = where
        # ⛔ The person-judged tier is told apart by its criterion rather than by
        # a source, because a source is refused on it: the remedy the general
        # refusal names -- state a source apart -- is one the arm above rejects
        # for that tier, so applying it there sent a reader to a fix this same
        # function forbids.
        #
        # ⚠️ Narrowed rather than switched off, which the first form of this got
        # wrong: exempting the tier outright let two **byte-identical** entries
        # load, which is exactly the one-entry-written-twice state the rule is
        # about, and the reading then printed every line of it twice. Found by
        # review of the correction.
        # ⛔ Keyed by **kind** as well as by value, because this map holds two
        # kinds of discriminator: a tier name for the general rule and a
        # criterion for the person-judged one. ⚠️ Keyed on the bare value they
        # shared one namespace, so a `selects` whose normalised text is a tier
        # word collided with a sourceless suite of that tier — refusing a
        # legitimate configuration with every clause of the message false, and
        # with which of the two messages came back decided by the order the
        # entries were written in. ⛔ Not every tier word: the person-judged one
        # never reaches the tier-keyed branch, so it has no key to collide with,
        # and a comment claiming all of them would be the kind of count this
        # repository deletes.
        elif tier == PERSON_JUDGED_TIER:
            criterion = ("selects", _normalised_command(str(entry.get("selects") or "")))
            if criterion in sourceless:
                raise ConfigError(
                    f"{where}.selects",
                    f"is the criterion {sourceless[criterion]} already states, on "
                    f"a second `{tier}` suite (§ 31). A source is refused on this "
                    "tier, so the criterion is what tells two of its suites "
                    "apart — and two stating one criterion are one suite written "
                    "twice, reported twice to whoever asks about the tier.",
                )
            sourceless[criterion] = where
        else:
            at_tier = ("tier", tier)
            if at_tier in sourceless:
                raise ConfigError(
                    f"{where}.tier",
                    f"is a second `{tier}` suite with no verdict source, "
                    f"alongside {sourceless[at_tier]} (§ 31). Nothing "
                    "distinguishes them: the identity is the source, so two "
                    "entries without one under a single tier are one entry "
                    "written twice — state a source apart, which § 2 and § 17 "
                    "each admit.",
                )
            sourceless[at_tier] = where

        if tier != PERSON_JUDGED_TIER:
            started = entry.get("started")
            if started is None:
                raise ConfigError(
                    f"{where}.started",
                    "required (§ 31) on every suite but a person-judged one: a "
                    "suite that starts itself and one that waits to be asked for "
                    f"are different rails. The surface states {' | '.join(starts)}.",
                )
            if started not in starts:
                raise ConfigError(
                    f"{where}.started",
                    f"is {started!r}; the surface states {' | '.join(starts)}.",
                )
            # ⛔ This arm runs **before** the opt-in one below, and the order is
            # the rule rather than a preference. With the alternation at two
            # values, `asked` beside a workflow also satisfies the opt-in arm's
            # own precondition -- so written the other way round a workflow-plus-
            # `asked` entry would be refused for carrying no command, and this
            # branch would be unreachable: a rule the surface states, asserted by
            # a plant that could never redden on it. Found by writing the plant.
            if workflow is not None and started != "automatic":
                raise ConfigError(
                    f"{where}.started",
                    f"is {started!r} on a suite whose verdict is a workflow "
                    "(§ 31). What starts a host run is the workflow's own "
                    "triggers (§ 2), so `asked` here is a rule two facets would "
                    "perform differently — and § 2 is where a run that only ever "
                    "starts on a dispatch says so.",
                )
            if started == "asked":
                if command is None:
                    raise ConfigError(
                        f"{where}.command",
                        "required (§ 31) on a suite stating `started: asked`: the "
                        "rail that performs the asking is § 19's guard and it "
                        "reads commands, so an opt-in suite with no command of "
                        "its own has stated a preference rather than a rail.",
                    )
                if not denies:
                    raise ConfigError(
                        f"{where}.started",
                        "is `asked` and `spend_guard.deny` is empty (§ 19), so "
                        "nothing here performs an asking — which is the shape "
                        "that reads as supervision and is none. ⚠️ Whether that "
                        "list reaches *this* command is not compared, § 19 "
                        "matching a command and its arguments and a second "
                        "implementation of that matching being what this surface "
                        "deletes.",
                    )

    # ⛔ The one agreement § 31 holds between itself and § 16, and only this one.
    # ⚠️ The converse is not refused: § 16's own weaker form is a tier stated
    # with no count beside it, and reporting that here would be a second
    # statement of that section's rule.
    hold_against_executed(stated_needs, carried=True)
    _validate_at_release(data, tiers, workflows)


# The keys of § 56's `test_tiers.at_release`, each optional, at least one stated.
AT_RELEASE_KEYS = ("full_suite", "no_tests", "smoke", "item_tests")
BESIDE_THE_ABSENCE = ("full_suite", "no_tests")
FULL_SUITE_ENTRY_KEYS = ("workflow", "check", "command", "tier")


def _checks_by_group(data: Block) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for record in mirrored_runs(data):
        if record[STEP] is not None:
            groups.setdefault(as_text(record["workflow"]), []).append(as_text(record[STEP]))
    return groups


def _machine_run(tiers: list[Value]) -> list[tuple[int, Block]]:
    return [(index, entry) for index, entry in enumerate(tiers)
            if isinstance(entry, dict) and entry.get("tier") != PERSON_JUDGED_TIER]


def _suite_shown(index: int, entry: Block) -> str:
    source = entry.get("workflow") or entry.get("command")
    return (f"test_tiers.tiers[{index}], the {entry.get('tier')} suite"
            + (f" {source!r}" if source else ""))


def _validate_no_tests(block: Block, tiers: list[Value]) -> None:
    why = block["no_tests"]
    if not isinstance(why, str) or not why.strip():
        raise ConfigError(
            NO_TESTS,
            f"is {why!r}; § 56 states it as the reason this project has no tests, "
            "in words, and a release repeats it.",
        )
    suites = _machine_run(tiers)
    if suites:
        raise ConfigError(
            NO_TESTS,
            f"says this project has no tests, and {_suite_shown(*suites[0])} is one "
            f"(§ 56). List the suites under `{FULL_SUITE}` instead.",
        )
    if block.get("item_tests") is True:
        raise ConfigError(
            NO_TESTS,
            "says this project has no tests beside `item_tests: true`, which runs "
            "the tests its items name (§ 56). State one of the two.",
        )


def _validate_full_suite(data: Block, block: Block, tiers: list[Value],
                         workflows: set[str]) -> None:
    listed = block["full_suite"]
    if not isinstance(listed, list) or not listed:
        raise ConfigError(
            FULL_SUITE,
            f"is {listed!r}; § 56 states it as the list of every suite this project "
            f"has, and a non-empty one. A project with no tests states `{NO_TESTS}` "
            "with its reason.",
        )
    commands = {_normalised_command(as_text(entry.get("command")))
                for entry in as_blocks(_get(data, "checks_local"))}
    suites = _machine_run(tiers)
    groups = _checks_by_group(data)
    steps = {name for names in groups.values() for name in names}
    covered: dict[int, str] = {}
    named: dict[tuple[str, str], str] = {}
    for position, entry in enumerate(listed):
        where = f"{FULL_SUITE}[{position}]"
        stated = sorted(entry) if isinstance(entry, dict) else []
        if not isinstance(entry, dict) or len(stated) != 1 \
                or stated[0] not in FULL_SUITE_ENTRY_KEYS:
            raise ConfigError(
                where,
                f"is {entry!r}; § 56 states an entry as exactly one of "
                f"{', '.join(f'`{key}`' for key in FULL_SUITE_ENTRY_KEYS)}.",
            )
        kind, value = stated[0], entry[stated[0]]
        at = f"{where}.{kind}"
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(at, f"is {value!r}, which names no suite (§ 56).")
        if kind == "tier":
            if value == PERSON_JUDGED_TIER:
                raise ConfigError(
                    at,
                    f"is `{PERSON_JUDGED_TIER}`, which a person answers and nothing "
                    "launches (§ 31), so no release can run it (§ 56).",
                )
            holding = [index for index, suite in suites if suite.get("tier") == value]
            if not holding:
                raise ConfigError(
                    at,
                    f"is {value!r}, which no § 31 suite is classified under, so the "
                    "entry names a suite nothing runs (§ 56).",
                )
        elif kind == "check":
            if value not in steps:
                raise ConfigError(
                    at,
                    f"is {value!r}, and no `host.checks` member states it as its `{STEP}`, so "
                    "the entry names a check nothing runs (§ 56)."
                    + (" A workflow of that name is stated: list it as `workflow`."
                       if value in workflows else ""),
                )
            key = (kind, value)
            if key in named:
                raise ConfigError(at, f"is {value!r}, which {named[key]} already lists (§ 56).")
            named[key] = where
            holding = []
        else:
            if kind == "workflow" and value in groups:
                raise ConfigError(
                    at,
                    f"is {value!r}, whose job several checks share, so its own result says "
                    "nothing about each of them (§ 56). List them one by one as `check`: "
                    f"{', '.join(repr(name) for name in groups[value])}.",
                )
            known = value in workflows if kind == "workflow" \
                else _normalised_command(value) in commands
            if not known:
                raise ConfigError(
                    at,
                    f"is {value!r}, and no "
                    + ("`host.checks` entry states that workflow"
                       if kind == "workflow" else "`checks_local` entry states that command")
                    + ", so the entry names a suite nothing runs (§ 56).",
                )
            key = (kind, value if kind == "workflow" else _normalised_command(value))
            if key in named:
                raise ConfigError(at, f"is {value!r}, which {named[key]} already lists (§ 56).")
            named[key] = where
            holding = [index for index, suite in suites
                       if isinstance(suite.get(kind), str) and key == (
                           kind, as_text(suite[kind]) if kind == "workflow"
                           else _normalised_command(as_text(suite[kind])))]
        for index in holding:
            if index in covered:
                raise ConfigError(
                    at,
                    f"is {value!r}, and {covered[index]} already lists that suite, "
                    f"{_suite_shown(index, as_block(tiers[index]))} (§ 56).",
                )
            covered[index] = where
    left_out = [_suite_shown(index, suite) for index, suite in suites if index not in covered]
    if left_out:
        raise ConfigError(
            FULL_SUITE,
            f"leaves out {'; '.join(left_out)}. § 56 releases only on every suite the "
            "project has, so list each one.",
        )


def _validate_at_release(data: Block, tiers: list[Value], workflows: set[str]) -> None:
    """§ 56's `at_release`: the full suite or the stated absence of tests, and what runs beside it.

    ⛔ Every arm refuses a statement no release could perform. Stating neither
    the suite nor the absence is not one of them: the release refuses that, and
    every other role goes on loading the project.
    """
    if not _has(data, AT_RELEASE):
        return
    at = AT_RELEASE
    block = _get(data, at)
    if not isinstance(block, dict) or not block:
        raise ConfigError(
            at,
            f"is {block!r}; § 56 states it as a non-empty mapping of "
            f"{', '.join(f'`{key}`' for key in AT_RELEASE_KEYS)}.",
        )
    unknown = sorted(set(block) - set(AT_RELEASE_KEYS))
    if unknown:
        raise ConfigError(
            at,
            f"carries {unknown}, which § 56 does not state; its keys are "
            f"{', '.join(AT_RELEASE_KEYS)}.",
        )
    if _get(data, "test_tiers.carrier") == "none":
        for key in sorted(set(block) - set(BESIDE_THE_ABSENCE)):
            raise ConfigError(
                f"{at}.{key}",
                "is written beside `test_tiers.carrier: none` (§ 56). A project "
                "stating no tier has no suite the key could run, so it states a run "
                "nothing performs.",
            )
    if "full_suite" in block and "no_tests" in block:
        raise ConfigError(
            at,
            "states `full_suite` and `no_tests` (§ 56). A project has tests or has "
            "none: state one of the two.",
        )
    if "item_tests" in block and not isinstance(block["item_tests"], bool):
        raise ConfigError(
            f"{at}.item_tests",
            f"is {block['item_tests']!r}; § 56 states it as true or false.",
        )
    if "no_tests" in block:
        _validate_no_tests(block, tiers)
    if "full_suite" in block:
        _validate_full_suite(data, block, tiers, workflows)
    if "smoke" not in block:
        return
    smoke = block["smoke"]
    suites = [entry for entry in tiers if isinstance(entry, dict) and entry.get("tier") == smoke]
    if not isinstance(smoke, str) or not suites:
        stated = sorted({str(entry.get("tier")) for entry in tiers if isinstance(entry, dict)})
        raise ConfigError(
            f"{at}.smoke",
            f"is {smoke!r}, which no § 31 suite is classified under; the project "
            f"states {', '.join(stated)} (§ 56). A smoke tier with no suite runs "
            "nothing first.",
        )
    if smoke == PERSON_JUDGED_TIER:
        raise ConfigError(
            f"{at}.smoke",
            f"is `{PERSON_JUDGED_TIER}`, which a person answers and nothing "
            "launches (§ 31), so no release can run it at its head (§ 56).",
        )


# § 2's second sense of a path filter: the key the excluding form is written
# under, and the one spelling of it. ⛔ Named here rather than in each consumer,
# for the reason the trigger grammar is: the sense is the value's *shape*, so a
# consumer spelling the key itself would be a second reading of one form, free
# to disagree with the walk every consumer loads the facet through.
EXCLUDING = "excluding"


def _validate_deploy(data: Block, facts: Facts, mapped_roles: set[str]) -> None:
    """§ 33's entries, which no marker on the surface can reach.

    Requiredness of the list itself is marked and answered before this runs;
    what each entry has to *be* is here, which is the division § 31 and § 32
    already have.

    ⛔ **Every arm refuses rather than skipping**, and the direction is the one
    this facet exists for: a target whose liveness a reader could not make sense
    of is a target deployed without the one rail between a routine command and a
    write somebody cannot take back.
    """
    targets = _absent_as(_get(data, "deploy"), [])
    if not isinstance(targets, list):
        raise ConfigError(
            "deploy", "must be a list; `[]` where this project deploys nothing (§ 33)."
        )
    shapes = vocabulary(facts, "deploy.invoke", "a deploy invocation shape")
    roles = vocabulary(facts, "role", "a deploy target's advance")
    # ⛔ Read off the surface's own entry fence rather than listed here, which is
    # the division § 4.8's key walk already has: a key added to that fence is
    # accepted with no edit in this module, and a literal here would be a second
    # statement of the fence free to disagree with it.
    # ⚠️ **First segments**, not whole paths: § 35 declares a *block* on an entry,
    # so the fence that states it contributes `deploy.live_data_step.backup.run`
    # and the key this loop holds an entry to is `live_data_step`. A set of whole
    # paths would refuse the block it was declared by, and the refusal above would
    # list four nested paths as keys a target may carry.
    declared = {
        path.split(".")[1]
        for path in facts["declared"]
        if path.startswith("deploy.")
    }
    if not declared:
        raise ConfigError(
            "deploy",
            "the surface declares no key under this one, so an entry could be "
            "held to nothing. § 33 states the entry's keys in a fence of its own, "
            "and a surface that has lost it is refused rather than read as "
            "permitting anything.",
        )
    seen_names: dict[str, int] = {}
    for index, entry in enumerate(targets):
        where = f"deploy[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where, "must be a mapping; a target states at least a name, "
                "whether it is live, and what reaching it invokes (§ 33)."
            )
        # ⛔ Refused with its own name, which is § 1's rule for a named root's
        # blocks one facet over: a key this section does not declare is a fact
        # about the target that nothing reads, written where somebody would
        # expect it to be read.
        for stated_key in entry:
            if stated_key not in declared:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 33 does not declare on a deploy target, so it is "
                    "a fact about the target that nothing reads. The keys it "
                    f"declares are: {', '.join(sorted(declared))}.",
                )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"{where}.name",
                "required, and a non-empty string (§ 33). It is the word a deploy "
                "of this target is asked for by.",
            )
        if name in seen_names:
            raise ConfigError(
                f"{where}.name",
                f"is {name!r}, which deploy[{seen_names[name]}] already names "
                "(§ 33). A deploy is asked for by this word, so two targets "
                "carrying one name leave the ask undefined.",
            )
        seen_names[name] = index
        if entry.get("invoke") == NOT_IMPLEMENTED and NOT_IMPLEMENTED in shapes:
            _validate_not_implemented(where, entry)
            continue
        if NOT_IMPLEMENTED_REASON in entry:
            raise ConfigError(
                f"{where}.{NOT_IMPLEMENTED_REASON}",
                f"is stated beside `invoke: {entry.get('invoke')}`, which never "
                f"reads it (§ 33). It is read beside `invoke: {NOT_IMPLEMENTED}` "
                "alone, as why nothing reaches the target yet.",
            )
        # ⛔ Boolean, and read for neither truth nor presence -- § 1's rule for
        # `code_root_runs_nothing`, arriving at the key where getting it wrong is
        # worst. Read as truthy, `false` spelled as a word would make a live
        # target not live; read as presence, the key written `false` would do it
        # too, and the failure is silent in both directions.
        if "not_live" not in entry:
            raise ConfigError(
                f"{where}.not_live",
                "required (§ 33). A target is live unless the configuration says "
                "it is not, and the key is required rather than defaulted because "
                "a project that never looked and a project that decided read "
                "identically otherwise.",
            )
        if not isinstance(entry["not_live"], bool):
            raise ConfigError(
                f"{where}.not_live",
                f"is {entry['not_live']!r}; it must be `true` or `false` written "
                "as a boolean (§ 33). A word read as truthy would make a live "
                "target not live.",
            )
        shape = entry.get("invoke")
        if shape is None:
            raise ConfigError(f"{where}.invoke", "required (§ 33).")
        if shape not in shapes:
            raise ConfigError(
                f"{where}.invoke",
                f"is {shape!r}; the surface states {' | '.join(shapes)}.",
            )
        # ⛔ Both directions, per key: a key the shape needs and the entry does
        # not state, and a key the entry states and the shape never reads. The
        # second is the one a reader is tempted to tolerate, and tolerating it is
        # how a project comes to carry a ref beside a command that takes none --
        # a fact nothing reads, written where a reader would expect it to.
        for key, read_by, required_by in (
            ("command", {"command"}, {"command"}),
            ("command_root", {"command"}, set()),
            ("workflow", {"dispatch", "by_hand"}, {"dispatch", "by_hand"}),
            ("ref", {"dispatch", "by_hand"}, {"dispatch", "by_hand"}),
            ("inputs", {"dispatch", "by_hand"}, set()),
        ):
            if key in entry and shape not in read_by:
                raise ConfigError(
                    f"{where}.{key}",
                    f"is stated beside `invoke: {shape}`, which never reads it "
                    f"(§ 33). It is read by {' and '.join(sorted(read_by))}.",
                )
            if shape in required_by and key not in entry:
                raise ConfigError(
                    f"{where}.{key}", f"required where `invoke` is {shape!r} (§ 33)."
                )
        for key in ("command", "workflow", "ref"):
            stated = entry.get(key)
            if key in entry and (
                not isinstance(stated, str) or not stated.strip()
            ):
                raise ConfigError(
                    f"{where}.{key}", "must be a non-empty string (§ 33)."
                )
        if "command_root" in entry and (
            not isinstance(entry["command_root"], str)
            or not entry["command_root"].strip()
        ):
            raise ConfigError(
                f"{where}.command_root",
                "must be a non-empty name § 1's `command_roots` declares; omit it "
                "where the command runs at the code root.",
            )
        # ⚠️ **Whether the workflow is one `host.checks` states is not read
        # here**, and the reason is which *root's* list it is read against:
        # § 33 makes the repository a target's act is in the entry's own fact,
        # so the question is `_deploy_root_facet`'s, where the root the entry
        # names is in hand. A union over the project's repositories would
        # answer it here, and would accept a target naming a run in a
        # repository its own act never reaches.
        if "inputs" in entry:
            inputs = entry["inputs"]
            if not isinstance(inputs, dict) or not inputs:
                raise ConfigError(
                    f"{where}.inputs",
                    "must be a non-empty mapping of the inputs this target always "
                    "sends (§ 33); omit it where there are none.",
                )
            for key in inputs:
                if not isinstance(key, str) or not key.strip():
                    raise ConfigError(
                        f"{where}.inputs", "names an input that is not a string (§ 33)."
                    )
        _validate_choices(where, entry, facts)
        _validate_batch_placements(where, entry)
        _validate_tree(where, entry, facts)
        _validate_background(where, entry, facts)
        # ⛔ § 16's list, cited rather than given a second grammar here -- the
        # division § 17 already has with the same section. What this facet does
        # with it is hold its shape and name it; evaluating a precondition is
        # neither section's.
        if "requires" in entry:
            needed = entry["requires"]
            if not isinstance(needed, list) or not needed:
                raise ConfigError(
                    f"{where}.requires",
                    "must be a non-empty list of preconditions the invocation does "
                    "not check itself (§ 16); omit it where there are none.",
                )
            for position, precondition in enumerate(needed):
                if not isinstance(precondition, str) or not precondition.strip():
                    raise ConfigError(
                        f"{where}.requires[{position}]",
                        "must be a non-empty string (§ 16).",
                    )
        advances = entry.get("advances")
        # ⛔ The word is this facet's own and is **not** a member of a set the
        # surface states -- § 33 writes it into the key's prose, exactly as § 32
        # writes its `to_role` there, so there is nothing for the sentinel loop in
        # the self-test to hold it to. Said here rather than left as a literal
        # looking like one of the held ones.
        if advances is None:
            raise ConfigError(
                f"{where}.advances",
                "required (§ 33); `none` where this target writes nothing on an "
                "item.",
            )
        if advances != "none":
            if advances not in roles:
                raise ConfigError(
                    f"{where}.advances",
                    f"is {advances!r}; the surface states {' | '.join(roles)}, or "
                    "`none`.",
                )
            if advances not in mapped_roles:
                raise ConfigError(
                    f"{where}.advances",
                    f"is {advances!r}, which no status in `statuses` maps (§ 33). "
                    "An advance to a role this project has no status for is a move "
                    "with nowhere to land, and it is refused here rather than met "
                    "against an item.",
                )
            if "batch" not in entry:
                raise ConfigError(
                    f"{where}.batch",
                    f"required where `advances` is {advances!r} (§ 33). The batch "
                    "is what an advance is made over, and a target that advances "
                    "with no way to assemble one would advance on the status "
                    "alone, over items this deploy did not carry.",
                )
        if "batch" in entry and (
            not isinstance(entry["batch"], str) or not entry["batch"].strip()
        ):
            raise ConfigError(
                f"{where}.batch",
                "must be a non-empty command, stated whole (§ 33); omit it where "
                "this target carries no batch.",
            )
        # ⛔ § 33's publishing half. Required for the reason `not_live` and
        # `advances` above are: a target that says nothing about the grouping it
        # publishes and a target somebody never thought about read identically,
        # and the one nobody thought about is the one that marks nothing and
        # reports a release everybody else cannot see. ⚠️ **Which grouping the
        # name has to be is not read here** -- that pair is `_grouping_facet`'s,
        # the facet's own keys sitting deeper than any path in `validate`.
        grouping = entry.get("grouping")
        if grouping is None:
            raise ConfigError(
                f"{where}.grouping",
                "required (§ 33); `none` where this target is scoped to no "
                "grouping, which is what a project planning in none writes on "
                "every target and what a target carrying a batch of its own "
                "writes beside a project that does plan in one.",
            )
        if not isinstance(grouping, str) or not grouping.strip():
            raise ConfigError(
                f"{where}.grouping",
                f"is {grouping!r}; it must be a name § 4.8 carries, or `none` "
                "(§ 33).",
            )
        requires_role = entry.get("requires_role")
        if requires_role is None:
            raise ConfigError(
                f"{where}.requires_role",
                "required (§ 33); `none` where no role is required of the set "
                "this target publishes. A precondition nobody stated and a "
                "precondition nobody thought about read identically, and this is "
                "the key that refuses a release while an item is short of it.",
            )
        if requires_role != "none":
            if requires_role not in roles:
                raise ConfigError(
                    f"{where}.requires_role",
                    f"is {requires_role!r}; the surface states "
                    f"{' | '.join(roles)}, or `none`.",
                )
            if requires_role not in mapped_roles:
                raise ConfigError(
                    f"{where}.requires_role",
                    f"is {requires_role!r}, which no status in `statuses` maps "
                    "(§ 33). A precondition naming a role this project has no "
                    "status for is one no item can ever hold, so it would hold "
                    "every release for ever -- and it is refused where it is "
                    "written rather than met against an item.",
                )
            # ⛔ The set the precondition is read over has to exist: § 33 reads it
            # off the grouping where the target names one and off the batch's own
            # candidates where it does not, so a target with neither states a bar
            # over nothing.
            if grouping == "none" and "batch" not in entry:
                raise ConfigError(
                    f"{where}.requires_role",
                    f"is {requires_role!r} while this target names neither a "
                    "grouping nor a `batch`, so there is no publishing set to "
                    "read it over (§ 33). The set is the grouping's items where "
                    "one is named and the batch's own candidates where it is not.",
                )
        if "publishes" not in entry:
            raise ConfigError(
                f"{where}.publishes",
                "required (§ 33). Whether reaching this target marks the grouping "
                "released is the target's own fact, and a project's lower target "
                "and its publishing one differ in exactly this -- so it is stated "
                "rather than read off `not_live`, which answers a different "
                "question.",
            )
        if not isinstance(entry["publishes"], bool):
            raise ConfigError(
                f"{where}.publishes",
                f"is {entry['publishes']!r}; it must be `true` or `false` "
                "written as a boolean (§ 33), for the reason `not_live` above is: "
                "a word read as truthy would publish a grouping this target was "
                "never meant to.",
            )
        if entry["publishes"] and grouping == "none":
            raise ConfigError(
                f"{where}.publishes",
                "is true while `grouping` is `none` (§ 33), so there is "
                "nothing for the mark to be about. A target that "
                "publishes names the grouping it publishes.",
            )
        # ⛔ § 35's block, validated here rather than in a pass of its own: it is a
        # key of *this* entry, so a project that states it on a target this loop
        # has already refused is refused for the target first. The division is the
        # one § 33 has with § 16 over `requires` -- the shape is held where the
        # entry is, and what the block means is the other section's.
        _validate_live_data_step(where, entry, facts)
        _validate_excludes(where, entry, data)
        _validate_advance_requires(where, entry, data, facts)
        _validate_after_verified(where, entry, facts)
        _validate_figures(where, entry, facts)
        _validate_grouping_placed(where, entry)


def _validate_excludes(where: str, entry: Block, data: Block) -> None:
    """§ 33's `excludes` on one target: the stated labels and types it leaves out.

    ⚠️ Optional: a target that omits it leaves nothing out, which is every
    target before the key existed. ⛔ What a stated block has to *be* is held
    here, every arm refusing rather than skipping -- an exclusion a reader could
    not make sense of is one whose skip would hold a release, or advance an item,
    nobody meant to.
    """
    if EXCLUDES not in entry:
        return
    at = f"{where}.{EXCLUDES}"
    block = entry[EXCLUDES]
    if not isinstance(block, dict) or not block:
        raise ConfigError(
            at,
            f"is {block!r}; it must be a block naming "
            f"{' and/or '.join(f'`{key}`' for key in EXCLUDES_KEYS)}, each a list of "
            "the words that leave an item out (§ 33). Omit the key where this "
            "target leaves nothing out.",
        )
    for key, words in block.items():
        if key not in EXCLUDES_KEYS:
            raise ConfigError(
                f"{at}.{key}",
                f"is not one of {', '.join(f'`{one}`' for one in EXCLUDES_KEYS)} "
                "(§ 33). An item is left out by a label or a type it states, and "
                "never by its title, which is prose and changes.",
            )
        if (
            not isinstance(words, list)
            or not words
            or not all(isinstance(word, str) and word.strip() for word in words)
        ):
            raise ConfigError(
                f"{at}.{key}",
                f"is {words!r}; it must be a non-empty list of non-empty words "
                "(§ 33), each matched whole against what an item carries.",
            )
    if entry.get("requires_role") == "none" and entry.get("advances") == "none":
        raise ConfigError(
            at,
            "is stated beside `requires_role: none` and `advances: none`, which "
            "read no set for it to leave anything out of (§ 33).",
        )
    if "types" in block and _get(data, "work_item.type.carrier") == "none":
        raise ConfigError(
            f"{at}.types",
            "is stated while `work_item.type.carrier` is `none`, so no item "
            "carries a type for it to match (§ 33, § 4.1).",
        )


def _validate_not_implemented(where: str, entry: Block) -> None:
    """§ 33's `not_implemented` entry: a name, the shape and a reason, nothing else.

    ⛔ Every other key is refused with its own name, `not_live` among them: each
    describes how the target is reached, and a target nothing reaches has no
    answer to any of them -- so a value written there is a fact nothing reads.
    """
    for stated_key in entry:
        if stated_key not in NOT_IMPLEMENTED_KEYS:
            raise ConfigError(
                f"{where}.{stated_key}",
                f"is stated beside `invoke: {NOT_IMPLEMENTED}`, which takes "
                f"{', '.join(f'`{key}`' for key in NOT_IMPLEMENTED_KEYS)} and "
                "nothing else (§ 33). Nothing reaches this target yet, so how it "
                "is reached is stated when it is implemented, as one of the "
                "other shapes.",
            )
    reason = entry.get(NOT_IMPLEMENTED_REASON)
    if not isinstance(reason, str) or not reason.strip():
        raise ConfigError(
            f"{where}.{NOT_IMPLEMENTED_REASON}",
            f"required where `invoke` is {NOT_IMPLEMENTED!r}, and a non-empty "
            "string (§ 33). It is what a deploy of this target stops with, so a "
            "target stated without one would stop saying nothing.",
        )


def _stated_tier_names(data: Block) -> set[str]:
    """The § 31 tiers a configuration states, by the name `test_tiers` keys them on.

    ⚠️ Empty under `carrier: none`, which is the answer and not a fallback: a
    project stating no tier has none for a § 33 check to name.
    """
    if _get(data, "test_tiers.carrier") != "list":
        return set()
    return {
        tier
        for entry in _walked(_get(data, "test_tiers.tiers"))
        if isinstance(entry, dict) and isinstance(tier := entry.get("tier"), str)
    }


def _validate_advance_requires(where: str, entry: Block, data: Block, facts: Facts) -> None:
    """§ 33's `advance_requires` on one target, which no marker can reach.

    ⚠️ Optional: an entry that omits it requires no check by name, and § 33 states
    the default that governs it then. ⛔ What a stated list has to *be* is held
    here, every arm refusing rather than skipping -- a check a reader could not
    make sense of is a check whose skip would move the items anyway.
    """
    if ADVANCE_REQUIRES not in entry:
        return
    at = f"{where}.{ADVANCE_REQUIRES}"
    if entry.get("advances") == "none":
        raise ConfigError(
            at,
            "is stated beside `advances: none`, which never reads it (§ 33). A "
            "target that moves nothing has no advance for a check to hold.",
        )
    checks = entry[ADVANCE_REQUIRES]
    if not isinstance(checks, list) or not checks:
        raise ConfigError(
            at,
            "must be a non-empty list of the checks this target's advance rests on "
            "(§ 33); omit it where the target names none, which is the stated "
            "default rather than an empty list.",
        )
    # ⛔ The two kinds are read off the surface's own entry fence, which is
    # `_validate_deploy`'s rule one level down.
    prefix = f"deploy.{ADVANCE_REQUIRES}."
    kinds = {path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)}
    if not kinds:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a check could be held "
            "to nothing (§ 33).",
        )
    tiers = _stated_tier_names(data)
    seen: dict[str, int] = {}
    for position, check in enumerate(checks):
        here = f"{at}[{position}]"
        if not isinstance(check, dict):
            raise ConfigError(
                here,
                f"must be a mapping carrying exactly one of {', '.join(sorted(kinds))} "
                "(§ 33).",
            )
        for stated_key in check:
            if stated_key not in kinds:
                raise ConfigError(
                    f"{here}.{stated_key}",
                    "is a key § 33 does not declare on a check, so it is a fact "
                    f"nothing reads. The keys it declares are: {', '.join(sorted(kinds))}.",
                )
        if len(check) != 1:
            raise ConfigError(
                here,
                f"carries {len(check)} of {', '.join(sorted(kinds))}; a check names "
                "itself by exactly one (§ 33).",
            )
        (kind, name), = check.items()
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"{here}.{kind}", "must be a non-empty name (§ 33).")
        if kind == "tier" and name not in tiers:
            raise ConfigError(
                f"{here}.tier",
                f"is {name!r}, which no tier in `test_tiers` states (§ 33, § 31). "
                + (
                    f"The tiers stated are: {', '.join(sorted(tiers))}."
                    if tiers
                    else "This project states no tier at all, so there is none "
                    "for a check to name; a project-specific verification is a "
                    "`reading`."
                ),
            )
        if name in seen:
            raise ConfigError(
                f"{here}.{kind}",
                f"is {name!r}, which {at}[{seen[name]}] already names (§ 33). An "
                "outcome is handed to a check by its name, so two checks carrying "
                "one name leave which of them it answers undefined.",
            )
        seen[name] = position


def _validate_after_verified(where: str, entry: Block, facts: Facts) -> None:
    """§ 33's `after_verified` on one target, which no marker can reach.

    ⚠️ Optional: an entry that omits it runs nothing after its verification, which
    is what every target did before the key existed. ⛔ What a stated list has to
    *be* is held here, every arm refusing rather than skipping -- a step a reader
    could not make sense of is a step run against a target nobody checked.
    """
    if AFTER_VERIFIED not in entry:
        return
    at = f"{where}.{AFTER_VERIFIED}"
    # ⛔ A target reached by hand is deployed by nobody this procedure watches, so
    # there is no verification of it for a step to follow.
    if entry.get("invoke") == "by_hand":
        raise ConfigError(
            at,
            "is stated beside `invoke: by_hand`, where this procedure makes no "
            "deploy and verifies none, so no step would ever follow one (§ 33).",
        )
    steps = entry[AFTER_VERIFIED]
    if not isinstance(steps, list) or not steps:
        raise ConfigError(
            at,
            "must be a non-empty list of the steps run once this target's "
            "verification is clean (§ 33); omit it where none runs.",
        )
    prefix = f"deploy.{AFTER_VERIFIED}."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a step could be held "
            "to nothing; § 33 states a step's keys in the entry's own fence.",
        )
    performers = vocabulary(
        facts, f"deploy.{AFTER_VERIFIED}.performed_by", "who performs a step after a deploy"
    )
    chosen = {
        choice.get("name")
        for choice in _walked(entry.get("choices"))
        if isinstance(choice, dict)
    }
    names: dict[str, int] = {}
    for index, step in enumerate(steps):
        here = f"{at}[{index}]"
        if not isinstance(step, dict):
            raise ConfigError(
                here,
                "must be a mapping stating the step's name, its command and who "
                "performs it (§ 33).",
            )
        for key in step:
            if key not in declared:
                raise ConfigError(
                    f"{here}.{key}",
                    "is a key § 33 does not declare on a step, so nothing reads it. "
                    f"The keys it declares are: {', '.join(sorted(declared))}.",
                )
        name = step.get("name")
        if not isinstance(name, str) or not _CHOICE_NAME.fullmatch(name):
            raise ConfigError(
                f"{here}.name",
                f"is {name!r}; it must be letters, digits, `_` and `-`, opening with "
                "a letter or `_` (§ 33). An outcome is handed to a step by this name.",
            )
        if name in names:
            raise ConfigError(
                f"{here}.name",
                f"is {name!r}, which {at}[{names[name]}] already names (§ 33), so an "
                "outcome handed to it would answer for two steps.",
            )
        names[name] = index
        command = step.get("command")
        if not isinstance(command, str) or not _one_line(command):
            raise ConfigError(
                f"{here}.command",
                f"is {command!r}; it must be the whole command, a non-empty string "
                "on one line (§ 33).",
            )
        if step.get("performed_by") not in performers:
            raise ConfigError(
                f"{here}.performed_by",
                f"is {step.get('performed_by')!r}; the surface states "
                f"{' | '.join(performers)} (§ 33). Who performs a step is the "
                "target's own fact, and a step nobody named a performer for is one "
                "nobody performs.",
            )
        for placed in _found(_BATCH_PLACED, command):
            if placed not in AFTER_VERIFIED_PLACEMENTS:
                raise ConfigError(
                    f"{here}.command",
                    f"places {{deploy:{placed}}}; a step may place "
                    + ", ".join(f"{{deploy:{one}}}" for one in AFTER_VERIFIED_PLACEMENTS)
                    + " and a choice the target declares (§ 33).",
                )
            # ⛔ `batch`'s rule, for its reason: a step reaches a shell too, and a
            # name a shell splits would run a different command than the one
            # written.
            if placed == BATCH_TARGET and not (
                isinstance(target_name := entry.get("name"), str)
                and _PLAIN_VALUE.fullmatch(target_name)
            ):
                raise ConfigError(
                    f"{here}.command",
                    f"places {{deploy:{BATCH_TARGET}}} while the target's name "
                    f"{entry.get('name')!r} is not one plain word a shell reads as "
                    "itself (§ 33). Name the target in the command instead.",
                )
        for placed in _found(_CHOICE_PLACED, command):
            if placed not in chosen:
                raise ConfigError(
                    f"{here}.command",
                    f"places {placed!r}, which no choice of this target declares "
                    "(§ 33).",
                )


def _validate_figures(where: str, entry: Block, facts: Facts) -> None:
    """§ 33's `figures` on one target, which no marker can reach.

    ⚠️ Optional: a target that omits it reads no figure, which is every
    configuration written before the key. ⛔ What a stated list has to *be* is
    held here, every arm refusing rather than skipping -- a bound a reader could
    not make sense of is a bound whose skip would move the items anyway.
    """
    if FIGURES not in entry:
        return
    at = f"{where}.{FIGURES}"
    blocks = entry[FIGURES]
    if not isinstance(blocks, list) or not blocks:
        raise ConfigError(
            at,
            "must be a non-empty list, one entry per check whose figures the reply "
            "carries (§ 33); omit it where the target reads none.",
        )
    # ⛔ Both key sets are read off the surface's own entry fence, which is
    # `_validate_deploy`'s rule two levels down.
    prefix = f"deploy.{FIGURES}."
    keys = {
        path[len(prefix):].split(".")[0]
        for path in facts["declared"]
        if path.startswith(prefix)
    }
    bound_prefix = f"{prefix}{FIGURE_BOUNDS}."
    bound_keys = {
        path[len(bound_prefix):]
        for path in facts["declared"]
        if path.startswith(bound_prefix)
    }
    if not keys or not bound_keys:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a figure could be held "
            "to nothing (§ 33).",
        )
    checks: dict[str, int] = {}
    for position, block in enumerate(blocks):
        here = f"{at}[{position}]"
        if not isinstance(block, dict):
            raise ConfigError(
                here,
                "must be a mapping naming a check, the command that prints its "
                "figures and the figures it is expected to report (§ 33).",
            )
        for stated_key in block:
            if stated_key not in keys:
                raise ConfigError(
                    f"{here}.{stated_key}",
                    "is a key § 33 does not declare on a check's figures, so it is "
                    "a fact nothing reads. The keys it declares are: "
                    f"{', '.join(sorted(keys))}.",
                )
        for key in ("check", "reads"):
            value = block.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{here}.{key}", "required, and a non-empty string (§ 33)."
                )
        check = as_text(block["check"])
        if check in checks:
            raise ConfigError(
                f"{here}.check",
                f"is {check!r}, which {at}[{checks[check]}] already "
                "names (§ 33). Two commands for one check leave which figures it "
                "reported undefined.",
            )
        checks[check] = position
        names = block.get("names")
        if not isinstance(names, list) or not names:
            raise ConfigError(
                f"{here}.names",
                "required, and a non-empty list (§ 33): it is what makes a figure "
                "the command did not print visible as unread.",
            )
        for index, name in enumerate(names):
            if not isinstance(name, str) or not FIGURE_NAME.fullmatch(name):
                raise ConfigError(
                    f"{here}.names[{index}]",
                    f"is {name!r}; a figure's name is one word of letters, digits, "
                    "`_`, `.` and `-`, the form the command prints it in (§ 33).",
                )
        if len(set(names)) != len(names):
            raise ConfigError(f"{here}.names", "names one figure twice (§ 33).")
        if FIGURE_BOUNDS not in block:
            continue
        if entry.get("advances") == "none":
            raise ConfigError(
                f"{here}.{FIGURE_BOUNDS}",
                "is stated beside `advances: none`, which never reads it (§ 33). A "
                "target that moves nothing has no outcome for a bound to lower.",
            )
        bounds = block[FIGURE_BOUNDS]
        if not isinstance(bounds, list) or not bounds:
            raise ConfigError(
                f"{here}.{FIGURE_BOUNDS}",
                "must be a non-empty list of bounds (§ 33); omit it where no figure "
                "of this check decides anything.",
            )
        bounded: dict[str, int] = {}
        for index, bound in enumerate(bounds):
            there = f"{here}.{FIGURE_BOUNDS}[{index}]"
            if not isinstance(bound, dict):
                raise ConfigError(
                    there,
                    "must be a mapping naming a figure and its min, max or both (§ 33).",
                )
            for stated_key in bound:
                if stated_key not in bound_keys:
                    raise ConfigError(
                        f"{there}.{stated_key}",
                        "is a key § 33 does not declare on a bound. The keys it "
                        f"declares are: {', '.join(sorted(bound_keys))}.",
                    )
            figure = bound.get("figure")
            if not isinstance(figure, str) or figure not in names:
                raise ConfigError(
                    f"{there}.figure",
                    f"is {figure!r}, which `names` does not carry (§ 33). A bound on "
                    "a figure nobody expects is a bound that is never read.",
                )
            if figure in bounded:
                raise ConfigError(
                    f"{there}.figure",
                    f"is {figure!r}, which {here}.{FIGURE_BOUNDS}[{bounded[figure]}] "
                    "already bounds (§ 33). One figure carries one bound.",
                )
            bounded[figure] = index
            limits = [key for key in ("min", "max") if key in bound]
            if not limits:
                raise ConfigError(
                    there, "states neither `min` nor `max`, so it bounds nothing (§ 33)."
                )
            for key in limits:
                value = bound[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ConfigError(
                        f"{there}.{key}", f"is {value!r}; a bound is a number (§ 33)."
                    )
            low, high = bound.get("min"), bound.get("max")
            if (
                len(limits) == 2
                and isinstance(low, (int, float))
                and isinstance(high, (int, float))
                and low > high
            ):
                raise ConfigError(
                    there,
                    f"has `min` {low!r} above `max` {high!r}, so no "
                    "value is inside it (§ 33).",
                )


# § 33's placement grammar, which the surface states in prose as it does § 34's
# capture: not a key, not a default, and not a member of an alternation.
_CHOICE_PLACED = re.compile(r"\{choose:([^}]*)\}")
_CHOICE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")


def _found(pattern: re.Pattern[str], text: str) -> list[str]:
    """Every match of a one-group `pattern` in `text`: the word each placement names."""
    words: list[str] = pattern.findall(text)
    return words


# ⛔ Words a shell reads as themselves, inside quotes of either kind and outside
# them, which is why nothing is quoted at the substitution. The first character is
# narrower: a leading `-` is an option, and `=`, `%` and `~` each mean something
# at the front of a word to some shell.
_PLAIN_VALUE = re.compile(r"[A-Za-z0-9_./][A-Za-z0-9_./:@%+,=-]*")
_PLAIN_JOIN = re.compile(r"[A-Za-z0-9_./:@%+,=-]+")

# § 33's placements in a target's `batch`: what the run hands the command beside the
# identifiers on its input. Stated in prose on the surface for the reason a choice's
# placement is, and each word here is one row of that subsection's table.
_BATCH_PLACED = re.compile(r"\{deploy:([^}]*)\}")
BATCH_TARGET, BATCH_COMMIT, BATCH_PURPOSE = "target", "commit", "purpose"
# The grouping's own value the go named -- `5.7`, not the name the target keys
# its grouping on -- which § 33 lets every command a target states place.
BATCH_GROUPING = "grouping"
BATCH_PLACEMENTS = (BATCH_TARGET, BATCH_COMMIT, BATCH_PURPOSE, BATCH_GROUPING)
# What a step run after a clean verification may place: the purpose is a batch's
# own and names nothing a step is run for.
AFTER_VERIFIED_PLACEMENTS = (BATCH_TARGET, BATCH_COMMIT, BATCH_GROUPING)
# What the target's own `command` and a live data step's commands may place: the
# grouping value alone, every other fact of the run reaching them already (§ 33).
COMMAND_PLACEMENTS = (BATCH_GROUPING,)
# ⛔ The live data step's commands a run hands the grouping value to. `record` is
# not one: it is read by a check on the change, where no deploy and no go exist to
# name a value (§ 35).
LIVE_DATA_GROUPED = (
    "backup.run", "backup.verify", "preview.run", "preview.nothing_pending_run", "rehearse",
    "apply",
)
# § 33's three purposes a batch command is run for, one run each.
ADVANCE, PRECONDITION, REPORT = "advance", "precondition", "report"
# ⛔ An object name and nothing else: hexadecimal is a word every shell reads as
# itself, and anything a caller hands over that is not one is refused before it
# reaches a command.
_OBJECT_NAME = re.compile(r"[0-9a-f]{7,64}")


def batch_purposes(entry: Block) -> list[str]:
    """The purposes § 33 runs one target's `batch` command for, in the order run.

    ⛔ Derived from the entry's own keys and never stated: `advance` where it moves
    an item, `precondition` where it holds a bar over no grouping -- a grouping's
    own items being that bar's set otherwise -- and `report` where it does neither.
    """
    purposes: list[str] = []
    if entry.get("advances", "none") != "none":
        purposes.append(ADVANCE)
    if entry.get("requires_role", "none") != "none" and entry.get("grouping") == "none":
        purposes.append(PRECONDITION)
    return purposes or [REPORT]


def _validate_batch_placements(where: str, entry: Block) -> None:
    """§ 33's placements in `batch`, held where the entry is written.

    ⚠️ A command placing nothing is held to nothing here: it is handed the
    identifiers on its input whether it reads them or not, which is what keeps a
    project stating nothing new exactly where it was.
    """
    batch = entry.get("batch")
    if not isinstance(batch, str):
        return
    for name in _found(_BATCH_PLACED, batch):
        if name not in BATCH_PLACEMENTS:
            raise ConfigError(
                f"{where}.batch",
                f"places {{deploy:{name}}}, which § 33 does not state. A batch "
                f"command is handed {', '.join(f'{{deploy:{one}}}' for one in BATCH_PLACEMENTS)}"
                " and the run's choices.",
            )
        if name == BATCH_TARGET and not (
            isinstance(target_name := entry.get("name"), str)
            and _PLAIN_VALUE.fullmatch(target_name)
        ):
            raise ConfigError(
                f"{where}.batch",
                f"places {{deploy:{BATCH_TARGET}}} while the target's name "
                f"{entry.get('name')!r} is not one plain word a shell reads as itself "
                "(§ 33). Name the target in the command instead.",
            )
    for path, name in _placed_elsewhere(entry, where):
        if path.startswith(f"{where}.batch") and "choices" not in entry:
            raise ConfigError(
                path,
                f"places the choice {name!r}, and this target declares no choice (§ 33).",
            )


def _deploy_placed_in(entry: Block, where: str) -> Iterator[tuple[str, str]]:
    """Every (path, word) a `{deploy:<word>}` is placed at in a command the target states.

    ⚠️ The command-bearing keys alone -- `command`, `batch`, `after_verified`,
    `figures` and `live_data_step` -- and never `inputs`, which a dispatch sends
    as written.
    """
    for key in ("command", "batch", AFTER_VERIFIED, FIGURES, "live_data_step"):
        if key in entry:
            yield from _deploy_placed_below(entry[key], f"{where}.{key}")


def _deploy_placed_below(value: Value, at: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        for name in _found(_BATCH_PLACED, value):
            yield at, name
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from _deploy_placed_below(inner, f"{at}.{key}")
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            yield from _deploy_placed_below(inner, f"{at}[{index}]")


_LIVE_DATA_AT = re.compile(r"\.live_data_step(?:\[\d+\])?\.(.+)$")
_FIGURES_AT = re.compile(r"\.figures\[\d+\]\.(.+)$")


def _validate_grouping_placed(where: str, entry: Block) -> None:
    """§ 33's `{deploy:grouping}`, held wherever a command the target states places it.

    ⛔ **Refused at the load on a target naming no grouping**: there is no value
    for the run to hand, and a command placing one would be run with the
    placement unfilled. ⚠️ A target placing nothing is held to nothing new.
    """
    for path, name in _deploy_placed_in(entry, where):
        if f"{where}.command" == path and name not in COMMAND_PLACEMENTS:
            raise ConfigError(
                path,
                f"places {{deploy:{name}}}; a target's command may place "
                + ", ".join(f"{{deploy:{one}}}" for one in COMMAND_PLACEMENTS)
                + " and a choice the target declares (§ 33).",
            )
        inside = _LIVE_DATA_AT.search(path)
        if inside is not None and not (
            name == BATCH_GROUPING and inside.group(1) in LIVE_DATA_GROUPED
        ):
            raise ConfigError(
                path,
                f"places {{deploy:{name}}}; a live data step's "
                + ", ".join(f"`{one}`" for one in LIVE_DATA_GROUPED)
                + f" may place {{deploy:{BATCH_GROUPING}}} and nothing else (§ 35). "
                "⚠️ `record` places none: a check on the change reads it, where no "
                "deploy names a grouping value.",
            )
        figure = _FIGURES_AT.search(path)
        if figure is not None:
            figure_key: str = figure.group(1)
            if not (name == BATCH_GROUPING and figure_key == "reads"):
                raise ConfigError(
                    path,
                    f"places {{deploy:{name}}}; a figure's `reads` may place "
                    f"{{deploy:{BATCH_GROUPING}}} and nothing else (§ 33).",
                )
        if name == BATCH_GROUPING and entry.get("grouping", "none") == "none":
            raise ConfigError(
                path,
                f"places {{deploy:{BATCH_GROUPING}}} while the target's `grouping` "
                "is `none`, so no run has a grouping value to hand it (§ 33). Name "
                "the grouping the target is scoped to, or take the placement out.",
            )


def _grouping_word(target: str, entry: Block, grouping: str | None) -> str | None:
    """The grouping value a run handed over, refused before anything is resolved.

    ⛔ A word a shell reads as itself, for the reason a choice's value is: it is
    substituted unquoted. ⛔ And handed only to a target scoped to a grouping -- a
    value for one that names none is a deploy confused about what it carries.
    """
    if grouping is None:
        return None
    if entry.get("grouping", "none") == "none":
        raise ConfigError(
            f"deploy[{target}].grouping",
            f"is `none`, and the run handed the grouping value {grouping!r} (§ 33). "
            "A target scoped to no grouping is handed no grouping value.",
        )
    if not _PLAIN_VALUE.fullmatch(grouping):
        raise ConfigError(
            f"deploy[{target}].grouping",
            f"was handed the grouping value {grouping!r}, which is not one plain "
            "word a shell reads as itself (§ 33), so it is placed in no command.",
        )
    return grouping


def _place_grouping(text: str, value: str | None, at: str) -> str:
    """`text` with its grouping placement filled, or refused where no value was handed."""
    if f"{{deploy:{BATCH_GROUPING}}}" not in text:
        return text
    if value is None:
        raise ConfigError(
            at,
            f"places {{deploy:{BATCH_GROUPING}}} and no grouping value was handed "
            "over (§ 33). The value is the one the go names, as the invocation "
            "carried it.",
        )
    return text.replace(f"{{deploy:{BATCH_GROUPING}}}", value)


def _one_line(value: Value) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _placed_elsewhere(value: Value, at: str) -> Iterator[tuple[str, str]]:
    """Every (path, name) a choice is placed at, anywhere below `value`."""
    if isinstance(value, str):
        for name in _found(_CHOICE_PLACED, value):
            yield at, name
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from _placed_elsewhere(inner, f"{at}.{key}")
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            yield from _placed_elsewhere(inner, f"{at}[{index}]")


def _validate_choices(where: str, entry: Block, facts: Facts) -> None:
    """§ 33's `choices` on one entry, which no marker on the surface can reach.

    ⚠️ An entry that omits the key is held to nothing here, its command's own text
    included: a project that declares no choice keeps every command it had.
    """
    if "choices" not in entry:
        return
    at = f"{where}.choices"
    choices = entry["choices"]
    if not isinstance(choices, list) or not choices:
        raise ConfigError(
            at,
            "must be a non-empty list of the inputs a run may choose (§ 33); omit "
            "it where a run chooses nothing.",
        )
    prefix = "deploy.choices."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a choice could be held "
            "to nothing; § 33 states a choice's keys in the entry's own fence.",
        )
    shell = entry.get("invoke") == "command"
    # ⛔ A choice the batch places reaches a shell whatever the target's own shape,
    # so its values are held to the plain words a `command` target's are.
    batch = entry.get("batch")
    batched: set[str] = (
        set(_found(_CHOICE_PLACED, batch))
        if isinstance(batch, str)
        else set()
    )
    # ⛔ And so does one a step after the verification places, a step's command
    # being run in a shell on every shape too.
    for step in _walked(entry.get(AFTER_VERIFIED)):
        if isinstance(step, dict) and isinstance(step_command := step.get("command"), str):
            batched |= set(_found(_CHOICE_PLACED, step_command))
    always = as_block(entry.get("inputs"))
    names: list[str] = []
    for index, choice in enumerate(choices):
        here = f"{at}[{index}]"
        if not isinstance(choice, dict):
            raise ConfigError(
                here, "must be a mapping stating a name, its values and a default (§ 33)."
            )
        for key in choice:
            if key not in declared:
                raise ConfigError(
                    f"{here}.{key}",
                    "is a key § 33 does not declare on a choice, so nothing reads "
                    f"it. The keys it declares are: {', '.join(sorted(declared))}.",
                )
        name = choice.get("name")
        if not isinstance(name, str) or not _CHOICE_NAME.fullmatch(name):
            raise ConfigError(
                f"{here}.name",
                f"is {name!r}; it must be letters, digits, `_` and `-`, opening "
                "with a letter or `_` (§ 33).",
            )
        if name in names:
            raise ConfigError(
                f"{here}.name", f"is {name!r}, which another choice already carries (§ 33)."
            )
        if name in always:
            raise ConfigError(
                f"{here}.name",
                f"is {name!r}, which `inputs` always sends (§ 33): one input would "
                "carry two values.",
            )
        names.append(name)
        values = choice.get("values")
        if not isinstance(values, list) or not values:
            raise ConfigError(
                f"{here}.values", "required, and a non-empty list of the allowed values (§ 33)."
            )
        for position, value in enumerate(values):
            if not isinstance(value, str) or not _one_line(value):
                raise ConfigError(
                    f"{here}.values[{position}]",
                    f"is {value!r}; it must be a string on one line, quoted where "
                    "the file would read it as anything else (§ 33).",
                )
            if (shell or name in batched) and not _PLAIN_VALUE.fullmatch(value):
                raise ConfigError(
                    f"{here}.values[{position}]",
                    f"is {value!r}, which a shell would not read as one plain word "
                    "(§ 33). On a `command` target, and for a choice its `batch` "
                    "or a step after its verification places, a value is letters, digits and `_ . / : @ % + , = -`, "
                    "opening with a letter, a digit, `_`, `.` or `/`.",
                )
            if value in values[:position]:
                raise ConfigError(
                    f"{here}.values[{position}]", f"states {value!r} a second time (§ 33)."
                )
        several = "joined_by" in choice
        if several:
            join = choice["joined_by"]
            if not isinstance(join, str) or not join or not join.isprintable():
                raise ConfigError(
                    f"{here}.joined_by",
                    "must be the text between two chosen values (§ 33); omit it "
                    "where a run chooses one.",
                )
            if (shell or name in batched) and not _PLAIN_JOIN.fullmatch(join):
                raise ConfigError(
                    f"{here}.joined_by",
                    f"is {join!r}, which a shell would not read as part of one "
                    "plain word (§ 33).",
                )
            for value in values:
                if isinstance(value, str) and join in value:
                    raise ConfigError(
                        f"{here}.joined_by",
                        f"is {join!r}, which the value {value!r} carries, so two "
                        "selections would read as one (§ 33).",
                    )
        if "default" not in choice:
            raise ConfigError(
                f"{here}.default", "required: the value a run that chooses nothing takes (§ 33)."
            )
        default = choice["default"]
        if several != isinstance(default, list):
            raise ConfigError(
                f"{here}.default",
                "must be a list where `joined_by` is stated and one value where it "
                "is not (§ 33).",
            )
        taken = default if isinstance(default, list) else [default]
        if not taken or any(one not in values for one in taken) or any(
            one in taken[:position] for position, one in enumerate(taken)
        ):
            raise ConfigError(
                f"{here}.default",
                f"is {default!r}; it must be drawn from {values!r}, each once (§ 33).",
            )
        warnings = choice.get("warnings", {})
        if not isinstance(warnings, dict) or ("warnings" in choice and not warnings):
            raise ConfigError(
                f"{here}.warnings",
                "must be a non-empty mapping from a value to its warning (§ 33); "
                "omit it where there is none.",
            )
        for value, text in warnings.items():
            if value not in values:
                raise ConfigError(
                    f"{here}.warnings",
                    f"warns about {value!r}, which this choice does not carry, so "
                    "nothing would ever show it (§ 33).",
                )
            if not isinstance(text, str) or not text.strip():
                raise ConfigError(
                    f"{here}.warnings", f"states nothing about {value!r} (§ 33)."
                )
    # ⛔ A choice a live data step's side places reaches that step, so it is not a
    # choice the command has to place too (§ 35).
    sided = _side_choices_of(entry)
    if shell:
        placed = _found(_CHOICE_PLACED, as_text(entry["command"]))
        for name in names:
            if name not in placed and name not in sided:
                raise ConfigError(
                    f"{where}.command",
                    f"never places the choice {name!r}, written {{choose:{name}}}, "
                    "and no live data step's side places it, so its value would be "
                    "shown in a go and reach nothing (§ 33).",
                )
        for name in placed:
            if name not in names:
                raise ConfigError(
                    f"{where}.command",
                    f"places {name!r}, which no choice of this target declares (§ 33).",
                )
    for name in sorted(batched):
        if name not in names:
            raise ConfigError(
                f"{where}.batch",
                f"places {name!r}, which no choice of this target declares (§ 33).",
            )
    for key, value in entry.items():
        if key in ("choices", "batch", AFTER_VERIFIED) or (key == "command" and shell):
            continue
        for path, name in _placed_elsewhere(value, f"{where}.{key}"):
            # ⚠️ A step's side is held by § 35's own validator, which says what is
            # wrong with a placement there rather than that it is out of place.
            if key == "live_data_step" and _A_SIDE_PATH.search(path):
                continue
            raise ConfigError(
                path,
                f"places the choice {name!r}, which is read in a `command` target's "
                "`command`, in a `batch`, in a step's `command` and in a live data "
                "step's `order` and `sides`, and nowhere else (§ 33).",
            )


# Where § 35 lets a step place a choice: its `order`, and one phase's side.
_A_SIDE_PATH = re.compile(r"\.live_data_step(\[\d+\])?\.(order|sides\.[^.]+)$")


def _side_choices_of(entry: Block) -> set[str]:
    """Every choice a live data step's side places on one § 33 entry (§ 35).

    ⚠️ Every placement under a side, whole or beside other text: one stating both
    forms is § 35's to refuse with both named, and § 33 reading it as a choice
    placed nowhere would refuse it first under the wrong rule.
    """
    stated = entry.get("live_data_step")
    blocks = stated if isinstance(stated, list) else [stated]
    out: set[str] = set()
    for block in blocks:
        if not isinstance(block, dict):
            continue
        sides = as_block(block.get("sides"))
        for value in [block.get("order"), *sides.values()]:
            if isinstance(value, str):
                out |= set(_found(_CHOICE_PLACED, value))
    return out


def _validate_background(where: str, entry: Block, facts: Facts) -> None:
    """§ 33's `background` on one entry, which no marker on the surface can reach.

    ⚠️ An entry that omits the key is held to nothing here and the surface's
    fence is not asked for: a tree whose surface predates the key is read against
    its own surface, and a reader that demanded the fence first would refuse
    every such tree whole.
    """
    if "background" not in entry:
        return
    at = f"{where}.background"
    # ⛔ The shape first, for the reason `tree` checks it first: a dispatch is a
    # run the host holds and § 29 watches, so a local log beside one is a fact
    # nothing reads.
    if entry.get("invoke") != "command":
        raise ConfigError(
            at,
            f"is stated beside `invoke: {entry.get('invoke')}`, which runs no local "
            "command to put in the background (§ 33). Only a `command` target states one.",
        )
    block = entry["background"]
    if not isinstance(block, dict):
        raise ConfigError(
            at,
            "must be a mapping stating where the run's log is (§ 33); omit it where "
            "the command runs in the foreground.",
        )
    prefix = "deploy.background."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a background run could be "
            "held to nothing; § 33 states its keys in the entry's own fence.",
        )
    for key in block:
        if key not in declared:
            raise ConfigError(
                f"{at}.{key}",
                "is a key § 33 does not declare on a background run, so nothing reads "
                f"it. The keys it declares are: {', '.join(sorted(declared))}.",
            )
    log = block.get("log")
    if not isinstance(log, str) or not log.strip():
        raise ConfigError(
            f"{at}.log",
            "required, and a non-empty string (§ 33): the file the run's output is "
            "written to, relative to the directory the command runs in.",
        )


def _validate_tree(where: str, entry: Block, facts: Facts) -> None:
    """§ 33's `tree` on one entry, which no marker on the surface can reach.

    ⚠️ An entry that omits the key is held to nothing here: a target stating no
    condition reports what is uncommitted and holds nothing on it, as before.
    """
    if "tree" not in entry:
        return
    at = f"{where}.tree"
    # ⛔ The shape before the list, for the reason `command` and `ref` are refused
    # in both directions above: a dispatch is built by the host from `ref`, so a
    # condition on a local tree beside one is a fact nothing reads.
    if entry.get("invoke") != "command":
        raise ConfigError(
            at,
            f"is stated beside `invoke: {entry.get('invoke')}`, which builds from "
            "`ref` on the host and runs from no local tree (§ 33). Only a `command` "
            "target states one.",
        )
    conditions = entry["tree"]
    if not isinstance(conditions, list) or not conditions:
        raise ConfigError(
            at,
            "must be a non-empty list of the conditions the tree is held to (§ 33); "
            "omit it where nothing is required of the tree.",
        )
    prefix = "deploy.tree."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a condition could be "
            "held to nothing; § 33 states a condition's keys in the entry's own fence.",
        )
    kinds = vocabulary(facts, "deploy.tree.condition", "a deploy tree condition")
    holds = vocabulary(facts, "deploy.tree.holds", "what a tree condition holds")
    seen: list[str] = []
    for index, stated in enumerate(conditions):
        here = f"{at}[{index}]"
        if not isinstance(stated, dict):
            raise ConfigError(
                here, "must be a mapping stating a condition and what it holds (§ 33)."
            )
        for key in stated:
            if key not in declared:
                raise ConfigError(
                    f"{here}.{key}",
                    "is a key § 33 does not declare on a tree condition, so nothing "
                    f"reads it. The keys it declares are: {', '.join(sorted(declared))}.",
                )
        kind = stated.get("condition")
        if not isinstance(kind, str) or kind not in kinds:
            raise ConfigError(
                f"{here}.condition",
                f"is {kind!r}; the surface states {' | '.join(kinds)} (§ 33).",
            )
        if kind in seen:
            raise ConfigError(
                f"{here}.condition",
                f"states {kind!r} a second time (§ 33), so one reading would hold two "
                "things and the list would say which only by its order.",
            )
        seen.append(kind)
        if stated.get("holds") not in holds:
            raise ConfigError(
                f"{here}.holds",
                f"is {stated.get('holds')!r}; the surface states {' | '.join(holds)} "
                "(§ 33). What a condition not met stops is the entry's to state.",
            )
        if kind == "on_branch":
            branch = stated.get("branch")
            if not isinstance(branch, str) or not branch.strip():
                raise ConfigError(
                    f"{here}.branch",
                    "required, and a non-empty branch name, where the condition is "
                    "`on_branch` (§ 33).",
                )
        elif "branch" in stated:
            raise ConfigError(
                f"{here}.branch",
                f"is stated beside the condition {kind!r}, which never reads it "
                "(§ 33). It is read where the condition is `on_branch`.",
            )


# § 35's two commands that may not carry their own answer, and the one shape a
# pipe into them is allowed to have. ⛔ Narrow on purpose: a write that takes its
# statements on standard input redirects a **file** into the command, so a rule
# refusing every `<` would refuse a legitimate apply. What is refused is a
# left-hand side that only prints -- which is how an answer is fed -- and a
# here-string, which is the same act spelled shorter.
_ONLY_PRINTS = ("echo", "printf", "yes")
_HERE_STRING = "<<<"


def _carries_its_own_answer(command: str) -> str | None:
    """The construct by which a command feeds itself an answer, or None.

    Returns the construct's own text so the refusal can name it: a refusal that
    said *this command answers itself* without saying which part did would leave
    an adopter re-reading a command the reader will not say anything more about.
    """
    if _HERE_STRING in command:
        return _HERE_STRING
    for stage in command.split("|")[:-1]:
        # The last word of a stage is what the pipe carries, but the *first* is
        # what produced it, and a stage may itself be prefixed by an assignment
        # or a `(`. Read the first bare word.
        words = [word for word in stage.replace("(", " ").split() if "=" not in word]
        if words and os.path.basename(words[0]) in _ONLY_PRINTS:
            return f"{words[0]} |"
    return None


def _validate_live_data_step(where: str, entry: Block, facts: Facts) -> None:
    """§ 35's block on a § 33 entry, which no marker on the surface can reach.

    ⛔ **Every arm refuses rather than skipping**, and the direction is the one
    this section exists for: a step whose ordering a reader could not make sense
    of is an irreversible write to somebody's live store performed under whatever
    the session improvised, which is the state § 33 gated and nothing guarded.

    ⚠️ The block itself is **optional**, since a deploy may write no live data
    at all, so an entry that omits it is a deploy exactly as § 33 leaves it and
    nothing below runs.
    """
    if "live_data_step" not in entry:
        return
    at = f"{where}.live_data_step"
    stated = entry["live_data_step"]
    # § 33's choices on this entry, which a step's side may place (§ 35). Already
    # validated by the time this runs, `_validate_choices` coming first.
    choices: Block = {
        choice_name: choice
        for choice in _walked(entry.get("choices"))
        if isinstance(choice, dict) and isinstance(choice_name := choice.get("name"), str)
    }
    if isinstance(stated, dict):
        # ⛔ One step, exactly as it always was -- and no `name`, a name on the
        # only step being a fact nothing reads (§ 35).
        if "name" in stated:
            raise ConfigError(
                f"{at}.name",
                "is stated on a single step, where nothing reads it (§ 35). A name "
                "is what addresses one step of a list; a target with one step "
                "states the block alone.",
            )
        _validate_one_live_data_step(at, stated, facts, listed=False, choices=choices)
        return
    if not isinstance(stated, list) or not stated:
        raise ConfigError(
            at,
            "must be a mapping, or a non-empty list of them; a step states at "
            "least a backup, the command that writes, who performs it and which "
            "side of the invocation it falls on (§ 35). Omit the key entirely "
            "where this target writes no live data.",
        )
    seen: set[str] = set()
    for index, block in enumerate(stated):
        here = f"{at}[{index}]"
        if not isinstance(block, dict):
            raise ConfigError(
                here, "must be a mapping, one step of the target's list (§ 35)."
            )
        # ⛔ Every step of a list carries a name, unique on the target: the go,
        # the reading and the report each address one step by it (§ 35).
        name = block.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"{here}.name",
                "required of every step of a list, and a non-empty string: the "
                "go, the reading and the report each address one step by it "
                "(§ 35).",
            )
        if name in seen:
            raise ConfigError(
                f"{here}.name",
                f"is {name!r}, which an earlier step of this target already "
                "carries; a name addresses one step and two would be one go "
                "licensing either write (§ 35).",
            )
        seen.add(name)
        _validate_one_live_data_step(here, block, facts, listed=True, choices=choices)


# § 35's sequence, which the sides a step's phases fall on may never run
# backwards through. ⛔ Phases rather than commands: `backup.verify` belongs to
# the backup and falls where it does.
LIVE_DATA_PHASES = ("backup", "preview", "rehearse", "apply")

# The phases a step may omit, each read by `live_data_command` -- and the only two
# whose absence leaves a phase with no side at all.
LIVE_DATA_OPTIONAL = ("preview", "rehearse")


def live_data_command(block: Block, phase: str) -> str | None:
    """The command one optional phase of a step states, or `None` where none.

    ⛔ The one reading of whether `preview` or `rehearse` is stated, which the
    placement below and the carrier's sequence both take: `rehearse` is a command
    stated whole, and `preview` a mapping whose `run` is (§ 35).
    """
    value = block.get(phase)
    if phase == "preview":
        value = value.get("run") if isinstance(value, dict) else None
    return value if isinstance(value, str) and value.strip() else None


# § 35's two ways a preview states that nothing is pending, each the surface's own
# key: an exit status of the preview itself, or a command whose exit status answers.
# ⛔ Never a word of the preview's output, which the surface reads none of.
NOTHING_PENDING_EXIT = "nothing_pending_exit"
NOTHING_PENDING_RUN = "nothing_pending_run"
# The statuses a preview may state as nothing pending, inclusive. ⛔ Below it, 0 is the
# listing and 1 and 2 are what a failing program or a misused command exits with;
# above it, 126 and 127 are a shell that could not run the command and 128 on are a
# signal -- each a failure that must never read as nothing pending (§ 35).
NOTHING_PENDING_EXIT_RANGE = (3, 125)


def live_data_nothing_pending(block: Block) -> tuple[str, int | str] | None:
    """How a step's preview states that nothing is pending, or `None` where it states nothing.

    `("exit", N)` is the preview exiting N; `("run", command)` is a command whose exit
    zero says nothing is pending. ⛔ `None` is a step that cannot say so, whose go is
    asked whatever its preview printed (§ 35).
    """
    preview = block.get("preview")
    if not isinstance(preview, dict) or live_data_command(block, "preview") is None:
        return None
    status = preview.get(NOTHING_PENDING_EXIT)
    low, high = NOTHING_PENDING_EXIT_RANGE
    # ⛔ Out of range answers nothing, where the loader also refuses it: a status a
    # failure produces is never read as nothing pending, whoever built the block.
    if isinstance(status, int) and not isinstance(status, bool) and low <= status <= high:
        return "exit", status
    command = preview.get(NOTHING_PENDING_RUN)
    if isinstance(command, str) and command.strip():
        return "run", command
    return None

# § 35's stated absence of a dump, carried inside `backup` in place of its two
# commands. ⛔ Its name is the surface's own key, and the loader and the carrier
# read it through this one constant rather than each spelling it.
BACKUP_ABSENT_KEY = "absent_reason"


def backup_absent(block: Block) -> str | None:
    """The reason a step takes no backup, or `None` where it takes one (§ 35)."""
    backup = block.get("backup")
    if isinstance(backup, dict) and BACKUP_ABSENT_KEY in backup:
        return str(backup[BACKUP_ABSENT_KEY])
    return None


def live_data_sides(block: Block) -> Block:
    """Which side of the invocation each phase of one step falls on.

    ⛔ The one derivation of a step's placement, which the loader holds and the
    carrier performs: a phase `sides` does not name falls where `order` says, and
    a `preview` or `rehearse` the step does not state has no side at all.
    """
    placed = as_block(block.get("sides"))
    out: Block = {}
    for phase in LIVE_DATA_PHASES:
        if phase in LIVE_DATA_OPTIONAL and live_data_command(block, phase) is None:
            out[phase] = None
            continue
        if phase == "backup" and backup_absent(block) is not None:
            out[phase] = None
            continue
        out[phase] = placed.get(phase, block.get("order"))
    return out


def live_data_side_choices(block: Block) -> dict[str, str]:
    """Where one step lets a run choose a side, as `{"order" | "sides.<phase>": name}`.

    ⛔ A side is chosen by placing a § 33 choice as the whole value, `{choose:<name>}`
    -- the placement § 33 already writes in a command, read one key over (§ 35). A
    value carrying a placement beside anything else is not read as one here; the
    loader refuses it as both forms.
    """
    stated: list[tuple[str, Value]] = [("order", block.get("order"))]
    sides = block.get("sides")
    if isinstance(sides, dict):
        stated += [(f"sides.{phase}", side) for phase, side in sides.items()]
    out: dict[str, str] = {}
    for where, value in stated:
        found = _CHOICE_PLACED.fullmatch(value) if isinstance(value, str) else None
        if found:
            name: str = found.group(1)
            out[where] = name
    return out


def live_data_steps(listed: list[Value], shown: Block, grouping: str | None = None) -> list[Value]:
    """Every step of one target as a run performs it, its chosen sides resolved.

    `shown` is `deploy_target`'s choices keyed by name. ⛔ The one construction
    of a step as the carrier reads it -- the side each phase falls on, and which
    choice placed it, with its value and warnings for the go (§ 35).

    `grouping` is the run's grouping value, filled into every command
    `LIVE_DATA_GROUPED` lists that places it; `grouping_places` names those, and
    `grouping_unhanded` the ones left unfilled because no value was handed.
    """
    values: Block = {name: as_block(one)["value"] for name, one in shown.items()}
    steps: list[Value] = []
    for listed_step in listed:
        step = as_block(listed_step)
        placed = live_data_side_choices(step)
        resolved, grouped = live_data_grouped(live_data_resolved(step, values), grouping)
        places: list[Value] = []
        places.extend(grouped)
        unhanded: list[Value] = []
        if grouping is None:
            unhanded.extend(grouped)
        sides = live_data_sides(resolved)
        side_chosen: list[Value] = []
        for name in sorted(set(placed.values())):
            one = as_block(shown[name])
            chosen_at: list[Value] = []
            chosen_at.extend(sorted(where for where, by in placed.items() if by == name))
            side_chosen.append(
                {
                    "name": name,
                    "value": one["value"],
                    "chosen": one["chosen"],
                    "warnings": list(_walked(one["warnings"])),
                    "places": chosen_at,
                }
            )
        steps.append(
            {
                **resolved,
                "name": step.get("name"),
                "grouping": grouping if grouped else None,
                "grouping_places": places,
                "grouping_unhanded": unhanded,
                "sides": sides,
                "side_chosen": side_chosen,
            }
        )
    return steps


def live_data_grouped(block: Block, grouping: str | None) -> tuple[Block, list[str]]:
    """One step with the grouping value filled in, and where it was placed.

    ⚠️ With no value, the step comes back as stated and the places are still
    named, which is what lets the carrier refuse it by name (§ 33).
    """
    placement = f"{{deploy:{BATCH_GROUPING}}}"
    out = dict(block)
    places: list[str] = []
    for path in LIVE_DATA_GROUPED:
        head, _, tail = path.partition(".")
        holder: Value = out.get(head) if tail else out
        key = tail or head
        if not isinstance(holder, dict):
            continue
        text = holder.get(key)
        if not isinstance(text, str):
            continue
        if placement not in text:
            continue
        places.append(path)
        if grouping is not None:
            if tail:
                holder = out[head] = dict(holder)
            holder[key] = text.replace(placement, grouping)
    return out, places


def live_data_resolved(block: Block, values: Block) -> Block:
    """One step with every chosen side replaced by the value the run takes.

    `values` maps a choice's name to the side taken. ⛔ The one resolution of a
    chosen side, which the loader runs once per allowed value and the accessor
    once per run: a step's placement is then read by `live_data_sides` exactly as
    a fixed one is (§ 35).
    """
    placed = live_data_side_choices(block)
    if not placed:
        return block
    out = dict(block)
    sides = block.get("sides")
    copied: Block = dict(sides) if isinstance(sides, dict) else {}
    if isinstance(sides, dict):
        out["sides"] = copied
    for where, name in placed.items():
        if where == "order":
            out["order"] = values[name]
        else:
            copied[where.split(".", 1)[1]] = values[name]
    return out


def _validate_one_live_data_step(
    at: str, block: Block, facts: Facts, *, listed: bool, choices: Block
) -> None:
    """One step of § 35, whether it is the target's only one or one of a list."""
    # ⛔ Read off § 35's own entry fence rather than listed here, which is
    # `_validate_deploy`'s own rule read one level down: a key added to that fence
    # is accepted with no edit in this module.
    prefix = "deploy.live_data_step."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            at,
            "the surface declares no key under this one, so a step could be held "
            "to nothing. § 35 states the block's keys in a fence of its own, and a "
            "surface that has lost it is refused rather than read as permitting "
            "anything.",
        )
    top = {path.split(".")[0] for path in declared}
    for stated_key in block:
        if stated_key == "name" and not listed:
            raise ConfigError(
                f"{at}.name",
                "is stated on a single step, where nothing reads it (§ 35).",
            )
        if stated_key not in top:
            raise ConfigError(
                f"{at}.{stated_key}",
                "is a key § 35 does not declare on a live data step, so it is a "
                "fact about the step that nothing reads. The keys it declares "
                f"are: {', '.join(sorted(top))}.",
            )
    # ⛔ Required of a block stated at all, rather than defaulted. A step missing
    # one of these is a step whose ordering nothing can perform -- and `record` is
    # in the list for § 2's reason rather than for the ordering's: a project that
    # never looked at what its store already holds and one that decided nothing is
    # released read identically otherwise.
    for key in ("backup", "apply", "apply_by", "order", "record"):
        if key not in block:
            raise ConfigError(
                f"{at}.{key}",
                "required of a live data step (§ 35). The block is omitted whole "
                "where a target writes no live data; a block that is stated states "
                "every one of these.",
            )
    backup = block["backup"]
    if not isinstance(backup, dict):
        raise ConfigError(
            f"{at}.backup",
            "must be a mapping of the command that dumps the live store and the "
            "command that reads the dump back, or of `absent_reason` alone where "
            "the step takes no backup (§ 35).",
        )
    inside = {
        path[len("backup."):]
        for path in declared
        if path.startswith("backup.") and "." not in path[len("backup."):]
    }
    for stated_key in backup:
        if stated_key not in inside:
            raise ConfigError(
                f"{at}.backup.{stated_key}",
                "is a key § 35 does not declare on a backup, so it is a fact "
                f"nothing reads. The keys it declares are: {', '.join(sorted(inside))}.",
            )
    # ⛔ A stated absence in place of the dump, and never beside it: a step either
    # dumps the store or says why it does not, and one stating both lets a reader
    # believe whichever half they read first (§ 35).
    if BACKUP_ABSENT_KEY in backup:
        both = sorted(key for key in backup if key != BACKUP_ABSENT_KEY)
        if both:
            raise ConfigError(
                f"{at}.backup.{BACKUP_ABSENT_KEY}",
                f"is stated beside {', '.join(both)}. A step takes a backup or "
                "says why it takes none, never both (§ 35).",
            )
        reason = backup[BACKUP_ABSENT_KEY]
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                f"{at}.backup.{BACKUP_ABSENT_KEY}",
                "must say why this step takes no backup. An absence with no reason "
                "is the unstated backup § 35 requires against.",
            )
    # ⛔ Two keys and not one, because a dump that failed still leaves a file:
    # what says the artifact is a backup is a second command reading it back, and
    # its exit status is the whole of the verdict (§ 35).
    for key in () if BACKUP_ABSENT_KEY in backup else ("run", "verify"):
        value = backup.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{at}.backup.{key}",
                "required, and a non-empty command stated whole (§ 35).",
            )
    _validate_live_data_preview(at, block, declared)
    for key in ("apply", "rehearse", "record"):
        command_text = block.get(key)
        if key in block and (
            not isinstance(command_text, str) or not command_text.strip()
        ):
            raise ConfigError(
                f"{at}.{key}",
                "must be a non-empty command, stated whole (§ 35); `rehearse` is "
                "omitted where the project has no dry variant.",
            )
    # ⛔ The one refusal that is about a command's *text* rather than its shape.
    # A write may block on a prompt of its own, and a command carrying its own
    # answer has the approval written into the configuration, where no ask
    # reaches it and no record can be read back (§ 35).
    for key in ("apply", "rehearse"):
        command_text = block.get(key)
        if key not in block or not isinstance(command_text, str):
            continue
        construct = _carries_its_own_answer(command_text)
        if construct is not None:
            raise ConfigError(
                f"{at}.{key}",
                f"feeds itself an answer, by `{construct}` (§ 35). A prompt the "
                "command puts is not the go, and an answer written into the "
                "configuration is an approval nothing asked for and no record can "
                "be read back. ⚠️ A file redirected into the command is its "
                "payload rather than an answer and is not what this refuses.",
            )
    stated = vocabulary(
        facts, "deploy.live_data_step.apply_by", "who performs a live data step's write"
    )
    if block["apply_by"] not in stated:
        raise ConfigError(
            f"{at}.apply_by",
            f"is {block['apply_by']!r}; the surface states {' | '.join(stated)}.",
        )
    _validate_a_side(
        f"{at}.order", block["order"], facts, choices, "deploy.live_data_step.order"
    )
    _validate_live_data_sides(at, block, declared, facts, choices)


def _validate_a_side(at: str, value: Value, facts: Facts, choices: Block, path: str) -> None:
    """One side a step states: fixed, or a § 33 choice whose every value is a side.

    ⛔ **Fixed or chosen, never both.** A value placing a choice beside a fixed side
    would let a reader believe whichever half they read first, so it is refused with
    both named -- the rule `absent_reason` is held to beside a dump (§ 35).
    """
    sides = vocabulary(facts, path, "which side of the invocation a live data step falls on")
    placed = _found(_CHOICE_PLACED, value) if isinstance(value, str) else []
    if not isinstance(value, str) or not placed:
        if value not in sides:
            raise ConfigError(at, f"is {value!r}; the surface states {' | '.join(sides)}.")
        return
    if not _CHOICE_PLACED.fullmatch(value):
        fixed = [side for side in sides if side in value]
        raise ConfigError(
            at,
            f"is {value!r}, which states both forms -- "
            + (f"the fixed side {fixed[0]!r}" if fixed else f"the text {value!r}")
            + " and the choice "
            + ", ".join(repr(name) for name in placed)
            + ". ⛔ A side is fixed or chosen, never both: write one side, or "
            "`{choose:<name>}` alone (§ 35).",
        )
    name = placed[0]
    if name not in choices:
        raise ConfigError(
            at,
            f"places the choice {name!r}, which no choice of this target declares "
            f"(§ 33). It declares {', '.join(repr(one) for one in choices) or 'none'}.",
        )
    choice = as_block(choices[name])
    if "joined_by" in choice:
        raise ConfigError(
            at,
            f"places the choice {name!r}, which a run may give several values, and "
            "a phase falls on one side (§ 35). Drop its `joined_by`.",
        )
    for value_stated in _walked(choice["values"]):
        if value_stated not in sides:
            raise ConfigError(
                at,
                f"places the choice {name!r}, which allows {value_stated!r}, not a "
                f"side; every value of a chosen side is one of {' | '.join(sides)} (§ 35).",
            )


def _validate_live_data_preview(at: str, block: Block, declared: set[str]) -> None:
    """`preview`, a read-only listing of the pending writes that is never a rehearsal.

    ⛔ A mapping rather than a command, because where the listing lands is part of
    what is stated: the output whole, or the file `at` names (§ 35).
    """
    if "preview" not in block:
        return
    preview = block["preview"]
    if not isinstance(preview, dict):
        raise ConfigError(
            f"{at}.preview",
            "must be a mapping of `run`, the read-only command printing the writes "
            "this deploy would make, and optionally `at`, the file it writes them to "
            "(§ 35). Omit it where the project has no preview.",
        )
    inside = {
        path[len("preview."):]
        for path in declared
        if path.startswith("preview.") and "." not in path[len("preview."):]
    }
    for stated_key in preview:
        if stated_key not in inside:
            raise ConfigError(
                f"{at}.preview.{stated_key}",
                "is a key § 35 does not declare on a preview, so it is a fact "
                f"nothing reads. The keys it declares are: {', '.join(sorted(inside))}.",
            )
    if live_data_command(block, "preview") is None:
        raise ConfigError(
            f"{at}.preview.run",
            "required of a stated preview, and a non-empty command stated whole "
            "(§ 35).",
        )
    lands_at = preview.get("at")
    if "at" in preview and (
        not isinstance(lands_at, str) or not lands_at.strip()
    ):
        raise ConfigError(
            f"{at}.preview.at",
            "must be a non-empty path, the file the preview command writes to; "
            "omit it where the command prints its preview (§ 35).",
        )
    # ⛔ How *nothing pending* is stated: one exit status or one command, never both,
    # and never a word of the output (§ 35).
    if NOTHING_PENDING_EXIT in preview and NOTHING_PENDING_RUN in preview:
        raise ConfigError(
            f"{at}.preview.{NOTHING_PENDING_RUN}",
            f"is stated beside `{NOTHING_PENDING_EXIT}`. A preview states nothing "
            "pending by its own exit status or by a command, never both (§ 35).",
        )
    status = preview.get(NOTHING_PENDING_EXIT)
    low, high = NOTHING_PENDING_EXIT_RANGE
    if NOTHING_PENDING_EXIT in preview and (
        not isinstance(status, int) or isinstance(status, bool)
        or not low <= status <= high
    ):
        raise ConfigError(
            f"{at}.preview.{NOTHING_PENDING_EXIT}",
            f"must be an exit status from {low} to {high} the preview exits with when "
            "nothing is pending. ⛔ Never 0, which is the preview listing pending writes, "
            "and never a status a failure also produces -- 1 and 2 from a program that "
            "failed or a command misused, 126 and above from a shell that could not run "
            "the command or a signal -- so a failed preview is never read as nothing "
            "pending (§ 35).",
        )
    check = preview.get(NOTHING_PENDING_RUN)
    if NOTHING_PENDING_RUN in preview and (
        not isinstance(check, str) or not check.strip()
    ):
        raise ConfigError(
            f"{at}.preview.{NOTHING_PENDING_RUN}",
            "must be a non-empty command, stated whole, whose exit zero says nothing "
            "is pending (§ 35).",
        )


def _validate_live_data_sides(
    at: str, block: Block, declared: set[str], facts: Facts, choices: Block
) -> None:
    """`sides`, and the placement no deploy may perform: a write ahead of its evidence.

    ⛔ **Refused at the load rather than discovered at a deploy** that has already
    invoked the new code (§ 35). The sides are ranked by the order the surface's
    own `order` alternation is written in, which § 35 states is the order they
    fall -- a second list of them here would be free to disagree with it.
    """
    if "sides" in block:
        sides = block["sides"]
        if not isinstance(sides, dict):
            raise ConfigError(
                f"{at}.sides",
                "must be a mapping of a phase -- backup, preview, rehearse, apply -- to the "
                "side of the invocation it falls on (§ 35). Omit it where every "
                "phase falls where `order` says.",
            )
        inside = {
            path[len("sides."):]
            for path in declared
            if path.startswith("sides.") and "." not in path[len("sides."):]
        }
        for phase, side in sides.items():
            if phase not in inside:
                raise ConfigError(
                    f"{at}.sides.{phase}",
                    "is a phase § 35 does not declare under `sides`, so it is a "
                    "placement nothing performs. The phases it declares are: "
                    f"{', '.join(sorted(inside))}.",
                )
            _validate_a_side(
                f"{at}.sides.{phase}", side, facts, choices,
                f"deploy.live_data_step.sides.{phase}",
            )
        if "backup" in sides and backup_absent(block) is not None:
            raise ConfigError(
                f"{at}.sides.backup",
                "places a backup this step states it does not take, which is a "
                "placement of nothing (§ 35). Omit its side.",
            )
        for phase in LIVE_DATA_OPTIONAL:
            if phase in sides and phase not in block:
                raise ConfigError(
                    f"{at}.sides.{phase}",
                    f"places a {phase} this step does not state, which is a "
                    f"placement of nothing (§ 35). State `{phase}`, or omit its side.",
                )
    rank = vocabulary(
        facts, "deploy.live_data_step.order",
        "which side of the invocation a live data step falls on",
    )
    # ⛔ A chosen side is held under **every** value its choice allows, not only
    # the default: a run may take any of them, and a placement one of them would
    # run backwards is a deploy the go could license and no rail could perform.
    names = sorted(set(live_data_side_choices(block).values()))
    for taken in itertools.product(
        *(_walked(as_block(choices[name])["values"]) for name in names)
    ):
        values = dict(zip(names, taken))
        placed = live_data_sides(live_data_resolved(block, values))
        under = (
            " when the run chooses "
            + ", ".join(f"{name}={value}" for name, value in values.items())
            if values
            else ""
        )
        previous = None
        for phase in LIVE_DATA_PHASES:
            side = placed[phase]
            if side is None:
                continue
            if previous is not None and rank.index(as_text(side)) < rank.index(
                as_text(placed[previous])
            ):
                raise ConfigError(
                    f"{at}.sides.{phase}",
                    f"puts the {phase} {side}, ahead of the {previous} it follows "
                    f"({placed[previous]}){under}. ⛔ A write is never reached before "
                    "its own verified backup, nor before its own rehearsal, whatever "
                    "the placement, and an order a deploy could not perform is "
                    "refused here rather than discovered after the invocation (§ 35).",
                )
            previous = phase


# § 34's one capture, and the one name in this module that is a *grammar* rather
# than a value a project states. ⛔ A literal here rather than read off the
# surface, because there is nothing on the surface for it to be read off: the
# capture's name is not a key, not a default and not a member of an alternation,
# and the surface states it in the prose of the key it belongs to -- which is
# § 33's position for its own `none`, said there for the same reason. ⚠️ What
# holds the two together is the suite, which asserts the surface's own example
# pattern carries this name.
VERSION_CAPTURE = "version"


def _validate_release(data: Block, facts: Facts) -> None:
    """§ 34's `files` entries, which no marker on the surface can reach.

    The carrier's own alternation and the requiredness of the keys beside it are
    marked and answered before this runs; what each entry of the list has to
    *be* is here, which is the division §§ 31, 32 and 33 already have.

    ⛔ **Every arm refuses rather than skipping**, and the direction is the one
    this facet exists for: a file whose edit a reader could not make sense of is
    a file a release either leaves at the old version or rewrites by a rule
    nobody stated -- and the half-bumped tree that follows is what every later
    reader believes.
    """
    if _get(data, "release.carrier") != "list":
        # ⛔ The complement is **not** silence: a key stated beside `none` is
        # refused below rather than ignored, by the same rule § 33 states for a
        # key an invocation shape never reads. A file list under a carrier that
        # reads none is a release somebody configured and nothing performs.
        stated = [
            key
            for key in ("files", "publishes_packages", "changelog_ci_owned", "development",
                        "announce")
            if _states(_get(data, "release"), key)
        ]
        if stated:
            raise ConfigError(
                f"release.{stated[0]}",
                "is stated while `release.carrier` is "
                f"{_get(data, 'release.carrier')!r}, which reads none of it "
                "(§ 34). A project that cuts no release states the carrier and "
                "its reason; one that does states the carrier as `list`.",
            )
        return

    kinds = vocabulary(facts, "release.files.kind", "a version-carrying file's edit")
    # ⛔ Read off the surface's own entry fence rather than listed here, which is
    # the division § 33's entry walk already has: a key added to that fence is
    # accepted with no edit in this module, and a literal here would be a second
    # statement of the fence free to disagree with it.
    prefix = "release.files."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            "release.files",
            "the surface declares no key under this one, so an entry could be "
            "held to nothing. § 34 states the entry's keys in a fence of its own, "
            "and a surface that has lost it is refused rather than read as "
            "permitting anything.",
        )
    files = _get(data, "release.files")
    if not isinstance(files, list) or not files:
        raise ConfigError(
            "release.files",
            "must be a non-empty, ordered list of the files that carry a version "
            "(§ 34). A project whose files carry none states `carrier: none` with "
            "its reason, which is a different fact from an empty list.",
        )
    ci_owned = _get(data, "release.changelog_ci_owned")
    seen_paths: dict[str, int] = {}
    for index, entry in enumerate(files):
        where = f"release.files[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                "must be a mapping; an entry states at least the file and which "
                "edit it takes (§ 34).",
            )
        for stated_key in entry:
            if stated_key not in declared:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 34 does not declare on a version-carrying file, so "
                    "it is a fact about the file that nothing reads. The keys it "
                    f"declares are: {', '.join(sorted(declared))}.",
                )
        path = entry.get("path")
        if not isinstance(path, str) or not path.strip():
            raise ConfigError(
                f"{where}.path",
                "required, and a non-empty string (§ 34). It is the file the "
                "version is written in, relative to the code root.",
            )
        if path in seen_paths:
            raise ConfigError(
                f"{where}.path",
                f"is {path!r}, which release.files[{seen_paths[path]}] already "
                "names (§ 34). Two entries over one file are two edits whose "
                "order decides the result, and the second reads the first's "
                "output rather than the file the project described.",
            )
        seen_paths[path] = index
        kind = entry.get("kind")
        if kind is None:
            raise ConfigError(f"{where}.kind", "required (§ 34).")
        if kind not in kinds:
            raise ConfigError(
                f"{where}.kind",
                f"is {kind!r}; the surface states {' | '.join(kinds)}.",
            )
        # ⛔ Both directions, per key, which is § 33's rule for the same shape: a
        # key the kind needs and the entry does not state, and a key the entry
        # states and the kind never reads. The second is how a project comes to
        # carry a `pattern` beside a changelog -- a fact nothing reads, written
        # where a reader would expect it to be.
        for key, read_by in (("pattern", {"regex"}), ("replace", {"regex"})):
            if key in entry and kind not in read_by:
                raise ConfigError(
                    f"{where}.{key}",
                    f"is stated beside `kind: {kind}`, which never reads it "
                    f"(§ 34). It is read by {' and '.join(sorted(read_by))}.",
                )
            if kind in read_by and key not in entry:
                raise ConfigError(
                    f"{where}.{key}", f"required where `kind` is {kind!r} (§ 34)."
                )
            stated_text = entry.get(key)
            if key in entry and (
                not isinstance(stated_text, str) or not stated_text.strip()
            ):
                raise ConfigError(
                    f"{where}.{key}", "must be a non-empty string (§ 34)."
                )
        if kind == "regex":
            # ⛔ The capture is what the role reads the version it is replacing
            # out of, and § 34 makes a pattern without one refused where it is
            # written: a pattern that matches without capturing leaves the role
            # able to write a version and unable to say which one it replaced.
            # ⚠️ Compiled, because an unparsable expression is a release that
            # stops at the first file rather than at the load.
            try:
                compiled = re.compile(as_text(entry["pattern"]))
            except re.error as broken:
                raise ConfigError(
                    f"{where}.pattern",
                    f"is not a regular expression this reader can compile: "
                    f"{broken}. A pattern that cannot be compiled stops the "
                    "release at the file it names rather than at the load (§ 34).",
                ) from None
            if VERSION_CAPTURE not in compiled.groupindex:
                raise ConfigError(
                    f"{where}.pattern",
                    f"carries no `{VERSION_CAPTURE}` capture (§ 34). It is the "
                    "only thing the role learns about this project's scheme, and "
                    "a pattern matching the version without capturing it leaves "
                    "the role unable to say which version it replaced.",
                )
        if kind == "changelog" and ci_owned:
            raise ConfigError(
                f"{where}.kind",
                "is `changelog` while `release.changelog_ci_owned` is true, which "
                "is a project asking for a file to be written and declaring that "
                "it may not be (§ 34). Refused here rather than met with a "
                "version already spent.",
            )
        # ⛔ Boolean, and read for neither truth nor presence -- § 1's rule for
        # `code_root_runs_nothing`. Read as truthy, `false` spelled as a word
        # would make a required file optional; read as presence, the key written
        # `false` would do it too.
        #
        # ⚠️ **Absent is the strict reading, and that value is § 34's prose rather
        # than a marker**: the key's parent is a list, so there is no path a
        # default marker could hang on -- § 33's position for its own `none`, in
        # the same place and for the same reason. What this module performs is
        # therefore a value the surface states, which is said here so that a
        # reader can tell it from a default this module chose.
        if "optional" in entry and not isinstance(entry["optional"], bool):
            raise ConfigError(
                f"{where}.optional",
                f"is {entry['optional']!r}; it must be `true` or `false` written "
                "as a boolean (§ 34). A word read as truthy would make a file the "
                "release depends on one it is free to skip.",
            )
    for key in ("publishes_packages", "changelog_ci_owned"):
        value = _get(data, f"release.{key}")
        if not isinstance(value, bool):
            raise ConfigError(
                f"release.{key}",
                f"is {value!r}; it must be `true` or `false` written as a boolean "
                "(§ 34). Each decides what the role does rather than what it "
                "reads, so a word read as truthy would move the ask or the "
                "changelog without anything saying so.",
            )
    _validate_release_development(data, facts)
    _validate_release_announce(data, facts)


RELEASE_ANNOUNCE = "release.announce"
ANNOUNCED_VERSION = "{version}"


def _validate_release_announce(data: Block, facts: Facts) -> None:
    block = _get(data, RELEASE_ANNOUNCE)
    if block is None:
        return
    if not isinstance(block, dict):
        raise ConfigError(RELEASE_ANNOUNCE, "must be a mapping (§ 34), or be left out where a "
                                            "release is announced to nobody.")
    prefix = f"{RELEASE_ANNOUNCE}."
    declared = {path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)}
    images = block.get("images")
    if "images" in block and not isinstance(images, dict):
        raise ConfigError(f"{prefix}images", "must be a mapping stating `command` and `dir` (§ 34).")
    inner = as_block(images)
    for key in [*block, *(f"images.{one}" for one in inner)]:
        if key not in declared:
            raise ConfigError(f"{prefix}{key}", "is a key § 34 does not declare on this block. The "
                              f"keys it declares are: {', '.join(sorted(declared))}.")
    tag = block.get("tag")
    if not isinstance(tag, str) or tag.count(ANNOUNCED_VERSION) != 1 or tag.split() != [tag]:
        raise ConfigError(f"{prefix}tag", f"is {tag!r}; it must be the tag's text with "
                          f"`{ANNOUNCED_VERSION}` in it once and no blank (§ 34).")
    if "page" in block and not isinstance(block["page"], bool):
        raise ConfigError(f"{prefix}page", f"is {block['page']!r}; it must be `true` or `false` "
                          "written as a boolean (§ 34).")
    shown = "readme" in block or block.get("page") is True
    if "images" in block and not shown:
        raise ConfigError(f"{prefix}images", "needs `readme` or `page` beside it: the images would "
                                             "be shown nowhere (§ 34).")
    if not shown:
        raise ConfigError(RELEASE_ANNOUNCE, "states no part, so nothing would be announced (§ 34). "
                                            "State `readme` or `page`, or leave the block out.")
    if "images" in block:
        command = inner.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(f"{prefix}images.command", "required, and a non-empty command (§ 34).")
    changelogs = [entry for entry in as_blocks(_get(data, "release.files"))
                  if entry.get("kind") == "changelog"]
    if "changelog" in block and changelogs:
        raise ConfigError(f"{prefix}changelog", "is stated beside a changelog in `release.files`, "
                                                "which is the one read (§ 34).")
    if "changelog" not in block and not changelogs:
        raise ConfigError(f"{prefix}changelog", "required where `release.files` names no changelog: "
                                                "the texts are taken from its entry (§ 34).")
    for key, value in (("readme", block.get("readme")), ("changelog", block.get("changelog")),
                       ("images.dir", inner.get("dir"))):
        owed = key in block or (key == "images.dir" and "images" in block)
        if owed and not _path_inside(value):
            raise ConfigError(f"{prefix}{key}", f"is {value!r}; it must be a path inside the code "
                              "root, relative to it (§ 34).")


def _path_inside(value: Value) -> bool:
    if not isinstance(value, str) or not value.strip() or os.path.isabs(value):
        return False
    return os.path.normpath(value) == value.rstrip("/") and value.split("/")[0] not in ("..", ".")


def _validate_release_development(data: Block, facts: Facts) -> None:
    """§ 34's `development`, the one key under `release` that may go unstated.

    ⛔ **Absent is admitted and every stated form is held**, the rule `box_diagrams`
    has for the same reason: the key arrived after every configuration had been
    written, so requiring it would refuse each of them, while a block that *is*
    stated and could not be read is a post-cut step somebody turned on and
    nothing performs. ⚠️ `next` is held to its alternation by the generic rule;
    what is here is the shape no marker reaches.
    """
    block = _get(data, "release.development")
    if block is None:
        return
    if not isinstance(block, dict):
        raise ConfigError(
            "release.development",
            "must be a mapping stating `suffix` and `next` (§ 34), or be left out "
            "where a cut is followed by no development version.",
        )
    prefix = "release.development."
    own = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    for stated_key in block:
        if stated_key not in own:
            raise ConfigError(
                f"release.development.{stated_key}",
                "is a key § 34 does not declare on this block, so it is a fact "
                "about the development version that nothing reads. The keys it "
                f"declares are: {', '.join(sorted(own))}.",
            )
    for needed in sorted(own):
        if needed not in block:
            raise ConfigError(
                f"release.development.{needed}",
                "required once the block is stated (§ 34). The block may be left "
                "out whole; stated, it says what marks a development version and "
                "where the next version comes from.",
            )
    suffix = block.get("suffix")
    if not isinstance(suffix, str) or not suffix.strip():
        raise ConfigError(
            "release.development.suffix",
            f"is {suffix!r}; it must be a non-empty string (§ 34). A development "
            "version with no suffix is the release it follows, which is the "
            "confusion the step exists to remove.",
        )


def _validate_verify(data: Block) -> None:
    """§ 41's block, whose shape no marker on the surface can reach.

    The carrier's own alternation and the requiredness of the keys beside it are
    marked and answered before this runs; what the keys have to *be* is here,
    which is the division §§ 31, 32, 33 and 34 already have.

    ⚠️ **It takes no surface facts, unlike § 34's**, and the reason is that this
    facet declares no key *inside a list*: every key it has sits at a path a
    marker reaches, so what is left here is the relation between keys and the
    type of a value. A parameter for facts nothing reads would read as a surface
    this arm consulted.

    ⛔ **Three rules, and each is a judgement that would otherwise read as
    taken.** A target name no `deploy` entry carries is a judgement aimed at an
    environment this project does not have; a breakpoint written as a name is a
    device class standing in for a width it may not be; and a `list` carrier on a
    project stating `deploy: []` describes a judgement against nothing at all.
    """
    carrier = _get(data, "verify.carrier")
    if carrier != "list":
        # ⛔ The complement is **not** silence, by § 34's rule for the same shape:
        # an `identity` mapping under a carrier that reads none is a judgement
        # somebody configured and nothing performs.
        stated = [
            key
            for key in ("identity", "baseline", "breakpoints")
            if _states(_get(data, "verify"), key)
        ]
        # ⚠️ `browser` is marked with a default of `{}`, which lands on the key
        # whether the project wrote it or not, so only an instrument stated is a
        # judgement configured beside an absent carrier.
        if _get(data, "verify.browser"):
            stated.append("browser")
        if stated:
            raise ConfigError(
                f"verify.{stated[0]}",
                f"is stated while `verify.carrier` is {carrier!r}, which reads "
                "none of it (§ 41). A project that judges nothing on a target "
                "states the carrier and its reason; one that does states the "
                "carrier as `list`.",
            )
        return

    # ⛔ Refused against **both** keys, which is the pairing § 31 has with § 16 one
    # facet over: the names `identity` is keyed on are a target's, and a project
    # with no target has nothing for a criterion to be measurable on either.
    targets = _get(data, "deploy")
    if not targets:
        raise ConfigError(
            "verify.carrier",
            "is `list` while `deploy` is empty (§ 41). There is no target for "
            "`verify.identity` to be keyed on and nothing for a criterion to be "
            "measurable on, so the configuration describes a judgement against "
            "nothing. A project that deploys by hand and accepts by hand states "
            "`carrier: none` with its reason.",
        )
    named = [
        target_name
        for entry in _walked(targets)
        if isinstance(entry, dict) and isinstance(target_name := entry.get("name"), str)
    ]

    identity = _get(data, "verify.identity")
    if not isinstance(identity, dict) or not identity:
        raise ConfigError(
            "verify.identity",
            "must be a non-empty mapping from a `deploy` target's own `name` to "
            "the command that prints the commit that target serves (§ 41). A "
            "project judging nothing on any of its targets states "
            "`carrier: none` with its reason, which is a different fact from an "
            "empty mapping.",
        )
    for target, command in identity.items():
        # ⛔ Held to § 33's list and never to a root of it: a target names its own
        # repository, so which repository the command runs in is read off the
        # entry rather than stated again here.
        if target not in named:
            raise ConfigError(
                f"verify.identity.{target}",
                "names no `deploy` target of this project, so the command would "
                "read a commit from an environment nothing here reaches (§ 41). "
                f"The targets it states are: {', '.join(repr(n) for n in named)}.",
            )
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"verify.identity.{target}",
                "must be a non-empty string: the whole command that prints the "
                "commit this target serves, read off a file inside it (§ 41).",
            )

    baseline = _absent_as(_get(data, "verify.baseline"), {})
    if not isinstance(baseline, dict):
        raise ConfigError(
            "verify.baseline",
            "must be a mapping stating the ref the comparison calls before and "
            "the durable path both sides are built under (§ 41).",
        )
    for key in ("ref", "harness"):
        value = baseline.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"verify.baseline.{key}",
                "required, and a non-empty string (§ 41).",
            )

    breakpoints = _get(data, "verify.breakpoints")
    if not isinstance(breakpoints, list):
        raise ConfigError(
            "verify.breakpoints",
            "must be a list of the widths a handover may name (§ 41). `[]` is "
            "the statement that none may be named, which is a project whose "
            "handover says nothing about geometry.",
        )
    seen: dict[int, int] = {}
    for index, width in enumerate(breakpoints):
        where = f"verify.breakpoints[{index}]"
        # ⛔ A boolean is an integer in this language and is refused by name, for
        # § 34's reason on `optional` read the other way round: `true` written
        # where a width belongs would be accepted as the width 1.
        if isinstance(width, bool) or not isinstance(width, int):
            raise ConfigError(
                where,
                f"is {width!r}; a breakpoint is a **width** and never a name "
                "(§ 41). A name reads like a device class and is not one, so a "
                "handover keyed on it would be about whatever that name meant "
                "when somebody wrote it.",
            )
        if width <= 0:
            raise ConfigError(
                where, f"is {width!r}; a width is a positive number (§ 41)."
            )
        if width in seen:
            raise ConfigError(
                where,
                f"is {width}, which verify.breakpoints[{seen[width]}] already "
                "names (§ 41). One width named twice is one width, and a "
                "handover reading the list would offer it twice.",
            )
        seen[width] = index

    _validate_browser(data, sorted(identity))


# The one shape an origin has here: a scheme a browser drives, a host and an
# optional port. ⛔ No path, query or fragment, since an origin carrying one is a
# page; and no userinfo, since `user:value@` is a credential written into the URL.
ORIGIN = re.compile(r"^https?://[A-Za-z0-9.-]+(?::[0-9]+)?$")

# The places a gate's credential is written into a command: a header flag, a
# basic-auth flag and a URL's userinfo. ⛔ Each value there is a `$` reference to
# the variable or it is a literal, whatever its shape -- the one a header carries
# need look like nothing the boundary grammar knows.
GATE_VALUES = (
    re.compile(r"""(?:^|\s)(?:-H|--header)(?:\s+|=)['"]?[A-Za-z0-9_-]+:\s*(?P<value>[^'"\s]+)"""),
    re.compile(r"""(?:^|\s)(?:-u|--user)(?:\s+|=)['"]?[^:\s'"]+:(?P<value>[^'"\s@]+)"""),
    re.compile(r"://[^/\s:@]+:(?P<value>[^/\s@]+)@"),
)


def _literal_gate_values(text: str) -> list[str]:
    """Every header, basic-auth or userinfo value in text that is not a `$` reference."""
    return [
        match.group(0).strip()[:40] + "..."
        for pattern in GATE_VALUES
        for match in pattern.finditer(text)
        if not str(match.group("value")).startswith("$")
    ]

# The keys one target's instrument states (§ 41), and the ones it must.
BROWSER_KEYS = ("launch", "origin", "allowed", "gate")
BROWSER_REQUIRED = ("launch", "origin", "allowed")


def _validate_browser(data: Block, judged: list[str]) -> None:
    """§ 41's `browser`: per judged target, how a screenshot reading reaches it.

    ⛔ **The credential is named and never valued.** § 14 holds every credential
    out of every configured value, so `gate.credential` is a variable name. A
    credential's shape anywhere in the block is refused through the boundary
    carrier's own grammar rather than a copy of it here, which would be a second
    grammar free to disagree with the one that runs.
    """
    browser = _absent_as(_get(data, "verify.browser"), {})
    if not isinstance(browser, dict):
        raise ConfigError(
            "verify.browser",
            "must be a mapping from a judged target's own `name` to the instrument "
            "a screenshot reading on it is taken with (§ 41). `{}` states none.",
        )
    inherited = _get(data, "environment.inherits")
    for target, entry in browser.items():
        where = f"verify.browser.{target}"
        if target not in judged:
            raise ConfigError(
                where,
                "names no target `verify.identity` judges on, so no pass would take "
                "the reading (§ 41). The targets it judges on are: "
                f"{', '.join(repr(name) for name in judged)}.",
            )
        if not isinstance(entry, dict):
            raise ConfigError(
                where, "must be a mapping stating `launch`, `origin` and `allowed` (§ 41)."
            )
        stray = sorted(key for key in entry if key not in BROWSER_KEYS)
        if stray:
            raise ConfigError(
                f"{where}.{stray[0]}",
                f"is no key of a target's instrument; § 41 states {', '.join(BROWSER_KEYS)}.",
            )
        for key in BROWSER_REQUIRED:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(f"{where}.{key}", "required, and a non-empty string (§ 41).")
        # ⚠️ The gate's variable is scanned as the reference it is, `$NAME`: read
        # bare, a name assigned to `credential` is the grammar's own false
        # positive, while a token's shape written there is still found.
        scanned: Block = dict(entry)
        gate_stated = entry.get("gate")
        if isinstance(gate_stated, dict) and isinstance(gate_stated.get("credential"), str):
            scanned["gate"] = {**gate_stated, "credential": f"${gate_stated['credential']}"}
        found = credentials(_dump_yaml({target: scanned}, allow_unicode=True))
        found += [
            f"`{key}` writes a gate value that is no `$` reference: {where_found}"
            for key in ("launch", "allowed")
            for where_found in _literal_gate_values(str(entry[key]))
        ]
        if found:
            raise ConfigError(
                where,
                "carries a credential's shape, which § 14 holds out of every configured "
                "value: the gate's credential is named by `gate.credential` and read from "
                f"the environment, never written here (§ 41). Found: {'; '.join(found)}.",
            )
        origin = str(entry["origin"]).strip()
        if not ORIGIN.match(origin):
            raise ConfigError(
                f"{where}.origin",
                f"is {origin!r}; an origin is `http://` or `https://`, a host and an optional "
                "port, with no userinfo, path, query or fragment (§ 41).",
            )
        gate = entry.get("gate")
        if gate is None:
            continue
        if not isinstance(gate, dict) or set(gate) != {"credential"}:
            raise ConfigError(
                f"{where}.gate",
                "must be a mapping stating `credential` alone: the name of the variable "
                "the gate's credential is read from (§ 41).",
            )
        # ⚠️ One rule answers both a value and an unlisted name: `inherits` is
        # required and holds variable names only, so a string it lists is a name.
        name = gate["credential"]
        if not isinstance(name, str) or name not in as_list(inherited):
            raise ConfigError(
                f"{where}.gate.credential",
                f"is {name!r}, which is no variable `environment.inherits` lists. The "
                "credential is named and never valued, and it reaches the run through the "
                "environment, so this key carries a variable the project states it hands a "
                "role (§ 14, § 41).",
            )


def _one_root(root: str) -> str:
    """One key per project for § 37's list, however the root was spelled.

    ⛔ **A lexical comparison is not this rule.** `os.path.normpath` closes the
    four spellings the first form of the arm above was written for and ⚠️
    **three more were measured accepted after it**: a root and a symlink to it,
    the same root in another case on a case-insensitive filesystem -- which is
    macOS's default -- and a leading `//`, which POSIX requires `normpath` to
    preserve. Each is one project read twice and billed twice, which is the
    arm's own stake.

    ⛔ **So where the root is there, the filesystem answers**: a device and an
    inode are what *same directory* means, and they are the only test that
    closes all three at once -- `realpath` closes the symlink and misses the
    case, and `normcase` is the identity function on this platform.

    ⚠️ **Where the root is not there, the answer is lexical and the leading `//`
    is collapsed with it.** A path that does not resolve cannot be stat-ed, and
    refusing it here would be this reader checking that a root exists, which is
    `load`'s `check_paths` question and not this one. ⛔ **The consequence is
    stated rather than left to be found**: two spellings of one *absent* root
    still collide lexically, and two spellings a filesystem would call one
    directory are caught only on a machine where that directory is present. A
    configuration is therefore refused on the machine the period would have been
    assembled on, which is the machine whose answer is the one that matters.
    """
    try:
        at = os.stat(root)
    except OSError:
        # ⚠️ Two leading separators and no more: POSIX reserves that spelling and
        # `normpath` preserves it, so `//a-project` and `/a-project` survive as
        # two keys unless the leading run is collapsed first. Three or more were
        # already collapsed, which is why only this one arm was measured open.
        return os.path.normpath("/" + root.lstrip("/"))
    return f"{at.st_dev}:{at.st_ino}"


def _documents_entries(facet: Block, key: str, facts: Facts) -> set[str]:
    """The keys § 38 declares on a member of one of its lists.

    ⛔ Read off the surface's own entry fence rather than listed here, which is
    the division § 33's and § 34's entry walks already have: a key added to that
    fence is accepted with no edit in this module, and a literal here would be a
    second statement of the fence free to disagree with it.
    """
    prefix = f"documents.{key}."
    declared = {
        path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)
    }
    if not declared:
        raise ConfigError(
            f"documents.{key}",
            "the surface declares no key under this one, so an entry could be "
            "held to nothing. § 38 states each list's entry keys in a fence of "
            "its own, and a surface that has lost it is refused rather than read "
            "as permitting anything.",
        )
    return declared


def _a_document(value: Value, where: str, what: str, section: str = "§ 38") -> str:
    """One path a § 38 row names, or a refusal naming what the value is for.

    ⛔ **Four arms and not one**, because a project reaches each of them by a
    different mistake and a single message would name the wrong one three times
    out of four. ⚠️ **Measured on this facet's own plants**: with absence, a
    container and a blank collapsed into one branch, three plants shared one
    refusal -- so the suite asserted one arm three times and reported two arms
    it had never exercised.

    ⚠️ **The section is a parameter because two facets state the same path
    rule**: § 39's corpus globs are repository-relative for § 38's stated reason
    and are held by these four arms, so a citation fixed at `§ 38` would send a
    project reading a § 39 refusal to the wrong section -- and a second copy of
    the four arms is what parameterising one word avoids.
    """
    if value is None:
        raise ConfigError(where, f"required ({section}): {what}")
    if not isinstance(value, str):
        raise ConfigError(
            where,
            f"is {type(value).__name__}, where {section} states a path: {what}. A "
            "container written here is a fact with a shape nothing reads.",
        )
    if not value.strip():
        raise ConfigError(
            where,
            f"is written blank ({section}): {what}. An empty value is not an "
            "absent one -- it reads as a path and matches no file.",
        )
    if value != value.strip():
        raise ConfigError(
            where,
            f"is {value!r}, which carries surrounding whitespace ({section}). A "
            "path that only looks like another path matches no file and is "
            "reported as a document that is not there.",
        )
    if os.path.isabs(value):
        raise ConfigError(
            where,
            f"is {value!r}, which is absolute ({section}). Every path here is "
            "relative to the code root: an absolute one names a place on one "
            "machine and is unreadable on every other.",
        )
    return value


def _validate_documents(data: Block, facts: Facts) -> None:
    """§ 38's three lists, which no marker on the surface can reach.

    The carrier's own alternation and the requiredness of the keys beside it are
    marked and answered before this runs; what each member of each list has to
    *be* is here, which is the division §§ 31, 32, 33 and 34 already have.

    ⛔ **Every arm refuses rather than skipping**, and the direction is the one
    this facet exists for: a row nobody could read is a document held to nothing
    while the run that holds it stays green -- which is the state the governed
    set's own completeness rule exists against, one level down.
    """
    # ⛔ Before the carrier's arms: a project governing no document still has its rules files
    # carried by every session, so the two figures are held under either carrier.
    _validate_rules_files(data)
    carrier = _get(data, "documents.carrier")
    if carrier != "list":
        # ⛔ The complement is **not** silence: a key stated beside `none` is
        # refused rather than ignored, the rule § 33 and § 34 already state. A
        # graph under a carrier that reads none is a set of documents somebody
        # governed and nothing holds.
        # ⛔ `budget` excepted: a project governing no document may still hold the
        # always-loaded total, and its own validator says what it may carry there.
        # `rules_files` too, which is read whatever the carrier.
        stated = [
            key
            for key in (
                "files", "entry_points", "graph", "forbidden", "quoted", "box_diagrams",
                "exempt_targets", "copied_words",
            )
            if _states(_get(data, "documents"), key)
        ]
        if stated:
            raise ConfigError(
                f"documents.{stated[0]}",
                f"is stated while `documents.carrier` is {carrier!r}, which reads "
                "none of it (§ 38). A project that governs no document states the "
                "carrier and its reason; one that does states the carrier as "
                "`list`.",
            )
        _validate_budget(data, facts, governs=False)
        return

    for key in ("files", "entry_points"):
        value = _get(data, f"documents.{key}")
        if not isinstance(value, list):
            raise ConfigError(
                f"documents.{key}",
                "must be a list of globs relative to the code root (§ 38). One "
                "glob written as a bare string is a list of one and is written "
                "as such, so that a second can be added without changing shape.",
            )
        # ⛔ The empty list is its own arm and not a spelling of the one above:
        # § 38 makes `carrier: none` how a project says nothing is governed, so
        # `[]` is a project that governs documents and matched none of them --
        # a check that never fires while reading as one that does.
        if not value:
            raise ConfigError(
                f"documents.{key}",
                "carries no glob (§ 38), so the governed set is empty and every "
                "check over it passes for a reason that has nothing to do with "
                "the documents. A project that governs none states "
                "`carrier: none` with its reason instead.",
            )
        for index, glob in enumerate(value):
            _a_document(glob, f"documents.{key}[{index}]", "a glob a document matches")

    # ⛔ The one key of the block that may be omitted, and omitting it exempts
    # nothing -- the strict direction (§ 38). Stated, it is held to the shape
    # the globs above are, `[]` included: an empty list exempts nothing too.
    exempt = as_block(_get(data, "documents")).get("exempt_targets")
    if "exempt_targets" in as_block(_get(data, "documents")):
        if not isinstance(exempt, list):
            raise ConfigError(
                "documents.exempt_targets",
                "must be a list of globs relative to the code root (§ 38), each a "
                "link target the build produces rather than the index holds. One "
                "glob is a list of one.",
            )
        for index, glob in enumerate(exempt):
            _a_document(
                glob, f"documents.exempt_targets[{index}]", "a glob a link target matches"
            )

    # ⛔ Omittable as `exempt_targets` is, and omitting it turns the copy report
    # off rather than defaulting a length (§ 38). Stated, it is a whole number of
    # words, two at least: a run of one word is every word two documents share.
    if "copied_words" in as_block(_get(data, "documents")):
        copied = as_block(_get(data, "documents")).get("copied_words")
        if isinstance(copied, bool) or not isinstance(copied, int) or copied < 2:
            raise ConfigError(
                "documents.copied_words",
                f"is {copied!r}, where § 38 states a whole number of words, at least "
                "2: the fewest consecutive words two governed documents must share "
                "for the copy report to name the run. Leave the key out to turn the "
                "report off.",
            )

    graph = _get(data, "documents.graph")
    if not isinstance(graph, list):
        raise ConfigError(
            "documents.graph",
            "must be a list, one entry per governed document (§ 38). A mapping "
            "keyed on the document would make the row's own path a key, and § 38 "
            "states the path as a key *of* the row so that a row with no "
            "document is a refusal rather than an unnameable entry.",
        )
    if not graph:
        raise ConfigError(
            "documents.graph",
            "carries no row (§ 38). `graph: []` reads as a project that governs "
            "documents and has not written its rows yet, which is the state this "
            "facet most needs to tell apart from `carrier: none` -- and every "
            "governed document would then be undeclared.",
        )
    declared = _documents_entries(as_block(_get(data, "documents")), "graph", facts)
    rows: dict[str, int] = {}
    for index, entry in enumerate(graph):
        where = f"documents.graph[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                "must be a mapping; an entry states the document and the two "
                "edges that run from it (§ 38).",
            )
        for stated_key in entry:
            if stated_key not in declared:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 38 does not declare on a graph row, so it is a "
                    "fact about the document that nothing reads. The keys it "
                    f"declares are: {', '.join(sorted(declared))}.",
                )
        document = _a_document(
            entry.get("document"), f"{where}.document", "the document this row is about"
        )
        if document in rows:
            raise ConfigError(
                f"{where}.document",
                f"is {document!r}, which documents.graph[{rows[document]}] already "
                "names (§ 38). Two rows over one document are two statements of "
                "one row, and which of them is enforced is decided by their order "
                "rather than by the project.",
            )
        rows[document] = index
        if "named_as" in entry:
            named_as = entry["named_as"]
            if not isinstance(named_as, str) or not named_as.strip():
                raise ConfigError(
                    f"{where}.named_as",
                    "must be a non-empty expression where it is stated at all "
                    "(§ 38). A row omits the key to be matched by its path; one "
                    "stating it blank is matched by nothing and every edge to it "
                    "reads as dropped.",
                )
            try:
                re.compile(named_as)
            except re.error as exc:
                raise ConfigError(
                    f"{where}.named_as",
                    f"is not a usable expression ({exc}), so a mention of this "
                    "document could never be recognised (§ 38). Refused here "
                    "rather than met with a check that silently matches nothing.",
                ) from None
        for key in ("may_name", "derived_from"):
            if key not in entry:
                raise ConfigError(
                    f"{where}.{key}",
                    "required (§ 38). An omitted row is not an empty one, and not "
                    "a null one either: `[]` is a document that may name nothing "
                    "at all, `null` is an edge this project does not enforce "
                    "here, and an omission would read as whichever the reader "
                    "guessed.",
                )
            edges = entry[key]
            # ⛔ `null` is admitted on the enforced edge alone, and the
            # asymmetry is the facet's own: a project may decline to enforce
            # what a document names, and a derivation record that declined to
            # say anything would leave § 38's completeness rule with nothing to
            # be about.
            if edges is None and key == "may_name":
                continue
            if not isinstance(edges, list):
                raise ConfigError(
                    f"{where}.{key}",
                    "must be a list of documents, `[]` where there are none"
                    + (", or `null` where the edge is not enforced here" if
                       key == "may_name" else "")
                    + " (§ 38).",
                )
            seen: set[str] = set()
            for at, edge in enumerate(edges):
                named = _a_document(
                    edge, f"{where}.{key}[{at}]", "a document this row names"
                )
                if named == document:
                    raise ConfigError(
                        f"{where}.{key}[{at}]",
                        f"is {named!r}, which is the row's own document (§ 38). A "
                        "document is not an edge to itself: under `derived_from` "
                        "that is a one-node cycle, and under `may_name` it is a "
                        "rule every document satisfies by carrying its own name.",
                    )
                if named in seen:
                    raise ConfigError(
                        f"{where}.{key}[{at}]",
                        f"names {named!r} twice (§ 38). The edge is stated or it is "
                        "not; a repeat says nothing a reader could act on.",
                    )
                seen.add(named)

    # ⛔ Both directions over the row set, which is the facet's own rule applied
    # to its configuration: an edge naming a document no row declares is a row
    # about a document outside the graph, and the governed-set check one level
    # down would then report that document as undeclared while this row reads
    # as covering it.
    for index, entry in enumerate(graph):
        for key in ("may_name", "derived_from"):
            for at, edge_named in enumerate(_walked(as_block(entry)[key])):
                if not isinstance(edge_named, str) or edge_named not in rows:
                    raise ConfigError(
                        f"documents.graph[{index}].{key}[{at}]",
                        f"names {edge_named!r}, which no row of this graph declares "
                        "(§ 38). Every governed document is a declared node, so an "
                        "edge to one that is not declared is an edge out of the "
                        "graph -- and the document it points at is held to nothing.",
                    )

    # ⛔ Acyclic, and the cycle is **named** rather than reported as a count: a
    # project told its derivation record has a cycle in it has to find which
    # documents, and the walk already knows.
    cycle = _derivation_cycle(
        {
            as_text(as_block(row)["document"]): as_texts(as_block(row)["derived_from"])
            for row in graph
        }
    )
    if cycle:
        raise ConfigError(
            "documents.graph",
            "records a cycle in `derived_from`: "
            + " -> ".join(cycle)
            + ". Content cannot flow in a circle (§ 38), and a cycle makes every "
            "document in it both the source and the copy.",
        )

    for key in ("forbidden", "quoted"):
        value = _get(data, f"documents.{key}")
        if not isinstance(value, list):
            raise ConfigError(
                f"documents.{key}",
                "must be a list, `[]` where the project states none (§ 38). The "
                "empty list is the statement; an omission is refused by the "
                "marker before this runs.",
            )
        declared_paths = (
            _documents_entries(as_block(_get(data, "documents")), key, facts) if value else set()
        )
        # ⚠️ **First segments**, for `_validate_deploy`'s stated reason: the fence
        # declares a block on a forbidding entry (`exempt`), so it contributes
        # `exempt.glob`, and the key an entry is held to is `exempt`.
        entry_keys = {path.split(".")[0] for path in declared_paths}
        scope = {name for name in FORBIDDEN_SCOPE if key == "forbidden" and value}
        if scope - entry_keys:
            raise ConfigError(
                f"documents.{key}",
                f"the surface declares no {', '.join(sorted(scope - entry_keys))} on "
                "a forbidding entry, which this reader holds as optional (§ 38). A "
                "surface that has lost the scope keys is refused rather than read as "
                "making them required.",
            )
        for index, entry in enumerate(value):
            where = f"documents.{key}[{index}]"
            if not isinstance(entry, dict):
                raise ConfigError(where, f"must be a mapping (§ 38).")
            for stated_key in entry:
                if stated_key not in entry_keys:
                    raise ConfigError(
                        f"{where}.{stated_key}",
                        f"is a key § 38 does not declare on a `{key}` entry. The "
                        f"keys it declares are: {', '.join(sorted(entry_keys))}.",
                    )
            if scope:
                _a_forbidding_scope(entry, where, declared_paths)
            # ⛔ Absence and a blank value are two arms, which is `_a_document`'s
            # own division one level over and for the same measured reason: a key
            # nobody wrote and a key somebody emptied are reached by different
            # mistakes, and one message names the wrong one half the time.
            for needed in sorted(entry_keys - scope):
                if needed not in entry:
                    raise ConfigError(
                        f"{where}.{needed}",
                        f"required (§ 38). Every key of a `{key}` entry is stated: "
                        "a forbidding check whose reason nobody wrote down is one "
                        "nobody can tell a false refusal from, and a quoted "
                        "sentence with no document is a check with no subject.",
                    )
                prose = entry[needed]
                if not isinstance(prose, str):
                    raise ConfigError(
                        f"{where}.{needed}",
                        f"is {type(prose).__name__}, where § 38 states prose.",
                    )
                if not prose.strip():
                    raise ConfigError(
                        f"{where}.{needed}",
                        "is written blank (§ 38), which reads as stated and says "
                        f"nothing. A `{key}` entry with an empty key is a check "
                        "whose own record of why it exists is gone.",
                    )
        if key == "quoted":
            for index, entry in enumerate(value):
                quoted_document = as_block(entry).get("document")
                if not isinstance(quoted_document, str) or quoted_document not in rows:
                    raise ConfigError(
                        f"documents.quoted[{index}].document",
                        f"is {quoted_document!r}, which no row of `graph` declares (§ 38). "
                        "A sentence quoted against a document outside the governed "
                        "set is a check over a file nothing else here reads.",
                    )

    _validate_box_diagrams(data, facts, rows)
    _validate_budget(data, facts)


def _validate_box_diagrams(data: Block, facts: Facts, rows: dict[str, int]) -> None:
    """§ 38's `box_diagrams`, the one key under `documents` that may go unstated.

    ⛔ **Absent is admitted and every stated form is held**: the key arrived after
    every configuration had been written, so requiring it would refuse each of
    them for a check none asked for -- while a block that *is* stated and could
    not be read is a diagram rule somebody turned on and nothing performs.
    """
    block = _get(data, "documents.box_diagrams")
    if block is None:
        return
    if not isinstance(block, dict):
        raise ConfigError(
            "documents.box_diagrams",
            "must be a mapping stating `held` and `exempt` (§ 38), or be left out "
            "where no diagram is held.",
        )
    declared = _documents_entries(as_block(_get(data, "documents")), "box_diagrams", facts)
    # The surface's two fences both reach under this key: the block's own two
    # keys, and the exemption entry's keys one level further down.
    own = {key for key in declared if "." not in key}
    for stated_key in block:
        if stated_key not in own:
            raise ConfigError(
                f"documents.box_diagrams.{stated_key}",
                "is a key § 38 does not declare on this block, so it is a fact "
                "about the diagrams that nothing reads. The keys it declares are: "
                f"{', '.join(sorted(own))}.",
            )
    for needed in ("held", "exempt"):
        if needed not in block:
            raise ConfigError(
                f"documents.box_diagrams.{needed}",
                "required once the block is stated (§ 38). The block may be left "
                "out whole; stated, it says whether diagrams are held and which "
                "block is exempt, `[]` where none is.",
            )
    if not isinstance(block["held"], bool):
        raise ConfigError(
            "documents.box_diagrams.held",
            f"is {block['held']!r}, where § 38 states `true` or `false`. A string "
            "here would read as turned on whatever it says.",
        )
    exempt = block["exempt"]
    if not isinstance(exempt, list):
        raise ConfigError(
            "documents.box_diagrams.exempt",
            "must be a list, `[]` where no block is exempt (§ 38).",
        )
    entry_keys = {
        key[len("exempt."):] for key in declared if key.startswith("exempt.")
    }
    for index, entry in enumerate(exempt):
        where = f"documents.box_diagrams.exempt[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(where, "must be a mapping (§ 38).")
        for stated_key in entry:
            if stated_key not in entry_keys:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 38 does not declare on an exemption. The keys it "
                    f"declares are: {', '.join(sorted(entry_keys))}.",
                )
        for needed in sorted(entry_keys):
            if needed not in entry:
                raise ConfigError(
                    f"{where}.{needed}",
                    "required (§ 38). An exemption names its document, the block "
                    "by its own text, and why -- one whose reason nobody wrote down "
                    "cannot be told from a misaligned diagram somebody silenced.",
                )
            stated = entry[needed]
            if not isinstance(stated, str) or not stated.strip():
                raise ConfigError(
                    f"{where}.{needed}",
                    "must be non-empty text (§ 38); a blank value reads as stated "
                    "and says nothing.",
                )
        document = _a_document(
            entry["document"], f"{where}.document", "the document the block is in"
        )
        if document not in rows:
            raise ConfigError(
                f"{where}.document",
                f"is {document!r}, which no row of `graph` declares (§ 38). A block "
                "exempted in a document outside the governed set is an exemption "
                "over a file this check never reads.",
            )
        try:
            re.compile(as_text(entry["block"]))
        except re.error as exc:
            raise ConfigError(
                f"{where}.block",
                f"is not a usable expression ({exc}) (§ 38). An exemption that "
                "cannot be evaluated is refused here rather than read as matching "
                "nothing.",
            ) from None


# § 38's budget subsection, cited by every refusal the budget's shape gets.
BUDGET_SECTION = "§ 38 → A document's size, held against a budget the configuration states"
# The key setup's write and the adoption check refuse a configuration without (§ 38, the
# person's ruling on issue 787). ⛔ Not refused here: the reader every role runs admits its absence.
ALWAYS_LOADED_CEILING = "documents.budget.always_loaded.tokens"

# § 11's window threshold, and what states in its place that a project wants none.
WINDOW_THRESHOLD = "context.window.save_at"


def declined_by(path: str) -> str:
    """The key that declines a `# suggested` one: its own block's `absent_reason`."""
    return f"{path.rpartition('.')[0]}.absent_reason"


WINDOW_DECLINED = declined_by(WINDOW_THRESHOLD)


def _a_size(value: Value, where: str, what: str) -> int:
    """A size the budget states: a whole number above zero, never a string or a boolean.

    ⛔ A boolean is refused although Python counts it a number: `true` written
    as a ceiling would hold every file to one line, which nobody wrote.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ConfigError(
            where,
            f"is {value!r}, where {what} is a whole number above zero ({BUDGET_SECTION}).",
        )
    return value


def _only_declared(block: Block, declared: set[str], where: str) -> None:
    """Refuse a key the surface does not declare on this part of the budget."""
    for stated_key in block:
        if stated_key not in declared:
            raise ConfigError(
                f"{where}.{stated_key}",
                f"is a key the surface does not declare here ({BUDGET_SECTION}), so it is a "
                f"size nothing reads. The keys it declares are: {', '.join(sorted(declared))}.",
            )


RULES_FILES_SECTION = "§ 38 → A rules file over its ceiling, and the split that brings it back"
RULES_FILES_KEY = "documents.rules_files"
RULES_FILES_CEILING = f"{RULES_FILES_KEY}.ceiling"
RULES_FILES_ON_DEMAND = f"{RULES_FILES_KEY}.on_demand"


def _validate_rules_files(data: Block) -> None:
    """§ 38's `rules_files`: two sizes in characters, both defaulted on the surface.

    ⛔ Held under either carrier, and a stated figure nobody could read is refused rather than
    replaced by the default: a start is refused on the ceiling, so a value read as something
    else would stop, or admit, every start of the project.
    """
    block = _get(data, RULES_FILES_KEY)
    if not isinstance(block, dict):
        raise ConfigError(RULES_FILES_KEY, "must be a mapping, or be left out where both figures "
                                           f"take their defaults ({RULES_FILES_SECTION}).")
    known = {path.rpartition(".")[2] for path in (RULES_FILES_CEILING, RULES_FILES_ON_DEMAND)}
    for key in block:
        if key not in known:
            raise ConfigError(
                f"{RULES_FILES_KEY}.{key}",
                f"is a key the surface does not declare here ({RULES_FILES_SECTION}), so it is a "
                f"size nothing reads. The keys it declares are: {', '.join(sorted(known))}.")
    for path in (RULES_FILES_CEILING, RULES_FILES_ON_DEMAND):
        value = _get(data, path)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ConfigError(
                path, f"is {value!r}, where a size in characters is a whole number above zero "
                      f"({RULES_FILES_SECTION}).")


def _validate_budget(data: Block, facts: Facts, governs: bool = True) -> None:
    """§ 38's `budget`, a key under `documents` that may go unstated.

    ⛔ **Absent is admitted and every stated form is held**, `box_diagrams`'s
    rule: absent, the run prints the footprint and refuses nothing; stated and
    unreadable, it would be a budget somebody wrote and nothing holds. The keys
    are read off the surface's fences, so a key added there is accepted here
    with no edit.

    Under `carrier: none` (`governs` false) no document is governed, so the
    budget holds the always-loaded total alone: `classes` and `baseline` are
    refused there and `always_loaded` is required.
    """
    block = _get(data, "documents.budget")
    if block is None:
        return
    where = "documents.budget"
    if not isinstance(block, dict):
        raise ConfigError(where, f"must be a mapping, or be left out where no size is held "
                                 f"({BUDGET_SECTION}).")
    prefix = f"{where}."
    declared = {path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)}
    _only_declared(block, {key for key in declared if "." not in key}, where)
    # A budget holding the always-loaded total alone: required to be that under `none`, and
    # admitted under `list` where it states neither a class nor a baseline.
    if not governs or ("classes" not in block and "baseline" not in block):
        for refused in ("classes", "baseline"):
            if refused in block:
                raise ConfigError(
                    f"{where}.{refused}",
                    f"is stated while `documents.carrier` is not `list` ({BUDGET_SECTION}): no "
                    "document is governed, so the budget holds the always-loaded total alone.",
                )
        for needed in ("chars_per_token", "always_loaded"):
            if needed not in block:
                raise ConfigError(
                    f"{where}.{needed}",
                    f"required once a budget stating no class is stated ({BUDGET_SECTION}): "
                    "what it holds then is the always-loaded total alone.",
                )
        _a_size(block["chars_per_token"], f"{where}.chars_per_token",
                "the characters one estimated token stands for")
        _validate_always_loaded(block, where, declared)
        return
    for needed in ("chars_per_token", "classes", "baseline"):
        if needed not in block:
            raise ConfigError(
                f"{where}.{needed}",
                f"required once the budget is stated ({BUDGET_SECTION}). A budget with no "
                "estimate, no class or no baseline holds a size nobody can read off it; "
                "`baseline: []` is the form for no file over its target.",
            )
    _a_size(block["chars_per_token"], f"{where}.chars_per_token",
            "the characters one estimated token stands for")

    def members(key: str) -> set[str]:
        return {path[len(key) + 1:] for path in declared if path.startswith(f"{key}.")}

    classes = block["classes"]
    if not isinstance(classes, list) or not classes:
        raise ConfigError(
            f"{where}.classes",
            f"must be a list naming at least one class ({BUDGET_SECTION}). A budget "
            "holding no class holds no file, which is the budget left out.",
        )
    class_keys = members("classes")
    names: set[str] = set()
    for index, entry in enumerate(classes):
        at = f"{where}.classes[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(at, f"must be a mapping ({BUDGET_SECTION}).")
        _only_declared(entry, class_keys, at)
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"{at}.name", f"must be non-empty text ({BUDGET_SECTION}).")
        if name in names:
            raise ConfigError(
                f"{at}.name",
                f"is {name!r}, which an earlier class already carries ({BUDGET_SECTION}): "
                "the run matches a class to its base by name.",
            )
        names.add(name)
        files = entry.get("files")
        if not isinstance(files, list) or not files:
            raise ConfigError(f"{at}.files", f"must be a list of globs, at least one "
                                             f"({BUDGET_SECTION}).")
        for number, glob in enumerate(files):
            _a_document(glob, f"{at}.files[{number}]", "a glob of tracked files the class holds")
        targets = [key for key in ("lines", "tokens", "unit_lines", "unit_tokens") if key in entry]
        if not targets:
            raise ConfigError(
                at,
                f"states no target ({BUDGET_SECTION}): a class holds a file, a unit or both "
                "to a size, and one stating none holds nothing while reading as held.",
            )
        for key in targets:
            _a_size(entry[key], f"{at}.{key}", "a target")

    baseline = block["baseline"]
    if not isinstance(baseline, list):
        raise ConfigError(f"{where}.baseline", f"must be a list, `[]` where no file or unit "
                                               f"is over its target ({BUDGET_SECTION}).")
    entry_keys = members("baseline")
    seen: set[tuple[str, str | None]] = set()
    for index, entry in enumerate(baseline):
        at = f"{where}.baseline[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(at, f"must be a mapping ({BUDGET_SECTION}).")
        _only_declared(entry, entry_keys, at)
        file = _a_document(entry.get("file"), f"{at}.file", "the file the entry holds")
        unit = entry.get("unit")
        if unit is not None and (not isinstance(unit, str) or not unit.strip()
                                 or unit.startswith("#")):
            raise ConfigError(
                f"{at}.unit",
                f"is {unit!r}, where the unit is the anchor of a heading, written without "
                f"its `#` ({BUDGET_SECTION}); omitted where the entry is the whole file.",
            )
        for key in ("lines", "tokens"):
            if key not in entry:
                raise ConfigError(f"{at}.{key}", f"required ({BUDGET_SECTION}): an entry "
                                                 "states both ceilings.")
            _a_size(entry[key], f"{at}.{key}", "a ceiling")
        named = (file, unit if isinstance(unit, str) else None)
        if named in seen:
            raise ConfigError(at, f"names {file}{'#' + unit if unit else ''} a second time "
                                  f"({BUDGET_SECTION}): two ceilings for one size.")
        seen.add(named)

    _validate_always_loaded(block, where, declared)


def _validate_always_loaded(block: Block, where: str, declared: set[str]) -> None:
    """`budget.always_loaded`, where stated: its globs, its commands, its ceiling and target."""
    def members(key: str) -> set[str]:
        return {path[len(key) + 1:] for path in declared if path.startswith(f"{key}.")}

    loaded = block.get("always_loaded")
    if loaded is None:
        return
    at = f"{where}.always_loaded"
    if not isinstance(loaded, dict):
        raise ConfigError(at, f"must be a mapping, or be left out ({BUDGET_SECTION}).")
    _only_declared(loaded, {key[len("always_loaded."):] for key in declared
                            if key.startswith("always_loaded.")
                            and "." not in key[len("always_loaded."):]}, at)
    for needed in ("frontmatter", "rules", "commands", "tokens"):
        if needed not in loaded:
            raise ConfigError(f"{at}.{needed}", f"required once the block is stated "
                                                f"({BUDGET_SECTION}); `[]` where none is.")
    globs: dict[str, list[Value]] = {}
    for key in ("frontmatter", "rules"):
        value = loaded[key]
        if not isinstance(value, list):
            raise ConfigError(f"{at}.{key}", f"must be a list of globs ({BUDGET_SECTION}).")
        for number, glob in enumerate(value):
            _a_document(glob, f"{at}.{key}[{number}]", "a glob of tracked files")
        globs[key] = value
    commands = loaded["commands"]
    if not isinstance(commands, list):
        raise ConfigError(f"{at}.commands", f"must be a list ({BUDGET_SECTION}).")
    if not globs["frontmatter"] and not globs["rules"] and not commands:
        raise ConfigError(at, f"names no frontmatter, no rules file and no command "
                              f"({BUDGET_SECTION}), so the total is zero whatever every "
                              "session is handed.")
    command_keys = members("always_loaded.commands")
    for number, entry in enumerate(commands):
        here = f"{at}.commands[{number}]"
        if not isinstance(entry, dict):
            raise ConfigError(here, f"must be a mapping ({BUDGET_SECTION}).")
        _only_declared(entry, command_keys, here)
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(f"{here}.command", f"must be non-empty text ({BUDGET_SECTION}).")
        if "input" in entry and not isinstance(entry["input"], str):
            raise ConfigError(f"{here}.input", f"must be text ({BUDGET_SECTION}).")
    _a_size(loaded["tokens"], f"{at}.tokens", "the ceiling")
    if "target" in loaded:
        _a_size(loaded["target"], f"{at}.target", "the target")


# The keys of a forbidding entry that narrow which documents it holds, and the
# only keys of a § 38 entry that are omitted rather than stated. ⛔ Named here
# because the surface's fence marks no key of a list member optional -- every
# other key of an entry is required -- and the reader refuses a surface whose
# fence has lost either of them rather than reading the loss as a requirement.
FORBIDDEN_SCOPE = ("covers", "exempt")


def _a_forbidding_scope(entry: Block, where: str, declared_paths: set[str]) -> None:
    """§ 38's `covers` and `exempt` on one forbidding entry, where either is stated.

    ⛔ **What a glob matches is not held here**: the governed set is the tree's,
    and this reader opens no tree. A glob matching nothing is the check's red,
    read where the governed set is.
    """
    if "covers" in entry:
        covers = entry["covers"]
        if not isinstance(covers, list):
            raise ConfigError(
                f"{where}.covers",
                "must be a list of globs (§ 38). One glob is a list of one, so that "
                "a second can be added without changing shape.",
            )
        if not covers:
            raise ConfigError(
                f"{where}.covers",
                "carries no glob (§ 38), so the entry holds no document while "
                "reading as holding some. Omit the key where the entry holds every "
                "governed document.",
            )
        for at, glob in enumerate(covers):
            _a_document(glob, f"{where}.covers[{at}]", "a glob of governed documents")
    if "exempt" not in entry:
        return
    exempt = entry["exempt"]
    if not isinstance(exempt, list):
        raise ConfigError(
            f"{where}.exempt",
            "must be a list of exemptions, each a glob and its reason (§ 38).",
        )
    if not exempt:
        raise ConfigError(
            f"{where}.exempt",
            "carries no exemption (§ 38). Omit the key where no document is exempt; "
            "an empty list reads as a decision nobody can find the subject of.",
        )
    inside = {
        path[len("exempt."):] for path in declared_paths if path.startswith("exempt.")
    }
    for at, item in enumerate(exempt):
        here = f"{where}.exempt[{at}]"
        if not isinstance(item, dict):
            raise ConfigError(
                here,
                "must be a mapping of the glob exempted and why (§ 38). A bare glob "
                "is an exemption with no reason, which nobody can tell from a "
                "check somebody switched off.",
            )
        for stated_key in item:
            if stated_key not in inside:
                raise ConfigError(
                    f"{here}.{stated_key}",
                    "is a key § 38 does not declare on an exemption. The keys it "
                    f"declares are: {', '.join(sorted(inside))}.",
                )
        _a_document(item.get("glob"), f"{here}.glob",
                    "a glob of governed documents the entry does not hold")
        reason = item.get("reason")
        if reason is None:
            raise ConfigError(
                f"{here}.reason",
                "required (§ 38): why a document this glob matches may carry the "
                "forbidden thing.",
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                f"{here}.reason",
                "must be prose, and is written blank or as something else (§ 38). An "
                "exemption whose reason is gone is a check switched off.",
            )


def _validate_built_check(data: Block, facts: Facts) -> None:
    """§ 42's `points`: a set drawn from the list the surface shows.

    The block's defaults and `on_finding`'s alternation are marked and answered
    before this runs. What is here is what the list has to be: a list, each
    entry one the surface shows, and no point twice.
    """
    key = BUILT_CHECK_POINTS_PATH
    points = _get(data, key)
    if points is None or points == []:
        return
    if not isinstance(points, list):
        raise ConfigError(
            key,
            f"is {points!r}; it is a list of the points the step runs at (§ 42), "
            "and `[]` where it runs at none.",
        )
    allowed = vocabulary_list(facts, key, "the points the step runs at")
    seen: set[str] = set()
    for point in points:
        if not isinstance(point, str) or point not in allowed:
            raise ConfigError(
                key,
                f"names {point!r}; a point is one of {' | '.join(allowed)} "
                "(§ 42), the roles whose files carry the step.",
            )
        if point in seen:
            raise ConfigError(key, f"names {point!r} twice; it is a set (§ 42).")
        seen.add(point)


def _validate_fit_check(data: Block) -> None:
    """§ 52's sources: globs, something to read where the step runs, and a corpus kept.

    `runs` and `corpus` are alternations, marked and answered before this runs.
    What is here is what no marker reaches: each source is a repository-relative
    glob, a step that runs reads at least one source, and `corpus: read` names a
    corpus the project keeps.

    ⛔ Under `never` the sources are still held to being globs, since a project
    may state them before it turns the step on, and a malformed glob stated early
    is the same mistake found later. What is not held under `never` is that
    there is something to read.
    """
    sources = _get(data, FIT_CHECK_SOURCES)
    if sources is not None:
        if not isinstance(sources, list):
            raise ConfigError(
                FIT_CHECK_SOURCES,
                f"is {sources!r}; it is a list of globs relative to the code root (§ 52), "
                "and `[]` where the step reads no document.",
            )
        for index, glob in enumerate(sources):
            _a_document(
                glob,
                f"{FIT_CHECK_SOURCES}[{index}]",
                "a glob a design document the fit step reads matches",
                "§ 52",
            )
    corpus = _get(data, FIT_CHECK_CORPUS)
    if corpus == "read" and _get(data, SPEC_CORPUS_CARRIER) != SPEC_CORPUS_REPOSITORY:
        raise ConfigError(
            FIT_CHECK_CORPUS,
            f"is `read` while `{SPEC_CORPUS_CARRIER}` keeps no corpus, so it names a "
            "source nothing opens (§ 52). A project with no corpus states `skip`.",
        )
    if _get(data, FIT_CHECK_RUNS) == "at_filing" and not sources and corpus != "read":
        raise ConfigError(
            FIT_CHECK_RUNS,
            "is `at_filing` with no source listed and the corpus skipped, so the step "
            "would judge a request against the design while reading none of it (§ 52). "
            f"List the design documents in `{FIT_CHECK_SOURCES}`, or state "
            f"`{FIT_CHECK_CORPUS}: read`.",
        )


def _validate_try_it(data: Block, facts: Facts) -> None:
    """§ 53: a target a session may stand up alone, serving a check, visible to the release.

    ⛔ Every refusal here is one § 53 states. The target is one of § 33's by name,
    stating `not_live: true` and `invoke: command`, because a live target is never
    started for this and a dispatch stands nothing up in the change's tree. It
    serves `human_verification`, so a target beside no such check is refused. Its
    start is the item's tree at the change's head and a command that returns, so a
    `background` run or a deploy-holding `tree` condition other than `clean` is
    refused. And `branch_model.teardown` and `resource_up` are stated, because the
    release stops the stack with the first and keeps a tree whose stack is still up
    on the second; this facet carries no stop of its own.
    """
    target = _get(data, TRY_IT_TARGET)
    if target is None or target == TRY_IT_NONE:
        for key in (TRY_IT_SERVICES, TRY_IT_STEPS, TRY_IT_ADDRESSES):
            if _get(data, key) not in (None, []):
                raise ConfigError(
                    key,
                    f"is stated while `{TRY_IT_TARGET}` is `none`, so nothing reads it "
                    "(§ 53). Name a target, or take the key out.",
                )
        return
    if not isinstance(target, str) or not target.strip():
        raise ConfigError(
            TRY_IT_TARGET,
            f"is {target!r}; it is `none` or the name of one of `deploy`'s targets (§ 53).",
        )
    deployed = _absent_as(_get(data, "deploy"), [])
    entries = [one for one in deployed if isinstance(one, dict)] if isinstance(deployed, list) else []
    entry = next((one for one in entries if one.get("name") == target), None)
    if entry is None:
        raise ConfigError(
            TRY_IT_TARGET,
            f"names {target!r}, which no `deploy` entry carries. It names "
            f"{', '.join(repr(one.get('name')) for one in entries) or 'none'} (§ 53).",
        )
    if entry.get("not_live") is not True:
        raise ConfigError(
            TRY_IT_TARGET,
            f"names {target!r}, which does not state `not_live: true`. A live target is "
            "reached by an act somebody cannot take back, so it is never started to "
            "exercise a change (§ 53).",
        )
    if entry.get("invoke") != "command":
        raise ConfigError(
            TRY_IT_TARGET,
            f"names {target!r}, reached by `{entry.get('invoke')}`. Only a `command` "
            "target stands the change up from the tree it is in (§ 53).",
        )
    if "background" in entry:
        raise ConfigError(
            TRY_IT_TARGET,
            f"names {target!r}, which states a `background` run. The try-it start waits "
            "for a command that returns once the stack is up, and one that never returns "
            "is not a stack it can tell came up (§ 53).",
        )
    for index, condition in enumerate(as_list(entry.get("tree"))):
        if (
            isinstance(condition, dict)
            and condition.get("holds") in ("deploy", "both")
            and condition.get("condition") != "clean"
        ):
            raise ConfigError(
                TRY_IT_TARGET,
                f"names {target!r}, whose `tree[{index}]` holds the deploy to "
                f"`{condition.get('condition')}`. The try-it start stands in the item's tree, "
                "clean and at the change's head, which is no other condition (§ 53).",
            )
    # ⛔ No `human_verification` entry is required beside a target: the target is also
    # the one source of the running change a review drives its plan against (§ 53, #760),
    # so a project asking no person to verify can still state one for its reviews.
    for key, why in (
        ("branch_model.teardown", "nothing stops the stack before its tree is removed"),
        ("branch_model.resource_up", "nothing keeps a tree whose stack is still up, and the "
         "release could orphan it"),
    ):
        stated = _get(data, key)
        if not isinstance(stated, str) or not stated.strip():
            raise ConfigError(
                TRY_IT_TARGET, f"is stated while `{key}` is not, so {why} (§ 53, § 10)."
            )
    services = _get(data, TRY_IT_SERVICES)
    if not isinstance(services, list) or not services:
        raise ConfigError(
            TRY_IT_SERVICES,
            f"is {services!r}; under a target it lists each service the target stands up, "
            "with the address it answers on, so the ask says where the stack runs (§ 53).",
        )
    addresses = _get(data, TRY_IT_ADDRESSES)
    if addresses is not None and (not isinstance(addresses, str) or not addresses.strip()):
        raise ConfigError(
            TRY_IT_ADDRESSES,
            f"is {addresses!r}; it is a command printing each service's name, a tab and its "
            "address for the tree in `MJOLNIR_TREE`, or `null` where each address is read as "
            "written (§ 53).",
        )
    if addresses is not None:
        for index, service in enumerate(services):
            if isinstance(service, dict) and "address" in service:
                raise ConfigError(
                    f"{TRY_IT_SERVICES}[{index}].address",
                    f"is stated beside `{TRY_IT_ADDRESSES}`, which is the one source of every "
                    "address, read for the tree a run is in. Take the address out (§ 53).",
                )
    _try_it_entries(
        services, TRY_IT_SERVICES,
        TRY_IT_SERVICE_KEYS if addresses is None else TRY_IT_SERVICE_NAME_KEYS, None,
    )
    names = {as_text(service.get("name")) for service in services if isinstance(service, dict)}
    steps = _absent_as(_get(data, TRY_IT_STEPS), [])
    if not isinstance(steps, list):
        raise ConfigError(
            TRY_IT_STEPS,
            f"is {steps!r}; it is a list of the steps every run includes, `[]` where "
            "there are none (§ 53).",
        )
    kinds = vocabulary(facts, f"{TRY_IT_STEPS}.kind", "a try-it step's kind")
    _try_it_entries(steps, TRY_IT_STEPS, TRY_IT_STEP_KEYS, kinds)
    for index, stated_step in enumerate(as_blocks(steps)):
        command = as_text(stated_step.get("command"))
        for found in TRY_IT_ADDRESS_PLACEHOLDER.finditer(command):
            named = found.group(1)
            if named not in names:
                raise ConfigError(
                    f"{TRY_IT_STEPS}[{index}].command",
                    f"names `{{address:{named}}}`, and no service is named {named!r}. It names "
                    f"{', '.join(repr(one) for one in sorted(names))} (§ 53).",
                )


def _validate_qa_batch(data: Block) -> None:
    """§ 58: what closes a batch is a count, a size or a kind, and an asking project states one.

    The alternation, its default and `since`'s condition are marked and answered
    before this runs. What is here is what no marker states: that each bound is
    a whole number of one or more, that the labels are a list of names, and that
    a project asking for batch QA states at least one thing that closes a batch,
    since one stating none would accumulate landed work for ever and ask nobody.
    """
    for key, what in (
        (QA_BATCH_ALONE_LINES, "the changed lines at which one item's change closes a batch "
         "on its own"),
        (QA_BATCH_BOUND_ITEMS, "how many landed items close a batch"),
        (QA_BATCH_BOUND_LINES, "the total changed lines at which the landed items close a batch"),
    ):
        value = _get(data, key)
        if _has(data, key) and (isinstance(value, bool) or not isinstance(value, int) or value < 1):
            raise ConfigError(
                key, f"is {value!r}; it is {what}, a whole number of one or more (§ 58)."
            )
    labels = _get(data, QA_BATCH_ALONE_LABELS)
    if _has(data, QA_BATCH_ALONE_LABELS) and (
        not isinstance(labels, list)
        or any(not isinstance(label, str) or not label.strip() for label in labels)
    ):
        raise ConfigError(
            QA_BATCH_ALONE_LABELS,
            f"is {labels!r}; it is a list of the labels whose items close a batch on their "
            "own, `[]` where no kind does (§ 58).",
        )
    if _get(data, QA_BATCH_ASKED) != QA_BATCH_ON_CLOSE:
        return
    closes = (
        bool(labels),
        *(_has(data, key) for key in (QA_BATCH_ALONE_LINES, QA_BATCH_BOUND_ITEMS,
                                      QA_BATCH_BOUND_LINES)),
    )
    if not any(closes):
        raise ConfigError(
            QA_BATCH_ASKED,
            f"is `{QA_BATCH_ON_CLOSE}` while nothing closes a batch: neither `{QA_BATCH_ALONE}` "
            f"nor `{QA_BATCH_BOUND}` states a label, a size or a count, so landed work would "
            "accumulate and nobody would ever be asked (§ 58).",
        )


def _try_it_entries(
    entries: list[Value], where: str, keys: tuple[str, ...], kinds: list[str] | None
) -> None:
    """Each entry of one of § 53's lists: every key stated, no other, names unique."""
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        at = f"{where}[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(at, f"must be a mapping of {', '.join(keys)} (§ 53).")
        for key in entry:
            if key not in keys:
                raise ConfigError(
                    f"{at}.{key}",
                    f"is not a key of this entry; it carries {', '.join(keys)} (§ 53).",
                )
        for key in keys:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(f"{at}.{key}", f"is {value!r}; it is required text (§ 53).")
        if kinds is not None and entry["kind"] not in kinds:
            raise ConfigError(
                f"{at}.kind",
                f"is {entry['kind']!r}; the surface states {' | '.join(kinds)}.",
            )
        name = as_text(entry["name"])
        if name in seen:
            raise ConfigError(
                f"{at}.name", f"repeats {name!r}; a name answers for one entry (§ 53)."
            )
        seen.add(name)

# § 54's facet: the checker the code mjolnir runs is held to, per language, and
# the opt-out. The `done:` check that reads it is named once, here.
TYPE_CHECK_KEY = "type_check"
TYPE_CHECK_CARRIER = f"{TYPE_CHECK_KEY}.carrier"
TYPE_CHECK_CHECKERS = f"{TYPE_CHECK_KEY}.checkers"
TYPE_CHECK_CHECKER = "checker"
TYPE_CHECK_DONE = "type_check"
TYPE_CHECK_BASELINE = f"{TYPE_CHECK_KEY}.baseline"

PERFORMANCE_KEY = "performance"
PERFORMANCE_TARGETS = f"{PERFORMANCE_KEY}.targets"
PERFORMANCE_DONE = "performance"
PERFORMANCE_REPORT = "report"
PERFORMANCE_BLOCK = "block"
PERFORMANCE_MINUTES = 10
PERFORMANCE_NONE = "none"

PRODUCT_DOCUMENTS_KEY = "product_documents"
PRODUCT_DOCUMENTS_FILES = f"{PRODUCT_DOCUMENTS_KEY}.files"
PRODUCT_DOCUMENTS_NONE = "none"

# The directory the installer copies the toolkit's own gate scripts into, in an
# adopting project (§ What the toolkit installs). Stated here, where the reader
# needs it, and read by the installer rather than written there a second time.
TOOLKIT_DIRECTORY = ".mjolnir"

# What opens a command that calls Python (§ 54): an interpreter by name handed
# something to run, or a `.py` script, after any variable assignments, any
# prefix that only changes how a command runs (`env`, `sudo`), any project runner
# (`uv run`, `poetry run`), and inside a shell's `-c`. ⛔ The toolkit's own
# scripts -- addressed through the plugin root, or copied by the installer into
# its own directory -- are held to the toolkit's own gate and do not count: an
# adopter whose only Python is the toolkit's would otherwise be asked to
# type-check code it does not own. A script named by its real location -- an
# absolute or a `~` path that resolves inside the plugin -- is the toolkit's too.
PYTHON_INTERPRETER = re.compile(r"^(?:.*/)?python(?:3(?:\.\d+)?)?$")
PYTHON_SCRIPT = re.compile(r"\.py$")
PLUGIN_ROOT_WORDS = ("$CLAUDE_PLUGIN_ROOT", "${CLAUDE_PLUGIN_ROOT}")
TOOLKIT_WORDS = (*PLUGIN_ROOT_WORDS, f"{TOOLKIT_DIRECTORY}/")
COMMAND_SEPARATORS = re.compile(r"&&|\|\||;|\|")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
GLOB_CHARACTERS = re.compile(r"[*?\[]")
COMMAND_PREFIXES = ("env", "sudo", "nice", "nohup", "time", "exec", "command")
PROJECT_RUNNERS = ("uv", "poetry", "pipenv", "pdm", "hatch", "rye")
SHELLS = ("sh", "bash", "zsh", "dash")
# The keys whose value is a command, so a lone `.py` path there is a script run
# rather than a path named. ⚠️ Elsewhere a lone path is a path: a register, a
# document or a glob.
COMMAND_KEYS = frozenset({
    "command", "mirrors", "invalidate", "invoke", "run", "apply", "batch", "launch",
    "rehearse", "reports", "resource_up", "resource_stop", "resources_running",
    "resource_left", "resource_remove", "teardown", "nothing_pending_run",
    # Every other key the surface states as a command a role runs: § 16's
    # declaration, a backup's read-back, an applied-paths record, a target's
    # staging and allowed-origins reads, a held resource's probes, the
    # operational test, a tier's preflight and a figure's read.
    "declares", "verify", "record", "staging", "allowed", "probe", "background_probe", "room",
    "operational_when", "dependency", "reads",
})


def command_words(part: str) -> list[str]:
    """One command's words, quotes taken off; a line `shlex` cannot read is split plainly."""
    try:
        return shlex.split(part)
    except ValueError:
        return [word.strip("\"'") for word in part.split()]


# A project runner's `run` options that take a value as the next word.
RUNNER_VALUE_OPTIONS = frozenset({
    "--with", "--with-editable", "--with-requirements", "--python", "-p", "--project",
    "--directory", "--env-file", "--extra", "--group", "--package", "--index", "--from",
    "-C", "--cwd", "-e", "--env", "--environment",
})


def opening_words(part: str) -> list[str]:
    """One command's words from the program it opens, read past what only changes how it runs.

    Variable assignments, the prefixes in `COMMAND_PREFIXES` and a project
    runner's `run` are dropped (§ 54). Shared by § 54's condition and by the
    inventory of what a project runs, so the two never read a command apart.
    """
    words = command_words(part)
    while words and (ASSIGNMENT.match(words[0]) or words[0] in COMMAND_PREFIXES):
        words.pop(0)
    if len(words) > 1 and words[0] in PROJECT_RUNNERS and words[1] == "run":
        words = words[2:]
        # The runner's own options, and the value each of the listed ones takes,
        # come before the program it runs: `uv run --with mypy python x.py`.
        while words and words[0].startswith("-"):
            option = words.pop(0)
            if option in RUNNER_VALUE_OPTIONS and words:
                words.pop(0)
    return words


# Where a project keeps its own skills and its harness hooks, relative to the
# skills root, which is the project directory the harness runs in. The
# harness's convention, read rather than configured. Read by § 54's condition
# and by its inventory (`inventory.py`), so the two never read the tree apart.
SKILLS_DIRECTORY = os.path.join(".claude", "skills")
HOOK_SETTINGS = (
    os.path.join(".claude", "settings.json"),
    os.path.join(".claude", "settings.local.json"),
)
PROJECT_DIR_WORDS = ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR")
# A script's language, read off its extension and else its `#!` line.
SCRIPT_EXTENSIONS = {
    ".py": "python", ".pyw": "python",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
    ".rb": "ruby", ".pl": "perl", ".php": "php", ".lua": "lua",
}
# The programs that run a script handed to them, with the language of a script
# that carries no extension.
SCRIPT_INTERPRETERS = (
    (PYTHON_INTERPRETER, "python"),
    (re.compile(r"^(?:.*/)?(?:sh|bash|zsh|dash)$"), "shell"),
    (re.compile(r"^(?:.*/)?(?:node|bun)$"), "javascript"),
    (re.compile(r"^(?:.*/)?(?:deno|tsx|ts-node)$"), "typescript"),
    (re.compile(r"^(?:.*/)?ruby$"), "ruby"),
    (re.compile(r"^(?:.*/)?perl$"), "perl"),
    (re.compile(r"^(?:.*/)?php$"), "php"),
    (re.compile(r"^(?:.*/)?lua$"), "lua"),
)


def interpreter_language(word: str) -> str | None:
    """The language of the scripts a program runs, where the word names an interpreter."""
    for pattern, language in SCRIPT_INTERPRETERS:
        if pattern.match(word):
            return language
    return None


def script_language(path: str, fallback: str | None) -> str | None:
    """A script's language from its extension, else its `#!` line, else `fallback`."""
    extension = os.path.splitext(path)[1].lower()
    if extension in SCRIPT_EXTENSIONS:
        return SCRIPT_EXTENSIONS[extension]
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            first = handle.readline()
    except OSError:
        return fallback
    if first.startswith("#!"):
        words = first[2:].split()
        if words and os.path.basename(words[0]) == "env" and len(words) > 1:
            words = words[1:]
        found = interpreter_language(words[0]) if words else None
        if found is not None:
            return found
    return fallback


def hook_commands(
    project: str, *, shared_only: bool = False
) -> tuple[list[tuple[str, str]], list[str]]:
    """Every hook command the project's harness settings register, and what could not be read.

    Each command comes with where it is written: the settings file and the
    hook's place in it. `shared_only` reads the committed file alone, leaving
    out the one a person keeps for themselves.
    """
    found: list[tuple[str, str]] = []
    unread: list[str] = []
    names: list[str] = [HOOK_SETTINGS[0]] if shared_only else list(HOOK_SETTINGS)
    for name in names:
        path = os.path.join(project, name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                loaded: object = json.load(handle)
            settings = as_block(as_value(loaded))
        except (OSError, ValueError) as error:
            unread.append(f"{name}: {error}")
            continue
        for event, matchers in as_block(settings.get("hooks")).items():
            for index, matcher in enumerate(as_blocks(matchers)):
                for inner, hook in enumerate(as_blocks(matcher.get("hooks"))):
                    command = as_text(hook.get("command"))
                    if command:
                        found.append(
                            (f"{name} → hooks.{event}[{index}].hooks[{inner}].command", command)
                        )
    return found, unread


def skill_scripts(project: str) -> list[str]:
    """Every script file under the project's own skills, relative to `project`."""
    top = os.path.join(project, SKILLS_DIRECTORY)
    found: list[str] = []
    for directory, subdirectories, files in os.walk(top):
        subdirectories[:] = sorted(
            one for one in subdirectories if one not in ("__pycache__", "node_modules")
        )
        for name in sorted(files):
            path = os.path.join(directory, name)
            if (
                os.path.splitext(name)[1].lower() in SCRIPT_EXTENSIONS
                or (os.access(path, os.X_OK) and script_language(path, None) is not None)
            ):
                found.append(os.path.relpath(path, project))
    return found


def with_project_dir(command: str, project: str) -> str:
    """`command` with the harness's project-directory variable read as `project`."""
    for word in PROJECT_DIR_WORDS:
        command = command.replace(word, project)
    return command


def tree_python(project: str) -> list[str]:
    """The Python a project's own hooks and skills run, which no configuration key names (§ 54).

    A hook counts where its command calls Python by the configuration's own
    test and the script it names, where it names one, is inside `project`; a
    skill script counts where its language reads as Python. ⛔ Only the shared
    settings file is read: `settings.local.json` is one person's and untracked,
    so counting it would make one committed configuration load for one person
    and be refused for the next. ⚠️ A settings file that cannot be parsed counts
    nothing here: the inventory reports it as unread.
    """
    found: list[str] = []
    hooks, _unread = hook_commands(project, shared_only=True)
    root = os.path.realpath(project)
    for key, command in hooks:
        expanded = with_project_dir(command, project)
        if not _calls_python(expanded):
            continue
        scripts = [
            word for part in COMMAND_SEPARATORS.sub("\n", expanded).splitlines()
            for word in command_words(part) if PYTHON_SCRIPT.search(word)
        ]
        if scripts and all(
            os.path.isabs(word)
            and os.path.relpath(os.path.realpath(word), root).startswith(os.pardir)
            for word in scripts
        ):
            continue
        found.append(f"{key} ({command!r})")
    for script in skill_scripts(project):
        if script_language(os.path.join(project, script), None) == "python":
            found.append(script)
    return found


def toolkit_own(word: str) -> bool:
    """Whether a word names one of the toolkit's own scripts (§ 54).

    Either spelled through a root the toolkit is addressed by, or naming, as an
    absolute or a `~` path, a file whose real location is inside the plugin this
    reader ships in. ⚠️ A relative path is the project's own: it is read against
    the project, never against this plugin.
    """
    if any(
        word.startswith(root) or f"/{root}" in word or root.startswith("$") and root in word
        for root in TOOLKIT_WORDS
    ):
        return True
    expanded = os.path.expanduser(word)
    if not os.path.isabs(expanded):
        return False
    plugin = os.path.realpath(PLUGIN_ROOT)
    return os.path.commonpath([plugin, os.path.realpath(expanded)]) == plugin


def _calls_python(command: str, *, as_command: bool = True) -> bool:
    """Whether one string, read as a command, opens a Python program (§ 54).

    `as_command` says whether the string sits where a command does: a lone
    `.py` path counts only there.
    """
    for part in COMMAND_SEPARATORS.sub("\n", command).splitlines():
        words = opening_words(part)
        if not words:
            continue
        first = words[0]
        if os.path.basename(first) in SHELLS and "-c" in words[1:]:
            inner = words[words.index("-c") + 1:]
            if inner and _calls_python(inner[0]):
                return True
            continue
        if toolkit_own(first):
            continue
        if PYTHON_INTERPRETER.match(first):
            # Handed nothing it is a word, not a command: a label reads this way.
            if len(words) == 1:
                continue
            # The script it is handed, where it names one, decides whose code it is.
            script = next((word for word in words[1:] if PYTHON_SCRIPT.search(word)), None)
            if script is not None and toolkit_own(script):
                continue
            return True
        if (
            PYTHON_SCRIPT.search(first)
            and not GLOB_CHARACTERS.search(first)
            and (as_command or len(words) > 1)
        ):
            return True
    return False


def python_commands(data: Value) -> list[str]:
    """Every string in a configuration that calls Python, in the order met (§ 54).

    ⛔ The facet itself is skipped: its own checker commands call Python by
    design, and counting them would make the opt-out unreachable for a project
    whose only Python is the checker it once stated.
    """
    found: list[str] = []

    def walk(node: Value, top: bool, key: str) -> None:
        if isinstance(node, dict):
            for name, child in node.items():
                if top and name == TYPE_CHECK_KEY:
                    continue
                walk(child, False, name)
        elif isinstance(node, list):
            for child in node:
                walk(child, False, key)
        elif (
            isinstance(node, str)
            and _calls_python(node, as_command=key in COMMAND_KEYS)
            and node not in found
        ):
            found.append(node)

    walk(data, True, "")
    return found


def _validate_type_check(data: Block) -> None:
    """§ 54's facet: stated where the configuration calls Python, and read by `done:`.

    `carrier` is an alternation and its `absent_reason` a marker, answered before
    this runs. What is here is what no marker reaches: the condition that makes
    the facet required, each checker's shape, and the two refusals that keep the
    facet and its `done:` check together.
    """
    facet = _get(data, TYPE_CHECK_KEY)
    if facet is None:
        calls = python_commands(data)
        if calls:
            raise ConfigError(
                TYPE_CHECK_KEY,
                "is not stated, and the configuration calls Python "
                f"({calls[0]!r}). State the checker that code is held to, "
                f"`{TYPE_CHECK_CARRIER}: {TYPE_CHECK_CHECKER}` with an entry under "
                f"`{TYPE_CHECK_CHECKERS}`, or the opt-out, `{TYPE_CHECK_CARRIER}: none` "
                "with an `absent_reason`. Leaving the key unwritten is not the "
                "opt-out (§ 54).",
            )
    elif not isinstance(facet, dict):
        raise ConfigError(TYPE_CHECK_KEY, f"is {facet!r}; it is a block (§ 54).")
    carrier = _get(data, TYPE_CHECK_CARRIER)
    if facet is not None and carrier is None:
        raise ConfigError(
            TYPE_CHECK_CARRIER,
            f"required where `{TYPE_CHECK_KEY}` is stated: `{TYPE_CHECK_CHECKER}` or "
            "`none` (§ 54).",
        )
    checkers = _get(data, TYPE_CHECK_CHECKERS)
    if carrier == TYPE_CHECK_CHECKER:
        if not isinstance(checkers, list) or not checkers:
            raise ConfigError(
                TYPE_CHECK_CHECKERS,
                f"is {checkers!r}; under `{TYPE_CHECK_CARRIER}: {TYPE_CHECK_CHECKER}` it "
                "lists one entry per language, and a checker with no entry checks "
                "nothing (§ 54).",
            )
        seen: set[str] = set()
        for index, entry in enumerate(checkers):
            where = f"{TYPE_CHECK_CHECKERS}[{index}]"
            if not isinstance(entry, dict):
                raise ConfigError(
                    where, "must be a block with `language`, `command` and `paths` (§ 54)."
                )
            language = entry.get("language")
            if not isinstance(language, str) or not language.strip():
                raise ConfigError(
                    f"{where}.language", "required: the language the entry checks (§ 54)."
                )
            if language in seen:
                raise ConfigError(
                    f"{where}.language",
                    f"names {language!r} twice; a language appears once (§ 54).",
                )
            seen.add(language)
            command = entry.get("command")
            if not isinstance(command, str) or not command.strip():
                raise ConfigError(
                    f"{where}.command",
                    "required: one command, stated whole, whose exit status is the "
                    "verdict (§ 54). A list of commands is several entries' worth.",
                )
            paths = entry.get("paths")
            if not isinstance(paths, list) or not paths:
                raise ConfigError(
                    f"{where}.paths",
                    f"is {paths!r}; it lists what the command covers, and a checker "
                    "covering nothing is a pass that proved nothing (§ 54).",
                )
            for at, path in enumerate(paths):
                _a_document(path, f"{where}.paths[{at}]", "a path the checker covers", "§ 54")
    elif checkers is not None:
        raise ConfigError(
            TYPE_CHECK_CHECKERS,
            f"is stated beside `{TYPE_CHECK_CARRIER}: {carrier}`; checkers are read only "
            f"under `{TYPE_CHECK_CHECKER}` (§ 54).",
        )
    _validate_type_check_baseline(data, carrier)
    # ⚠️ An unwritten `done` is the surface marker's to refuse, never this rule's:
    # a shape rule answers what a value is, not whether it is written.
    if _get(data, "done") is None:
        return
    reads = any(
        isinstance(entry, dict) and entry.get("check") == TYPE_CHECK_DONE
        for entry in as_list(_get(data, "done"))
    )
    if carrier == TYPE_CHECK_CHECKER and not reads:
        raise ConfigError(
            "done",
            f"carries no `{TYPE_CHECK_DONE}` check while `{TYPE_CHECK_CARRIER}` is "
            f"`{TYPE_CHECK_CHECKER}`, so the checker would read as a check the project "
            f"runs while nothing reads it. Add `check: {TYPE_CHECK_DONE}` with "
            "`answered_by: procedure` and a `stop` to `done` (§ 54).",
        )
    if reads and carrier != TYPE_CHECK_CHECKER:
        raise ConfigError(
            "done",
            f"carries a `{TYPE_CHECK_DONE}` check while `{TYPE_CHECK_KEY}` "
            + ("states the opt-out" if carrier == "none" else "is not stated")
            + ", so the check would be answered by nothing (§ 54).",
        )


def _validate_performance(data: Block, facts: Facts) -> None:
    facet = _get(data, PERFORMANCE_KEY)
    if facet is not None:
        if not isinstance(facet, dict):
            raise ConfigError(PERFORMANCE_KEY, f"is {facet!r}; it is a block (§ 60).")
        targets = facet.get("targets")
        if targets != PERFORMANCE_NONE and (not isinstance(targets, list) or not targets):
            raise ConfigError(
                PERFORMANCE_TARGETS,
                f"is {targets!r}; it is a non-empty list of targets, or `{PERFORMANCE_NONE}` for "
                "a project holding a change to no figure, which may leave the facet out (§ 60).",
            )
        seen: dict[str, int] = {}
        for index, entry in enumerate(as_list(targets)):
            where = f"{PERFORMANCE_TARGETS}[{index}]"
            _validate_performance_target(data, facts, where, entry)
            name = as_text(as_block(entry).get("name"))
            if name in seen:
                raise ConfigError(
                    f"{where}.name",
                    f"is {name!r}, which {PERFORMANCE_TARGETS}[{seen[name]}] already names (§ 60).",
                )
            seen[name] = index
    if _get(data, "done") is None:
        return
    reads = any(
        entry.get("check") == PERFORMANCE_DONE for entry in as_blocks(_get(data, "done"))
    )
    stated = facet is not None and facet.get("targets") != PERFORMANCE_NONE
    if stated and not reads:
        raise ConfigError(
            "done",
            f"carries no `{PERFORMANCE_DONE}` check while `{PERFORMANCE_TARGETS}` states "
            f"targets, so nothing would read them. Add `check: {PERFORMANCE_DONE}` with "
            "`answered_by: procedure` and a `stop` to `done` (§ 60).",
        )
    if reads and not stated:
        raise ConfigError(
            "done",
            f"carries a `{PERFORMANCE_DONE}` check while `{PERFORMANCE_TARGETS}` states no "
            "target, so the check would be answered by nothing (§ 60).",
        )


def _validate_performance_target(data: Block, facts: Facts, where: str, entry: Value) -> None:
    if not isinstance(entry, dict):
        raise ConfigError(where, "must be a mapping stating one target (§ 60).")
    prefix = f"{PERFORMANCE_TARGETS}."
    keys = {path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)}
    for key in entry:
        if key not in keys:
            raise ConfigError(
                f"{where}.{key}",
                "is a key § 60 does not declare on a target. The keys it declares are: "
                f"{', '.join(sorted(keys))}.",
            )
    for key in ("name", "command", "figure"):
        value = entry.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"{where}.{key}", "required, and a non-empty string (§ 60).")
    for key in ("workflow", "against", "code_root"):
        value = entry.get(key)
        if key in entry and (not isinstance(value, str) or not value.strip()):
            raise ConfigError(
                f"{where}.{key}", "must be a non-empty string; omit it otherwise (§ 60)."
            )
    if not FIGURE_NAME.fullmatch(as_text(entry["figure"])):
        raise ConfigError(
            f"{where}.figure",
            f"is {entry['figure']!r}; a figure's name is one word of letters, digits, `_`, "
            "`.` and `-`, the form the command prints it in (§ 33).",
        )
    limits = [key for key in ("min", "max") if key in entry]
    if not limits:
        raise ConfigError(where, "states neither `min` nor `max`, so nothing can miss it (§ 60).")
    for key in limits:
        value = entry[key]
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or value != value or value in (float("inf"), float("-inf"))):
            raise ConfigError(f"{where}.{key}", f"is {value!r}; a limit is a number (§ 60).")
    low, high = entry.get("min"), entry.get("max")
    if isinstance(low, (int, float)) and isinstance(high, (int, float)) and low > high:
        raise ConfigError(
            where, f"has `min` {low!r} above `max` {high!r}, so no value meets it (§ 60)."
        )
    if "paths" in entry:
        paths = entry["paths"]
        if (not isinstance(paths, list) or not paths
                or any(not isinstance(one, str) or not one.strip() for one in paths)):
            raise ConfigError(
                f"{where}.paths",
                f"is {paths!r}; it is a non-empty list of globs. Omit it where every change "
                "is the target's business (§ 60).",
            )
    misses = vocabulary(facts, f"{PERFORMANCE_TARGETS}.on_miss", "what a missed target does")
    if "on_miss" in entry and entry["on_miss"] not in misses:
        raise ConfigError(
            f"{where}.on_miss",
            f"is {entry['on_miss']!r}; the surface states {' | '.join(misses)}.",
        )
    if "timeout_minutes" in entry:
        minutes = entry["timeout_minutes"]
        if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not minutes > 0:
            raise ConfigError(
                f"{where}.timeout_minutes", f"is {minutes!r}; it is a number above zero (§ 60)."
            )
    if "against" not in entry:
        return
    if "workflow" in entry:
        raise ConfigError(
            f"{where}.against",
            "is stated beside `workflow`: a host run measures what it stands up itself (§ 60).",
        )
    against = as_text(entry["against"])
    stated = as_blocks(_absent_as(_get(data, "deploy"), []))
    found = next((one for one in stated if one.get("name") == against), None)
    if found is None:
        raise ConfigError(
            f"{where}.against",
            f"names {against!r}, which no `deploy` entry carries. It names "
            f"{', '.join(repr(one.get('name')) for one in stated) or 'none'} (§ 33).",
        )
    if found.get("not_live") is not True:
        raise ConfigError(
            f"{where}.against",
            f"names {against!r}, which does not state `not_live: true`. A live environment is "
            "never measured (§ 60).",
        )
    if against != _get(data, TRY_IT_TARGET) and not as_text(
            as_block(_get(data, "verify.identity")).get(against)).strip():
        raise ConfigError(
            f"{where}.against",
            f"names {against!r}, which is not `{TRY_IT_TARGET}` and carries no "
            "`verify.identity` command, so nothing says which commit it serves (§ 60).",
        )


def _performance_root_facet(data: Block, roots: dict[str, Block]) -> None:
    named = ", ".join(repr(key) for key in roots)
    for index, entry in enumerate(as_blocks(_get(data, PERFORMANCE_TARGETS))):
        where = f"{PERFORMANCE_TARGETS}[{index}]"
        stated = entry.get("code_root")
        if len(roots) < 2:
            if stated is not None:
                raise ConfigError(
                    f"{where}.code_root",
                    f"is stated while `roots.code` carries one root ({named}), so nothing "
                    "reads it (§ 60).",
                )
            key = next(iter(roots))
        elif not isinstance(stated, str) or stated not in roots:
            raise ConfigError(
                f"{where}.code_root",
                f"is {stated!r}; where `roots.code` carries several roots a target names the "
                f"one its command runs in: {named} (§ 60).",
            )
        else:
            key = stated
        host = as_block(roots[key].get("host"))
        workflow = entry.get("workflow")
        if workflow is not None:
            own = [as_text(one.get("workflow")) for one in as_blocks(host.get("checks"))]
            if workflow not in own:
                raise ConfigError(
                    f"{where}.workflow",
                    f"is {workflow!r}, which no `host.checks` entry of its root names (§ 2). "
                    f"That root states {', '.join(repr(one) for one in own) or 'none'}.",
                )
            continue
        command = _normalised_command(as_text(entry.get("command")))
        for record in mirrored_runs({**data, "host": host}):
            if record.get("normalised") == command:
                raise ConfigError(
                    f"{where}.workflow",
                    f"is not stated, and the host run {record.get('workflow')!r} mirrors this "
                    "command, so a local run of it is refused (§ 18). Name that workflow (§ 60).",
                )


def _validate_type_check_baseline(data: Block, carrier: Value) -> None:
    """§ 54's baseline: the files the checkers fail on today, read only under a checker.

    ⛔ An empty list is refused rather than read as no baseline: once its last
    file passes the key is removed, and the ratchet goes with it, so an empty
    list is never kept as a mechanism one line away from reuse.
    """
    if not _has(data, TYPE_CHECK_BASELINE):
        return
    baseline = _get(data, TYPE_CHECK_BASELINE)
    if carrier != TYPE_CHECK_CHECKER:
        raise ConfigError(
            TYPE_CHECK_BASELINE,
            f"is stated beside `{TYPE_CHECK_CARRIER}: {carrier}`; a baseline names what "
            f"the checkers fail on today and is read only under `{TYPE_CHECK_CHECKER}` "
            "(§ 54).",
        )
    if not isinstance(baseline, list) or not baseline:
        raise ConfigError(
            TYPE_CHECK_BASELINE,
            f"is {baseline!r}; it lists the files the checkers fail on today. Once the "
            "last one passes the key is removed, and the ratchet with it, so an empty "
            "baseline is not kept (§ 54).",
        )
    seen: set[str] = set()
    for index, entry in enumerate(baseline):
        where = f"{TYPE_CHECK_BASELINE}[{index}]"
        path = os.path.normpath(
            _a_document(entry, where, "a file the checkers fail on today", "§ 54")
        )
        if path in seen:
            raise ConfigError(where, f"names {entry!r} twice; a file is baselined once (§ 54).")
        seen.add(path)
    # ⛔ A host run mirroring a checker exits red while any file is baselined, and
    # § 13's `gate_green` reads that exit, so the gate would read red on every
    # change. The checker is the ratchet's to run while the baseline stands.
    try:
        hosted = {as_text(record.get("normalised")): as_text(record.get("workflow"))
                  for record in mirrored_runs(data)}
    except ConfigError:
        return  # the host facet's own rule refuses that shape, naming its key
    for index, checker in enumerate(as_blocks(_get(data, TYPE_CHECK_CHECKERS))):
        workflow = hosted.get(" ".join(as_text(checker.get("command")).split()))
        if workflow:
            raise ConfigError(
                TYPE_CHECK_BASELINE,
                f"is stated while the host run {workflow!r} mirrors "
                f"`{TYPE_CHECK_CHECKERS}[{index}].command`. That run exits red for as long as "
                "any file is baselined, so the gate would read red on every change. While "
                "the baseline stands, the checker is run by the ratchet and is not a host "
                "check (§ 54).",
            )


def _validate_practices(data: Block) -> None:
    """§ 59's sources and record: globs, and one file inside the tree.

    `lookup` is an alternation, marked and answered before this runs. What is
    here is what no marker reaches: each source is a repository-relative glob,
    and the record is one repository-relative path.

    ⛔ Nothing here asks whether a glob matches or the record exists. A glob is
    resolved against a tree when the step runs, and a record is created by the
    first correction written into it.
    """
    sources = _get(data, PRACTICES_SOURCES)
    if sources is not None:
        if not isinstance(sources, list):
            raise ConfigError(
                PRACTICES_SOURCES,
                f"is {sources!r}; it is a list of globs relative to the code root (§ 59), "
                "and `[]` where the project names no document.",
            )
        for index, glob in enumerate(sources):
            _a_document(
                glob,
                f"{PRACTICES_SOURCES}[{index}]",
                "a glob a document stating this project's practices matches",
                "§ 59",
            )
            if isinstance(glob, str) and os.path.normpath(glob).split(os.sep)[0] == "..":
                raise ConfigError(
                    f"{PRACTICES_SOURCES}[{index}]",
                    f"is {glob!r}, which leaves the tree. A practice the design is read "
                    "against is stated in the repository (§ 59), so a source is a glob inside it.",
                )
    record = _get(data, PRACTICES_RECORD)
    if record is not None:
        _a_document(
            record,
            PRACTICES_RECORD,
            "the one file a person's preferences and design corrections are kept in",
            "§ 59",
        )
        if isinstance(record, str) and os.path.normpath(record).split(os.sep)[0] == "..":
            raise ConfigError(
                PRACTICES_RECORD,
                f"is {record!r}, which leaves the tree. The record is committed with the fix a "
                "correction came from (§ 59), so it is a path inside the repository.",
            )


def _validate_product_documents(data: Block) -> None:
    facet = _get(data, PRODUCT_DOCUMENTS_KEY)
    if facet is None:
        return
    if not isinstance(facet, dict):
        raise ConfigError(PRODUCT_DOCUMENTS_KEY, f"is {facet!r}; it is a block (§ 62).")
    files = facet.get("files")
    if files == PRODUCT_DOCUMENTS_NONE:
        return
    if not isinstance(files, list) or not files:
        raise ConfigError(
            PRODUCT_DOCUMENTS_FILES,
            f"is {files!r}; it is a non-empty list of globs relative to the code root, or "
            f"`{PRODUCT_DOCUMENTS_NONE}` for a project that lists no document (§ 62).",
        )
    for index, glob in enumerate(files):
        where = f"{PRODUCT_DOCUMENTS_FILES}[{index}]"
        _a_document(glob, where, "a glob a document describing the product matches", "§ 62")
        if ".." in as_text(glob).split("/"):
            raise ConfigError(
                where,
                f"is {glob!r}, which leaves the tree. A document is corrected on the change's own "
                "branch (§ 62), so a glob stays inside the repository.",
            )


# § 57's facet: the level a role or a shipped agent runs at. The two words a
# model may be stated as beside a name are spelled once, here, and read by the
# carrier (`levels.py`) rather than written there a second time.
LEVELS_KEY = "levels"
LEVELS_COMPOSING_MODEL = f"{LEVELS_KEY}.composing.model"
LEVELS_COMPOSING_EFFORT = f"{LEVELS_KEY}.composing.effort"
LEVELS_STATED = f"{LEVELS_KEY}.stated"
LEVEL_SUBJECTS = ("role", "agent")
LEVEL_HALVES = ("model", "effort")
# The part of a role an entry may state a level for apart from the role as a whole, by role key.
# ⛔ One today: implement's edits, the work § 57's role table puts in the agent, which a project
# may state lower than the session (#796). A part is read nowhere else, so a key here is the whole
# of what admits one.
LEVEL_PART = "part"
LEVEL_PARTS: dict[str, tuple[str, ...]] = {"implement": ("edits",)}
LEVEL_FIXED = "fixed"
RADIUS_AGENTS = ("critic", "planner")
RADIUS_KEY = f"{LEVELS_KEY}.radius"
RADIUS_MODE = f"{RADIUS_KEY}.mode"
RADIUS_READ = "read"
RADIUS_GUARDED = f"{RADIUS_KEY}.guarded"
RADIUS_IRREVERSIBLE = f"{RADIUS_KEY}.irreversible"
RADIUS_UNCOUNTED = f"{RADIUS_KEY}.uncounted"
RADIUS_SMALL = f"{RADIUS_KEY}.dependents.small"
RADIUS_LARGE = f"{RADIUS_KEY}.dependents.large"
LEVEL_INHERIT = "inherit"
LEVEL_STRONGEST = "strongest"
AGENTS_DIRECTORY = os.path.join(PLUGIN_ROOT, "agents")
SHIPPED_SKILLS = os.path.join(PLUGIN_ROOT, "skills")
# How a skill declares the role it carries, and the word a skill that is no leg of the loop
# declares instead (§ Whether a project can adopt this procedure at all). ⛔ Read inside a fenced
# yaml block only, as the adoption check reads it: at the start of a markdown line the same text is
# a level-one heading, and a reader matching it there disagrees with that check about a skill.
DECLARATION_FENCE = re.compile(r"^```yaml\s*$(?P<body>.*?)^```\s*$", re.M | re.S)
CARRIER_DECLARATION = re.compile(r"^# carrier: (?P<key>[a-z_]+)\s*$", re.M)
NO_ROLE = "beside"
# A role's procedure is its skill file and every file directly under its references directory,
# each of which the skill file names with the condition a run reads it on (§ 38). ⛔ One level:
# a file under a directory below that one is no part of the role, so it is not read here.
SKILL_FILE = "SKILL.md"
SKILL_REFERENCES = "references"


def role_files(directory: str) -> list[str]:
    """The files one role's procedure is written in: its skill file, then each reference by name."""
    found = [os.path.join(directory, SKILL_FILE)]
    references = os.path.join(directory, SKILL_REFERENCES)
    if os.path.isdir(references):
        found += sorted(
            os.path.join(references, name) for name in os.listdir(references)
            if name.endswith(".md") and os.path.isfile(os.path.join(references, name))
        )
    return found


def role_text(directory: str) -> str:
    """One role's procedure as one text, which every probe of what a role says reads.

    ⛔ A passage moved from the skill file into a reference is still the role's, so a probe
    reading the skill file alone reddens on a move and stays green on nothing it should.
    Raises `OSError` where the directory holds no skill file.
    """
    parts: list[str] = []
    for path in role_files(directory):
        with open(path, encoding="utf-8") as handle:
            parts.append(handle.read())
    return "\n".join(parts)


def role_declaration(directory: str) -> str | None:
    """The carrier key one role declares, read off its skill file and never off a reference.

    ⛔ The declaration is read from the skill file and declared nowhere else (§ Whether a project
    can adopt this procedure at all), so a reference quoting one declares nothing, and inside a
    fenced yaml block, so a heading of the same shape declares nothing either.
    Raises `OSError` where the directory holds no skill file.
    """
    with open(os.path.join(directory, SKILL_FILE), encoding="utf-8") as handle:
        text = handle.read()
    for fence in DECLARATION_FENCE.finditer(text):
        found = CARRIER_DECLARATION.search(fence.group("body"))
        if found:
            return found.group("key")
    return None


def probe_follows_a_move(
    text: str, phrase: str, probe: Callable[[str], bool]
) -> tuple[bool, bool]:
    """Whether a probe of a role's text holds a phrase moved into a reference, and only there.

    Plants the role twice, its skill file being `text` without `phrase` both times: once with the
    phrase in a reference, which the probe must hold green, and once with it in neither file,
    which it must hold red. Returns the two answers, each `True` where the probe behaved.
    """
    answers: list[bool] = []
    for moved in (phrase, ""):
        with tempfile.TemporaryDirectory() as planted:
            os.makedirs(os.path.join(planted, SKILL_REFERENCES))
            with open(os.path.join(planted, SKILL_FILE), "w", encoding="utf-8") as handle:
                handle.write(text.replace(phrase, ""))
            with open(os.path.join(planted, SKILL_REFERENCES, "moved.md"), "w",
                      encoding="utf-8") as handle:
                handle.write(moved + "\n")
            answers.append(probe(role_text(planted)) == bool(moved))
    return answers[0], answers[1]


def shipped_roles() -> list[str]:
    """The key of every role the toolkit ships a skill for, read off each skill's declaration."""
    keys: set[str] = set()
    try:
        names = os.listdir(SHIPPED_SKILLS)
    except OSError:
        return []
    for name in names:
        try:
            key: str = role_declaration(os.path.join(SHIPPED_SKILLS, name)) or NO_ROLE
        except OSError:
            continue
        if key != NO_ROLE:
            keys.add(key)
    return sorted(keys)


def role_keys(data: Value) -> list[str]:
    """Every role a level may be stated for: the shipped ones, and the ones `carriers` maps."""
    mapped = _get(data, "carriers")
    return sorted({*shipped_roles(), *(mapped if isinstance(mapped, dict) else {})})


def shipped_agents() -> list[str]:
    """The agents the toolkit ships, each by the name its definition's file carries."""
    try:
        names = os.listdir(AGENTS_DIRECTORY)
    except OSError:
        return []
    return sorted(name[:-3] for name in names if name.endswith(".md"))


def _validate_radius(data: Block) -> None:
    declined = declined_by(RADIUS_MODE)
    if _has(data, declined):
        reason = _get(data, declined)
        if _get(data, RADIUS_MODE) is not None:
            raise ConfigError(
                declined,
                f"is stated beside `{RADIUS_MODE}`; § 57 states it in the mode's place. Delete "
                "whichever of the two is not meant.",
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                declined,
                f"is {reason!r}; it is the sentence saying why no change's radius is read (§ 57).",
            )
    for path in (RADIUS_GUARDED, RADIUS_IRREVERSIBLE, RADIUS_UNCOUNTED):
        globs = _get(data, path)
        if globs is None:
            continue
        if not isinstance(globs, list) or not all(
            isinstance(glob, str) and glob.strip() for glob in globs
        ):
            raise ConfigError(
                path,
                f"is {globs!r}; it is a list of globs over whole paths from the repository's "
                "top, and `[]` where there is none (§ 57).",
            )
    counts: dict[str, int] = {}
    for path in (RADIUS_SMALL, RADIUS_LARGE):
        count = _get(data, path)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ConfigError(
                path, f"is {count!r}; it is a number of files, a whole one of zero or more (§ 57).")
        counts[path] = count
    if counts[RADIUS_SMALL] >= counts[RADIUS_LARGE]:
        raise ConfigError(
            RADIUS_SMALL,
            f"is {counts[RADIUS_SMALL]}, and `{RADIUS_LARGE}` is {counts[RADIUS_LARGE]}. The "
            "first is below the second, or one file would read both small and large (§ 57).",
        )


def _validate_levels(data: Block, facts: Facts) -> None:
    """§ 57's entries, each one a level a role or a shipped agent is stated at.

    The composing effort is an alternation and is answered by its marker before
    this runs. What is here is what no marker reaches: an entry's shape, the one
    subject it names, and that no subject is stated twice.
    """
    model = _get(data, LEVELS_COMPOSING_MODEL)
    if model is not None and (not isinstance(model, str) or not model.strip()):
        raise ConfigError(
            LEVELS_COMPOSING_MODEL,
            f"is {model!r}; it is `{LEVEL_STRONGEST}`, `{LEVEL_INHERIT}`, a model alias or "
            "a model's full name (§ 57).",
        )
    # ⛔ A half written with no value is refused rather than read as anything: read as the
    # default it states a value nobody wrote, and read as `inherit` it lowers a composing role
    # by an absence, which § 57 forbids.
    composing = _get(data, f"{LEVELS_KEY}.composing")
    for half in LEVEL_HALVES:
        if isinstance(composing, dict) and half in composing and composing[half] is None:
            raise ConfigError(
                f"{LEVELS_KEY}.composing.{half}",
                f"is written with no value. State one, `{LEVEL_INHERIT}` included, or take "
                "the key out to keep the default (§ 57).",
            )
    _validate_radius(data)
    entries = _get(data, LEVELS_STATED)
    if entries is None:
        return
    if not isinstance(entries, list):
        raise ConfigError(
            LEVELS_STATED,
            f"is {entries!r}; § 57 states it as a list of entries, each naming a `role` "
            "or an `agent` and the `model`, the `effort` or both it runs at.",
        )
    efforts = vocabulary(facts, f"{LEVELS_STATED}.effort", "a stated effort")
    agents = shipped_agents()
    roles = role_keys(data)
    seen: set[tuple[str, str, str | None]] = set()
    for index, entry in enumerate(entries):
        where = f"{LEVELS_STATED}[{index}]"
        entry = entry if isinstance(entry, dict) else {}
        named = [part for part in LEVEL_SUBJECTS if entry.get(part) is not None]
        if len(named) != 1:
            raise ConfigError(
                where,
                f"names {' and '.join(named) or 'neither'} of `role` and `agent`. An entry "
                "states the level of exactly one of them (§ 57).",
            )
        subject = named[0]
        name = entry[subject]
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"{where}.{subject}", f"is {name!r}; it is a name (§ 57).")
        if subject == "agent" and name not in agents:
            raise ConfigError(
                f"{where}.agent",
                f"names {name!r}, and the toolkit ships {', '.join(agents) or 'no agent'}. "
                "A level stated for an agent nothing dispatches applies to nothing (§ 57).",
            )
        if subject == "role" and name not in roles:
            raise ConfigError(
                f"{where}.role",
                f"names {name!r}, and a role's key is one of {', '.join(roles)}: the key a "
                "shipped skill declares, or one `carriers` maps. A level stated for a role "
                "nothing enters applies to nothing (§ 57).",
            )
        halves = [half for half in LEVEL_HALVES if entry.get(half) is not None]
        if not halves:
            raise ConfigError(
                where,
                "states neither a `model` nor an `effort`, so it states no level (§ 57).",
            )
        stated_model = entry.get("model")
        if stated_model is not None and (
            not isinstance(stated_model, str) or not stated_model.strip()
        ):
            raise ConfigError(
                f"{where}.model",
                f"is {stated_model!r}; it is `{LEVEL_STRONGEST}`, `{LEVEL_INHERIT}`, a "
                "model alias or a model's full name (§ 57).",
            )
        effort = entry.get("effort")
        if effort is not None and effort not in efforts:
            raise ConfigError(
                f"{where}.effort",
                f"is {effort!r}; § 57 allows {' | '.join(efforts)}.",
            )
        if entry.get(LEVEL_FIXED) is not None:
            if not isinstance(entry[LEVEL_FIXED], bool):
                raise ConfigError(
                    f"{where}.{LEVEL_FIXED}",
                    f"is {entry[LEVEL_FIXED]!r}; it is `true` or `false` (§ 57).",
                )
            if subject != "agent" or name not in RADIUS_AGENTS:
                raise ConfigError(
                    f"{where}.{LEVEL_FIXED}",
                    f"is stated for the {subject} {name!r}, and a radius moves only "
                    f"{' and '.join(RADIUS_AGENTS)} (§ 57).",
                )
        stated_part = entry.get(LEVEL_PART)
        part: str | None = None
        if stated_part is not None:
            parts = LEVEL_PARTS.get(name, ()) if subject == "role" else ()
            if not parts:
                admitting = ", ".join(f"the role {role!r}" for role in LEVEL_PARTS)
                raise ConfigError(
                    f"{where}.{LEVEL_PART}",
                    f"is stated on the {subject} {name!r}, and a part is stated only on "
                    f"{admitting} (§ 57).",
                )
            if not isinstance(stated_part, str) or stated_part not in parts:
                raise ConfigError(
                    f"{where}.{LEVEL_PART}",
                    f"is {stated_part!r}; the role {name!r} has the part(s) "
                    f"{', '.join(parts)} (§ 57).",
                )
            part = stated_part
        if (subject, name, part) in seen:
            what = f"the {part} part of the {subject}" if part else f"the {subject}"
            raise ConfigError(
                where,
                f"states {what} {name!r} a second time. Two levels for one "
                f"{subject} have no reading of which one it runs at (§ 57).",
            )
        seen.add((subject, name, part))


# § 46's two keys whose values no marker constrains: how many critics run, and
# the budget. Both are counts.
CRITICS_KEY = "critics"
CRITIC_AREAS_KEY = "critic_areas"
CRITIC_AREAS_BY_CHANGE = "by_change"
GOAL_BUDGET_PATH = "goal.budget"
ATTEMPTS_PATH = "orchestration.attempts"
WIDTH_PATH = "orchestration.width"
QA_PASSES_KEY = "qa_passes"


MERGE_TIERS_KEY = "merge.tiers"
MERGE_KEYS = {"mode", "tiers", "absent_reason", "revisit_when"}
MERGE_TIER_BOUNDS = ("max_changed_lines", "max_deleted_lines")


def _validate_merge_tiers(data: Block) -> None:
    """§ 49's tiers: what the merge policy reads a change against.

    ⛔ Refused at load rather than when a change is read: a tier that holds no
    path, a bound that is no count, or a name the record cannot tell apart would
    otherwise reach a merge as a policy admitting nothing, or the wrong thing.
    """
    if _get(data, "merge.mode") != "auto_when_proven":
        return
    unknown = sorted(str(key) for key in set(as_block(data.get("merge"))) - MERGE_KEYS)
    if unknown:
        raise ConfigError(
            f"merge.{unknown[0]}",
            "is no key of `merge`. Under `merge.mode: auto_when_proven` it is refused rather than "
            f"reported, since it may be a limit written under another name than `{MERGE_TIERS_KEY}` "
            "(§ 49).",
        )
    if not _has(data, MERGE_TIERS_KEY):
        return
    tiers = _get(data, MERGE_TIERS_KEY)
    if not isinstance(tiers, list) or not tiers:
        raise ConfigError(
            MERGE_TIERS_KEY,
            f"is {tiers!r}; written, it is a list of one tier or more. Leave the key out where "
            "no path or size limit is wanted (§ 49).",
        )
    seen: set[str] = set()
    for index, entry in enumerate(tiers):
        where = f"{MERGE_TIERS_KEY}[{index}]"
        tier = entry if isinstance(entry, dict) else {}
        name = tier.get("name")
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ConfigError(
                where,
                f"names {name!r}; each tier carries a name, stated once, which the record the "
                "policy writes carries (§ 49).",
            )
        seen.add(name)
        paths = tier.get("paths")
        if not isinstance(paths, list) or not paths or not all(
            isinstance(path, str) and path.strip() for path in paths
        ):
            raise ConfigError(
                where,
                f"states the globs {paths!r}; a tier is a list of one glob or more, each a "
                "path read from the repository's top (§ 49).",
            )
        for bound in MERGE_TIER_BOUNDS:
            value = tier.get(bound)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ConfigError(
                    f"{where}.{bound}",
                    f"is {value!r}; a tier's bound is a whole number of zero or more (§ 49).",
                )
        strays = sorted(set(tier) - {"name", "paths", *MERGE_TIER_BOUNDS})
        if strays:
            raise ConfigError(
                where,
                f"states {', '.join(strays)}, which § 49 does not declare for a tier.",
            )


def _validate_loop_settings(data: Block, facts: Facts) -> None:
    """§ 46's `critics` and `goal.budget`, which the markers leave open.

    The defaults and the `# unread` resolution are the markers'. What is here is
    what a count has to be: a whole number of one or more, and not a boolean,
    which YAML reads as a number. ⛔ Run before the unread resolution, so a
    count that is no count is refused rather than resolved away.
    """
    critics = _get(data, CRITICS_KEY)
    if critics is not None and (
        isinstance(critics, bool) or not isinstance(critics, int) or critics < 1
    ):
        raise ConfigError(
            CRITICS_KEY,
            f"is {critics!r}; it is how many critics read a diff, a whole number of one or "
            "more (§ 46, § 45). None at all would take away the reviewing role's delegated read.",
        )
    budget = _get(data, GOAL_BUDGET_PATH)
    if _has(data, GOAL_BUDGET_PATH) and (
        isinstance(budget, bool) or not isinstance(budget, int) or budget < 1
    ):
        raise ConfigError(
            GOAL_BUDGET_PATH,
            f"is {budget!r}; it is the returns a goal may spend, a whole number of "
            "one or more (§ 46). Zero would not bound the returns but forbid them.",
        )
    attempts = _get(data, ATTEMPTS_PATH)
    if _has(data, ATTEMPTS_PATH) and (
        isinstance(attempts, bool) or not isinstance(attempts, int) or attempts < 1
    ):
        raise ConfigError(
            ATTEMPTS_PATH,
            f"is {attempts!r}; it is how many implementations of an item a pipeline runs side "
            "by side, a whole number of one or more (§ 46, § 50). Zero would run none.",
        )
    width = _get(data, WIDTH_PATH)
    if _has(data, WIDTH_PATH) and (
        isinstance(width, bool) or not isinstance(width, int) or width < 1
    ):
        raise ConfigError(
            WIDTH_PATH,
            f"is {width!r}; it is how many item pipelines one link of a grouping's run runs "
            "side by side, a whole number of one or more (§ 46, § 51). Zero would run none.",
        )
    passes = _get(data, QA_PASSES_KEY)
    if _has(data, QA_PASSES_KEY) and (
        isinstance(passes, bool) or not isinstance(passes, int) or passes < 1
    ):
        raise ConfigError(
            QA_PASSES_KEY,
            f"is {passes!r}; it is how many QA critic passes may refuse on one head before the "
            "person is asked, a whole number of one or more (§ 46, § 48). Zero would ask "
            "before any critic read the work.",
        )
    if _get(data, "contract.scope") == "grouping":
        named = _get(data, "contract.grouping")
        groupings, _ = _groupings(data, facts)
        # ⛔ The single form stating `carrier: none` is the project planning into no grouping,
        # so it carries none for a contract to name, whatever key it is read under.
        carried = {name: entry for name, entry in groupings.items()
                   if entry.get("carrier") != "none"}
        if isinstance(named, str) and named and named not in carried:
            raise ConfigError(
                "contract.grouping",
                f"names {named!r}, which is no grouping this project carries. It carries "
                + (", ".join(repr(k) for k in sorted(carried)) if carried else "none")
                + "; the single form is named `grouping` (§ 46, § 4.8).",
            )


def _validate_open_questions(data: Block) -> None:
    """§ 5's open questions: the mark it sets, and the heading it writes under.

    The alternations and defaults are marked and answered before this runs.
    What is here is the two rules no marker can state: that `file_marked` has
    exactly one `label_absent` to take its mark from, and that `heading` is
    stated under `section` and only there.
    """
    mode = _get(data, f"{OPEN_QUESTIONS_KEY}.mode")
    written_on = _get(data, f"{OPEN_QUESTIONS_KEY}.written_on")
    heading = _get(data, f"{OPEN_QUESTIONS_KEY}.heading")
    if mode == OPEN_QUESTIONS_MARKED:
        marks = _marks(data)
        if len(marks) != 1:
            held = (
                "configures none" if not marks else
                f"configures {len(marks)} -- "
                + ", ".join(f"readiness[{index}]" for index, _ in marks)
            )
            raise ConfigError(
                f"{OPEN_QUESTIONS_KEY}.mode",
                f"is `{OPEN_QUESTIONS_MARKED}` while `readiness` {held} "
                f"`{MARK_CHECK}`. The item is filed carrying that check's label, "
                "which is the one mark the gate refuses (§ 5): with none there is "
                "no mark that holds the item back, and with several the filing "
                "role would be choosing which one it carries.",
            )
    blank = heading is None or (isinstance(heading, str) and not heading.strip())
    if written_on == OPEN_QUESTIONS_SECTION and blank:
        raise ConfigError(
            f"{OPEN_QUESTIONS_KEY}.heading",
            f"required when `written_on` is `{OPEN_QUESTIONS_SECTION}`: it is the "
            "heading the open questions are written under in the item's body, in "
            "the item's own language (§ 5).",
        )
    if written_on != OPEN_QUESTIONS_SECTION and not blank:
        raise ConfigError(
            f"{OPEN_QUESTIONS_KEY}.heading",
            f"is stated while `written_on` is {written_on!r}, under which the "
            "questions go in a comment and nothing reads a heading (§ 5).",
        )


def _validate_spec_corpus(data: Block) -> None:
    """§ 39's two glob lists, and the keys stated beside a carrier that reads none.

    The carrier's alternation and the requiredness of the lists are marked and
    answered before this runs; what is here is what each glob has to **be**,
    which is the division §§ 31, 32, 33, 34 and 38 already have.

    ⛔ **Which grouping the corpus hangs off is not here**, and the division is
    stated rather than left to be found: that rule needs § 4.8's *carried* set
    rather than the raw block, so it is `_spec_corpus_grouping` and runs where
    that set exists.

    ⛔ **Every arm refuses rather than skipping**, and the direction is the one
    § 39 exists for: a corpus read at the wrong ref is a confident wrong answer
    in the step whose whole value is confidence, and nothing downstream of this
    reader can see which ref it was.
    """
    carrier = _get(data, SPEC_CORPUS_CARRIER)
    if carrier != SPEC_CORPUS_REPOSITORY:
        # ⛔ The complement is **not** silence, which is § 38's own arm one
        # section over: a glob stated beside a carrier that reads none is a
        # corpus somebody configured and nothing opens.
        stated = [
            key
            for key in ("files", "load_bearing", GROUPING_ENTRY_KEY, WHILE_WORKING)
            if _states(_get(data, SPEC_CORPUS_KEY), key)
        ]
        if stated:
            raise ConfigError(
                f"{SPEC_CORPUS_KEY}.{stated[0]}",
                f"is stated while `{SPEC_CORPUS_CARRIER}` is {carrier!r}, which "
                "reads none of it (§ 39). A project that keeps no corpus of its "
                "own in this repository states the carrier and its reason; one "
                f"that does states the carrier as `{SPEC_CORPUS_REPOSITORY}`.",
            )
        return

    for key in ("files", "load_bearing"):
        value = _get(data, f"{SPEC_CORPUS_KEY}.{key}")
        if not isinstance(value, list):
            raise ConfigError(
                f"{SPEC_CORPUS_KEY}.{key}",
                "must be a list of globs relative to the code root (§ 39). One "
                "glob written as a bare string is a list of one and is written "
                "as such, so that a second can be added without changing shape.",
            )
        for index, glob in enumerate(value):
            _a_document(
                glob,
                f"{SPEC_CORPUS_KEY}.{key}[{index}]",
                "a glob a document of the corpus matches",
                "§ 39",
            )
    # ⛔ `files: []` is refused and `load_bearing: []` is not, which is § 39's
    # own pair and § 38's division between a marker's question and a shape
    # rule's: an empty corpus is a read that opens nothing while reading as one
    # that opens something, and `carrier: none` is how a project says that
    # instead -- while an empty load-bearing list is a project stating that every
    # document in its corpus is reached by keyword.
    if not _get(data, f"{SPEC_CORPUS_KEY}.files"):
        raise ConfigError(
            f"{SPEC_CORPUS_KEY}.files",
            "carries no glob (§ 39), so the corpus is empty and the read that "
            "would surface a contradiction opens nothing -- which reports *no "
            "contradiction* for a reason that has nothing to do with the "
            "specification. A project with no corpus states `carrier: none` "
            "with its reason instead.",
        )
    _validate_while_working(data)


def _validate_while_working(data: Block) -> None:
    """§ 39's `while_working`: which working roles read the corpus, and what narrows it.

    ⛔ **Absent is the filing role alone**, which is how a project stating
    nothing new reads its corpus as it did. What is refused is every shape that
    would read as a narrowing or a role while being neither.
    """
    where = f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}"
    block = _get(data, where)
    if block is None:
        return
    if not isinstance(block, dict):
        raise ConfigError(
            where,
            "must be a block carrying `roles` and, optionally, `files` (§ 39).",
        )
    unknown = sorted(set(block) - {"roles", "files"})
    if unknown:
        raise ConfigError(
            f"{where}.{unknown[0]}",
            "is not a key of this block, which carries `roles` and `files` (§ 39).",
        )
    roles = block.get("roles")
    if not isinstance(roles, list) or not roles:
        raise ConfigError(
            f"{where}.roles",
            "must be a non-empty list of the working roles that read the corpus "
            f"-- {', '.join(repr(role) for role in WORKING_READERS)} (§ 39). A "
            "block naming none is a project that reads at filing alone, which "
            "is said by leaving the block out.",
        )
    for index, role in enumerate(roles):
        # ⛔ The filing role is refused here too: it reads wherever a corpus is
        # carried, so naming it would be an entry that changes nothing (§ 39).
        if role not in WORKING_READERS:
            raise ConfigError(
                f"{where}.roles[{index}]",
                f"is {role!r}, and the roles that read the corpus while the "
                f"work is done are {', '.join(repr(r) for r in WORKING_READERS)} "
                "(§ 39). The filing role is not one of them: it reads wherever "
                "a corpus is carried.",
            )
    if len(set(roles)) != len(roles):
        raise ConfigError(f"{where}.roles", "names one role twice (§ 39).")
    if "files" not in block:
        return
    narrowing = block["files"]
    if not isinstance(narrowing, list) or not narrowing:
        raise ConfigError(
            f"{where}.files",
            "must be a non-empty list of globs (§ 39). A narrowing to nothing "
            "is a read that opens nothing while reading as one that opens "
            "something; a role that should read nothing is left out of `roles`.",
        )
    for index, glob in enumerate(narrowing):
        _a_document(
            glob,
            f"{where}.files[{index}]",
            "a glob narrowing what the working roles load",
            "§ 39",
        )


def _spec_corpus_grouping(data: Block, carried: dict[str, Block], collection: bool) -> None:
    """§ 39's corpus against § 4.8's carried groupings: which ref it is read at.

    ⛔ **Called from `_grouping_facet` and not from `_validate_spec_corpus`**,
    because the set it has to read is the one § 4.8's own rules produced: a
    grouping whose carrier is `none` is written and then dropped there, so the
    raw block still carries it and a second resolution here would have found a
    grouping the gate does not. ⚠️ **Measured on this facet's own plant**: asked
    against the raw block, a project planning in no grouping was refused for
    stating no `ref_prefix` — the right colour under the wrong key, and a plant
    certifying the wrong arm.
    """
    if _get(data, SPEC_CORPUS_CARRIER) != SPEC_CORPUS_REPOSITORY:
        return
    named = _get(data, SPEC_CORPUS_GROUPING)
    if not carried:
        # ⛔ The **facet's** key and not this one, which is § 5's rule for the
        # same pair: the remedy is a decision about what this project plans in,
        # and naming the key here would send whoever reads it to the half that
        # is correct.
        stated = " ".join(str(_get(data, f"{GROUPING_KEY}.absent_reason")).split())
        raise ConfigError(
            f"{GROUPING_KEY}.carrier",
            f"is `none` while `{SPEC_CORPUS_CARRIER}` is "
            f"`{SPEC_CORPUS_REPOSITORY}`, which reads a grouping's `ref_prefix` "
            "to compose the ref the corpus is read at (§ 39). With no grouping "
            "there is no version, so there is no second copy of the corpus and "
            "the tree is the only one there is. The facet's own stated reason "
            f"for planning in no grouping is: {stated!r}. Carry the facet, or "
            "state this one's carrier as `none`.",
        )
    if named is None:
        # ⛔ Named where there are several and omitted where there is one, which
        # is § 5's rule for the same key: the single form resolves to one entry,
        # so a name there would spell a key the configuration already states --
        # and a facet naming none where there are two is a stop rather than the
        # first of them.
        if len(carried) > 1:
            raise ConfigError(
                SPEC_CORPUS_GROUPING,
                f"is not stated, while `{GROUPING_KEY}` carries "
                f"{', '.join(repr(k) for k in sorted(carried))}. Which grouping's "
                "value the corpus is read at is this project's statement and not "
                "this reader's to choose, the wrong one being a copy of the "
                "specification that reads as current (§ 39, § 4.8).",
            )
        name = next(iter(carried))
    else:
        if not collection:
            raise ConfigError(
                SPEC_CORPUS_GROUPING,
                f"names the grouping {named!r}, while `{GROUPING_KEY}` is written "
                f"as one block and resolves to the single entry `{ONE_GROUPING}`. "
                "The name would be the entry spelling a key the configuration "
                "already states (§ 39, § 4.8).",
            )
        if not isinstance(named, str) or named not in carried:
            raise ConfigError(
                SPEC_CORPUS_GROUPING,
                f"names the grouping {named!r}, which `{GROUPING_KEY}` does not "
                f"carry — it carries {', '.join(repr(k) for k in sorted(carried))} "
                "(§ 4.8).",
            )
        name = named
    # ⛔ The prefix and not the `kind`: § 39 states that `kind` is what a grouping
    # is to the plan while this key is what says a ref carries its value, and the
    # shipped example that names its releases with milestones is the measurement
    # that rules out the other reading. What is required is a ref to read at.
    if not as_block(carried[name]).get("ref_prefix"):
        raise ConfigError(
            f"{GROUPING_KEY}.{name}.ref_prefix" if collection
            else f"{GROUPING_KEY}.ref_prefix",
            f"required where `{SPEC_CORPUS_CARRIER}` is "
            f"`{SPEC_CORPUS_REPOSITORY}` and this is the grouping the corpus is "
            "read at: the ref is the prefix joined onto the grouping's own value, "
            "so with no prefix there is no ref and the read would fall back to "
            "the integration branch for every item forever (§ 39, § 4.8).",
        )


def _derivation_cycle(edges: dict[str, list[str]]) -> list[str] | None:
    """One cycle in a `derived_from` record, named in the order it runs.

    ⛔ Returns the cycle rather than a flag, for the reason every refusal on this
    surface names its subject: *the graph has a cycle* is a message a project
    cannot act on, and the walk that found it already holds the path.
    """
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {node: WHITE for node in edges}

    def walk(node: str, path: list[str]) -> list[str] | None:
        colour[node] = GREY
        path.append(node)
        for nxt in edges.get(node, []):
            if colour.get(nxt) == GREY:
                return path[path.index(nxt):] + [nxt]
            if colour.get(nxt) == WHITE:
                found = walk(nxt, path)
                if found:
                    return found
        path.pop()
        colour[node] = BLACK
        return None

    for node in edges:
        if colour[node] == WHITE:
            found = walk(node, [])
            if found:
                return found
    return None


def _validate_create_fields(data: Block) -> None:
    """§ 3's list of the fields a filing sends, held to a shape a filing can read.

    ⛔ Refused at load: every one of these otherwise surfaces at the first filing,
    which is a role holding a finished body and no item.
    """
    entries = _get(data, "tracker.create_fields")
    if entries is None:
        return
    if not isinstance(entries, list):
        raise ConfigError(
            "tracker.create_fields",
            f"is {entries!r}; § 3 states it as a list of entries, each naming a "
            "`field` and optionally the `value` every filing sends in it.",
        )
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        where = f"tracker.create_fields[{index}]"
        name = entry.get("field") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                where,
                f"is {entry!r}, which names no `field`. A value with no field is "
                "one nothing can send (§ 3).",
            )
        if name in seen:
            raise ConfigError(
                where,
                f"names `{name}`, which an entry above already states. Two values "
                "for one field have no reading of which a filing sends (§ 3).",
            )
        seen.add(name)


def _validate_transition_fields(data: Block) -> None:
    """§ 3's fields a move to a status carries, held to a shape a move can send.

    ⛔ Refused at load: each of these otherwise surfaces at the first move to that
    status, which is a role holding a finished change and an item it cannot move.
    """
    key = "tracker.transitions.fields"
    entries = _get(data, key)
    if entries is None:
        return
    if not isinstance(entries, list):
        raise ConfigError(
            key,
            f"is {entries!r}; § 3 states it as a list of entries, each naming a "
            "`status`, a `field` and the `value` a move to that status sends in it.",
        )
    statuses = {
        str(status.get("name"))
        for listed in _status_lists(data)
        for status in _walked(listed)
        if isinstance(status, dict)
    }
    seen: set[tuple[str, Value]] = set()
    for index, entry in enumerate(entries):
        where = f"{key}[{index}]"
        entry = entry if isinstance(entry, dict) else {}
        status, name = entry.get("status"), entry.get("field")
        for part, said in (("status", status), ("field", name)):
            if not isinstance(said, str) or not said.strip():
                raise ConfigError(
                    where,
                    f"names no `{part}`. A move carries a field to one status, so "
                    "an entry missing either half is one nothing can send (§ 3).",
                )
        if not isinstance(status, str) or status not in statuses:
            raise ConfigError(
                where,
                f"names the status `{status}`, which no list of statuses names (§ 4.2). "
                "A move is to one of § 4.2's status words, so a field stated for "
                "another one is never sent (§ 3).",
            )
        if entry.get("value") is None:
            raise ConfigError(
                where,
                f"states no `value` for `{name}`. Nothing else supplies one: a move "
                "is asked for by role and carries what this list states (§ 3).",
            )
        if (status, name) in seen:
            raise ConfigError(
                where,
                f"states `{name}` for `{status}` a second time. Two values for one "
                "field have no reading of which a move sends (§ 3).",
            )
        seen.add((status, name))


# § 7's routes, by the key the surface states them under.
ROUTES_KEY = "carrier_routes"
# The two things an entry may route on. ⛔ Exactly one per entry: an entry naming
# both has no reading of which of them the item has to carry.
ROUTE_ON = ("label", "type")
# Where a project's own carrier of each kind sits under the skills root -- the
# harness's convention for a project-local skill and command, and not a choice
# of this module's. ⚠️ A namespaced carrier is read at no path: where a plugin is
# installed is the harness's alone, so § 7 reports one unestablished.
ROUTE_PLACES = {
    "skill": (".claude", "skills", "{name}", "SKILL.md"),
    "command": (".claude", "commands", "{name}.md"),
}
# The one kind the toolkit ships a route to: the person, who does the work by
# hand. ⛔ It names no carrier and has no place, so a `carrier` beside it is a
# second answer to who does the work and is refused at load.
PERSON_KIND = "person"


def _validate_carrier_routes(data: Block, facts: Facts) -> None:
    """§ 7's routes, each one a carrier the starting role can hand an item to.

    ⛔ Refused at load: each of these otherwise surfaces after an item has been
    gated and claimed, which is a claim held on work nothing can be entered for.
    """
    entries = _get(data, ROUTES_KEY)
    if entries is None:
        return
    if not isinstance(entries, list):
        raise ConfigError(
            ROUTES_KEY,
            f"is {entries!r}; § 7 states it as a list of entries, each naming a "
            "`label` or a `type`, the `carrier` an item carrying it is handed to, "
            "and that carrier's `kind`.",
        )
    kinds = vocabulary(facts, f"{ROUTES_KEY}.kind", "a routed carrier's kind")
    type_carrier = _get(data, "work_item.type.carrier")
    # ⚠️ No values at all where § 4.1 carries no type, so one test refuses both a
    # type that facet does not state and a type where it states none.
    type_values = [] if type_carrier in (None, "none") else [
        str(value) for value in _walked(_get(data, "work_item.type.values"))
    ]
    seen: set[tuple[str, str]] = set()
    for index, entry in enumerate(entries):
        where = f"{ROUTES_KEY}[{index}]"
        entry = entry if isinstance(entry, dict) else {}
        named = [part for part in ROUTE_ON if entry.get(part) is not None]
        if len(named) != 1:
            raise ConfigError(
                where,
                f"names {' and '.join(named) or 'neither'} of `label` and `type`. A "
                "route matches an item on exactly one of them, so an entry naming "
                "neither routes nothing and one naming both has no reading (§ 7).",
            )
        on = named[0]
        value = str(entry[on])
        if on == "type" and value not in type_values:
            raise ConfigError(
                where,
                f"routes on the type {value!r}, and § 4.1 "
                + ("carries no type here"
                   if type_carrier in (None, "none")
                   else f"states only {', '.join(type_values) or 'no values'}")
                + ". A type nothing reads off an item routes nothing (§ 7).",
            )
        carrier = entry.get("carrier")
        if entry.get("kind") == PERSON_KIND:
            if carrier is not None:
                raise ConfigError(
                    where,
                    f"routes to the person and also names the carrier {carrier!r}. A route "
                    "to the person names no carrier: the person does the work by hand, so "
                    "a carrier beside it is a second answer to who does it (§ 7).",
                )
        elif not isinstance(carrier, str) or not carrier.strip():
            raise ConfigError(
                where,
                "names no `carrier`. The route is the carrier an item is handed to, "
                "so an entry without one hands it to nothing; a route to the person "
                "states `kind: person` (§ 7).",
            )
        if entry.get("kind") not in kinds:
            raise ConfigError(
                where,
                f"states the kind {entry.get('kind')!r}; § 7 allows "
                f"{' | '.join(kinds)}, each a carrier with an invocation name.",
            )
        if (on, value) in seen:
            raise ConfigError(
                where,
                f"routes the {on} {value!r} a second time. Two carriers for one "
                "item have no reading of which one the work is entered through (§ 7).",
            )
        seen.add((on, value))


# The two wordings a link type may be read from, as § 3's `tracker.relations`
# names them. ⛔ A side is which wording the item named first reads, never which
# position a call puts it in -- the two run opposite ways on the tracker this was
# written for, and the implementation is what holds the mapping between them.
RELATION_SIDES = ("outward", "inward")


# § 4.2 → A commitment written apart from the move: the values an item is
# committed with, each of which may state a writer of its own.
COMMITMENT_VALUES = ("estimate", "due_date")
COMMITTED_ROLE = "ready"


def _status_lists(data: Block) -> list[Value]:
    """`statuses`, then each type's own list (§ 4.2): every list an item may be held to."""
    by_type = _get(data, f"work_item.type.{STATUSES_BY_TYPE}")
    return [data.get("statuses"), *(by_type.values() if isinstance(by_type, dict) else ())]


def _committed_status(statuses: Value) -> Block | None:
    """The one status whose role is § 4.2's `ready`, or None where none maps it."""
    for status in _walked(statuses):
        if isinstance(status, dict) and status.get("role") == COMMITTED_ROLE:
            return status
    return None


def _validate_commitment_writers(data: Block, facts: Facts) -> None:
    """§ 4.2's writer per commitment value, held where the configuration is read.

    ⛔ Each refusal here is a write that would otherwise happen at the gate: a
    procedure write through a credential `never` says acts as a person, a writer
    for a value nothing carries, and a writer where nothing commits an item.
    """
    for value in COMMITMENT_VALUES:
        at = f"work_item.{value}.writer"
        stated = _get(data, at)
        if stated is None:
            continue
        allowed = vocabulary(facts, "writer", "a commitment value's writer")
        if stated not in allowed:
            raise ConfigError(
                at,
                f"is {stated!r}; § 4.2 takes one of {', '.join(allowed)}.",
            )
        if _get(data, f"work_item.{value}.carrier") == "none":
            raise ConfigError(
                at,
                "names a writer for a value this project carries nowhere "
                "(`carrier: none`), so nothing is written whoever writes it (§ 4.2).",
            )
        status = _committed_status(data.get("statuses"))
        if status is None:
            raise ConfigError(
                at,
                f"names a writer where no status maps the `{COMMITTED_ROLE}` role: "
                "nothing gates an item here, so no commitment is written (§ 4.2).",
            )
        # ⛔ Every list an item may be held to: a type's own workflow whose `ready`
        # status is written `never` refuses the same write the project-wide one does.
        for listed in _status_lists(data):
            held = _committed_status(listed)
            if stated == "procedure" and (held or {}).get("writer") == "never":
                raise ConfigError(
                    at,
                    f"is `procedure` while a `{COMMITTED_ROLE}` status (`{held and held.get('name')}`) "
                    "is written `never`: the tracker credential acts as a person's own account, "
                    "so the procedure writes nothing on it, the commitment included (§ 4.2).",
                )


def _validate_relations(data: Block) -> None:
    """§ 3's non-blocking relations, held to a shape a read-back can name.

    ⛔ Refused at load rather than at the first link: a mapping two names share
    is one the read half cannot answer, and nothing about the write would show
    it -- the link goes through and reads back under whichever name came first.
    """
    relations = _get(data, "tracker.relations")
    if relations is None:
        return
    if not isinstance(relations, dict):
        raise ConfigError(
            "tracker.relations",
            f"is {relations!r}; § 3 states it as a mapping from the project's own "
            "name for a relation to the link type it is written as.",
        )
    claimed: dict[tuple[str, str | None], str] = {}
    for name, entry in relations.items():
        where = f"tracker.relations.{name}"
        kind = entry.get("type") if isinstance(entry, dict) else None
        if not isinstance(kind, str) or not kind.strip() or not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, which names no `type`. A relation with no link type "
                "is one nothing can write (§ 3).",
            )
        side = entry.get("side")
        if side is not None and (not isinstance(side, str) or side not in RELATION_SIDES):
            raise ConfigError(
                f"{where}.side",
                f"is {side!r}; § 3 states the side as one of "
                f"{', '.join(RELATION_SIDES)} -- which wording the first item reads.",
            )
        # ⛔ An unsided name claims both wordings of its type, which is why it
        # collides with a sided one as well as with another unsided one.
        for wording in ((side,) if side else RELATION_SIDES):
            other = claimed.get((kind, wording))
            if other is not None:
                raise ConfigError(
                    where,
                    f"maps `{kind}` read {wording}, which `{other}` already maps. "
                    "The read-back would have two names for one link (§ 3).",
                )
            claimed[(kind, wording)] = str(name)


def _validate_search(data: Block, facts: Facts) -> None:
    """§ 3's `tracker.search`, held to what a search can read.

    ⛔ Refused at load rather than at the first search: a text outside the list the
    surface shows is one no implementation matches in, and a malformed field list
    is one whose fields every query would refuse -- each a duplicate check that
    would otherwise fail at the moment a filing depends on it.
    """
    texts = _get(data, "tracker.search.texts")
    if texts is not None:
        if not isinstance(texts, list) or not texts:
            raise ConfigError(
                "tracker.search.texts",
                f"is {texts!r}; § 3 states it as a non-empty list of the texts a "
                "query's terms are matched in. Leave the key out to keep each "
                "implementation's own.",
            )
        allowed = vocabulary_list(facts, "tracker.search.texts", "a searched text")
        for text in texts:
            if text not in allowed:
                raise ConfigError(
                    "tracker.search.texts",
                    f"names {text!r}; the surface allows {' | '.join(allowed)} (§ 3).",
                )
        repeated = sorted({str(t) for t in texts if texts.count(t) > 1})
        if repeated:
            raise ConfigError(
                "tracker.search.texts",
                f"names {', '.join(repeated)} more than once. It is a set (§ 3).",
            )
    fields = _get(data, "tracker.search.fields")
    if fields is not None:
        if not isinstance(fields, list) or not all(
            isinstance(name, str) and name.strip() for name in fields
        ):
            raise ConfigError(
                "tracker.search.fields",
                f"is {fields!r}; § 3 states it as a list of field names, each as "
                "the tracker names it.",
            )
        repeated = sorted(
            {name for name in fields if isinstance(name, str) and fields.count(name) > 1}
        )
        if repeated:
            raise ConfigError(
                "tracker.search.fields",
                f"names {', '.join(repeated)} more than once. It is a set (§ 3).",
            )


def _validate_billing(data: Block) -> None:
    """§ 37's roots, and the one rule about them no marker can state.

    The carrier's alternation and the requiredness of the keys beside it are
    marked on the surface and answered before this runs. What is here is the
    shape of the list and the rule that each entry is written **absolutely** --
    § 37's prose, for § 26's reason one level down: a relative root resolves
    against whatever directory the role is standing in, so one configuration
    would address a different set of stores per call.

    ⛔ **Every arm refuses rather than dropping the entry**, and the direction is
    the whole of why this facet is read strictly: a root that is skipped is a
    project whose hours do not reach the invoice, which reads as a period
    somebody did not work and is the figure they are billed.
    """
    if _get(data, "billing.carrier") != "period":
        # ⛔ The complement is not silence, by § 34's rule for the same shape: a
        # root list or a rate under a carrier that reads neither is a period
        # somebody configured and nothing assembles.
        # ⛔ **A listed key is stated**, which the first form of this arm missed.
        # § 28 rules that naming a key in `private.keys` is how a project states
        # it without writing it, and that rule was implemented in the
        # requiredness direction and not in this one -- so a project that stopped
        # billing, set the carrier to `none` and left `billing.rates` in its list
        # was accepted and then reported a rate inside a dead facet. ⚠️ Only
        # `rates` can take that route, an unmarked key not being listable, so the
        # hole was exactly on the money key.
        listed = {
            str(key).split(".", 1)[1]
            for key in _walked(_get(data, "private.keys"))
            if str(key).startswith("billing.")
        }
        stated = [
            key
            for key in ("projects", "rates")
            if _states(_get(data, "billing"), key) or key in listed
        ]
        if stated:
            raise ConfigError(
                f"billing.{stated[0]}",
                "is stated while `billing.carrier` is "
                f"{_get(data, 'billing.carrier')!r}, which reads none of it "
                "(§ 37). A project that bills nobody states the carrier and its "
                "reason; one that does states the carrier as `period`.",
            )
        return

    projects = _get(data, "billing.projects")
    if not isinstance(projects, list):
        raise ConfigError(
            "billing.projects",
            f"is {projects!r}; § 37 states the skills roots a period is "
            "assembled from as a list. A value that is not a list leaves the "
            "role reading whichever roots it finds in it.",
        )
    if not projects:
        raise ConfigError(
            "billing.projects",
            "is empty under `billing.carrier: period`, which is a project that "
            "bills somebody from no project at all (§ 37). A project that bills "
            "nobody states `carrier: none` with its reason; an empty list is a "
            "period that assembles to nothing and reports no hours.",
        )
    seen: dict[str, int] = {}
    for index, root in enumerate(projects):
        where = f"billing.projects[{index}]"
        if not isinstance(root, str) or not root.strip():
            raise ConfigError(
                where,
                f"is {root!r}; each entry is one other project's skills root, "
                "written as a path (§ 37).",
            )
        if not root.startswith("/"):
            raise ConfigError(
                where,
                f"is {root!r}, which is relative. § 37 states a root absolutely: "
                "a relative one resolves against whatever directory the role is "
                "standing in, so one configuration would assemble a period from "
                "a different set of projects per call -- and under § 10's "
                "worktree model that is a different directory per item.",
            )
        # ⛔ **Compared as the path resolves and reported as both were written.**
        # Two spellings of one root are one root: a trailing separator, a doubled
        # one, a `.` segment and a `sub/..` pair each name the project beside
        # them, and ⚠️ **all four were measured accepted** by an arm that
        # compared the strings -- so the project's hours were read twice and
        # billed twice, which is the stake this arm's own message names.
        # ⚠️ **The written forms stay in the refusal**, both of them, since what
        # a reader has to find is the two lines in the file rather than the key
        # they collided on -- which under the identity below is a device and an
        # inode and says nothing to anybody.
        resolved = _one_root(root)
        if resolved in seen:
            raise ConfigError(
                where,
                f"is {root!r}, which names the same project as "
                f"billing.projects[{seen[resolved]}], {projects[seen[resolved]]!r} "
                "(§ 37). A root listed twice is a project whose hours are read "
                "twice and billed twice, the one arithmetic error on this facet "
                "nothing downstream can see.",
            )
        seen[resolved] = index

    # ⚠️ **Read only once it is there**, which is the one arm on this facet that
    # does not refuse an absence. § 37 marks the key `# private`, so a project
    # naming it in § 28's list satisfies its requiredness with the list and
    # carries it nowhere in the tracked file -- and an unanswered listed key is
    # refused by § 28, naming the key, rather than by a shape rule here that
    # would report a mapping problem about a value this file never held.
    rates = _get(data, "billing.rates")
    if rates is None:
        return
    # ⚠️ **The empty mapping is the shape a migration leaves behind**, and only
    # where § 28 answers the key. [§ 28](#28) states that a key sitting at null
    # or at an empty collection in the tracked file states nothing, which is
    # what a project moving its values out leaves there -- and `rates: {}` is
    # the literal § 37's own fence prints. ⛔ Refused where nothing answers it,
    # which is the arm that keeps an invoice from being rendered at no rate.
    answered_elsewhere = any(
        str(key) == "billing.rates"
        for key in _walked(_get(data, "private.keys"))
    )
    if rates == {} and answered_elsewhere:
        return
    _rates_shaped(rates)


# § 37's fields a client's `line_format` may place, each one a value of a priced line. ⛔ Stated
# here and read by the billing carrier, which renders a line with exactly these, so the set the
# shape accepts and the set the renderer fills are one set.
BILLING_LINE_FIELDS = ("n", "root", "item", "summary", "day", "hours", "rate", "amount")
# The keys a client's terms may carry beside its rate (§ 37).
BILLING_TERMS = ("rate", "conversion", "line_format")


def billing_line_fields(form: str) -> list[str] | None:
    """The fields `form` places, or `None` where it is no format string at all.

    ⚠️ Read with the standard library's own parser, so a stray brace is the refusal it would be
    at render time rather than a line rendered wrong.
    """
    import string

    try:
        return [field for _, field, _, _ in string.Formatter().parse(form) if field is not None]
    except ValueError:
        return None


def _client_terms_shaped(terms: Block, where: str) -> Value:
    """One client's terms under § 37, refused by shape; the rate is handed back for its own rule.

    ⛔ **Nothing here quotes a value**, for `_rates_shaped`'s reason: the terms sit under a
    client's name, so every refusal names the key and the shape and never what was written.
    """
    unknown = [key for key in terms if key not in BILLING_TERMS]
    if unknown:
        raise ConfigError(
            where,
            f"states terms for one of its clients under {len(unknown)} key(s) § 37 does not "
            f"declare; a client's terms are {', '.join(BILLING_TERMS)}. ⛔ Neither the key nor "
            "the client is quoted: a mis-typed key is often a client's own word.",
        )
    if "rate" not in terms:
        raise ConfigError(
            where,
            "states terms for one of its clients with no `rate` among them (§ 37). Terms with "
            "no rate are an invoice rendered at no rate at all.",
        )
    conversion = terms.get("conversion")
    if "conversion" in terms and (
        isinstance(conversion, bool) or not isinstance(conversion, (int, float))
        or not math.isfinite(conversion) or conversion <= 0
    ):
        raise ConfigError(
            where,
            "states a `conversion` for one of its clients that is not a positive number "
            "(§ 37): it is the billed hours per hour worked, and anything else rescales the "
            "period into nothing, or backwards.",
        )
    form = terms.get("line_format")
    if "line_format" in terms:
        fields = billing_line_fields(form) if isinstance(form, str) and form.strip() else None
        if fields is None:
            raise ConfigError(
                where,
                "states a `line_format` for one of its clients that is not a format string "
                f"(§ 37): a line is written as text placing {{field}}s from "
                f"{', '.join(BILLING_LINE_FIELDS)}.",
            )
        stray = [field for field in fields if field not in BILLING_LINE_FIELDS]
        if stray:
            raise ConfigError(
                where,
                f"states a `line_format` for one of its clients placing {len(stray)} field(s) "
                f"no priced line carries (§ 37); the fields are "
                f"{', '.join(BILLING_LINE_FIELDS)}.",
            )
    return terms["rate"]


def _rates_shaped(rates: Value) -> None:
    """§ 37's `rates`, refused by its shape and ⛔ never by quoting its value.

    ⚠️ **The one refusal on this surface that may not render what it refuses.**
    A rate and a client's name are the two values § 28 holds outside the
    repository and § 37 states no key for the second at all -- and a refusal
    goes to stdout, into whatever run or transcript asked the reader. ⛔ So the
    **type** is named and the value is not: a reader looking for `billing.rates`
    in their own file needs to be told what shape was wanted, which the type
    answers, and ⚠️ **the arm fires exactly when the value is real**, a
    well-formed mapping being the one shape that never reaches it.

    ⛔ **Measured, and the first form of this arm quoted the value**: a flat rate
    answered as a number came back as `is 250`, and a mapping mis-written as a
    list came back carrying the client's name beside it.
    """
    if not isinstance(rates, dict):
        raise ConfigError(
            "billing.rates",
            f"is a {type(rates).__name__} where § 37 states a mapping from the "
            "client an invocation names to that client's rate. ⛔ The value is "
            "not quoted here, and that is the rule rather than an omission: a "
            "rate and a client's name are § 28's two values and a refusal is "
            "read wherever the reader ran.",
        )
    if not rates:
        raise ConfigError(
            "billing.rates",
            "is an empty mapping, which is a rate nothing answers (§ 37). The "
            "role that reads it converts hours to money, so the permissive "
            "reading is an invoice rendered at no rate at all rather than a run "
            "that stops. ⚠️ Where § 28's list answers this key, the empty "
            "mapping is the shape a migration leaves behind and is read as that "
            "instead -- so naming it in `private.keys` is what permits it.",
        )
    # ⛔ **Both halves of every entry**, which the first form of this arm read
    # neither of. § 37 states the key as a mapping *from the client an
    # invocation names* to that client's rate, and ⚠️ **seven shapes were
    # measured accepted**: a blank client, a rate written null, blank, as prose,
    # negative, as a mapping and as a list. The sibling list refuses a
    # non-string, a blank, a relative path and a duplicate, and this facet's own
    # docstring says it is read strictly because the permissive reading is
    # money -- so the money key was the loose one.
    for client, rate in rates.items():
        where = "billing.rates"
        if not isinstance(client, str) or not client.strip():
            raise ConfigError(
                where,
                "names a client that is not written as a word (§ 37). ⛔ The "
                "value is not quoted here, by this arm's own rule: a client's "
                "identity is one of § 28's two values.",
            )
        if isinstance(rate, dict):
            rate = _client_terms_shaped(rate, where)
        if isinstance(rate, bool) or isinstance(rate, (dict, list)) or rate is None:
            raise ConfigError(
                where,
                f"states a rate as a {type(rate).__name__} for one of its "
                "clients, where § 37 states one rate per client (§ 37). ⛔ "
                "Neither half is quoted, for the reason above.",
            )
        if isinstance(rate, (int, float)) and (not math.isfinite(rate) or rate <= 0):
            raise ConfigError(
                where,
                "states a rate that is zero or below, or not finite, for one of its clients "
                "(§ 37). An invoice rendered at it bills nothing, or bills "
                "backwards, which is the permissive reading this facet is read "
                "strictly to refuse.",
            )
        if isinstance(rate, str) and not rate.strip():
            raise ConfigError(
                where,
                "states a blank rate for one of its clients (§ 37), which is a "
                "rate nothing answers written as though it were answered. ⚠️ A "
                "rate written as a word is **not** refused: this surface states "
                "no currency, so `120 EUR/h` is a rate a project may mean, and "
                "the residue is that prose nobody can multiply by reaches the "
                "role rather than the reader.",
            )


def _path_filter(node: Block, where: str) -> Block | None:
    """§ 2's path filter as one record, in whichever of its two senses it states.

    `None` where the level states none -- which § 2 makes the level bounding
    nothing -- and otherwise `{EXCLUDING: bool, "globs": [...]}`. ⛔ The sense is
    normalised **here and once**: both consumers of this facet read the record,
    so neither carries a reading of the value's shape of its own, which is the
    per-consumer reading the facet exists to delete one level up.

    Read by `host_checks.py`, which answers whether a mirroring run reaches a
    change, and by the check holding the facet to the host's own definitions.
    Held to a shape for the reason § 13's `run` is: a single glob written as a
    string is the natural mistake, and it stringifies into something a
    comparison would walk character by character. ⚠️ Both levels go through
    here, so the entry's filter and a job's are held identically -- a shape rule
    that applied to one of them would be read as a statement about the other.

    ⛔ The **key's presence** is what is read, not its value, which is § 2's rule
    for every key here whose absence is itself an answer: a filter omitted means
    the level carries none, while one written with nothing after it is the same
    text as a filter somebody meant to write. ⚠️ That holds one level deeper as
    well -- an `excluding:` written blank is the same text as one somebody meant
    to fill in, and a mapping is never read as the absence of the key above it.
    """
    # ⛔ The sense's key one level too high, refused where it is written rather
    # than loading as silence. ⚠️ Measured by review: a key no consumer reads
    # sits on an entry and the level then reports **no filter**, so the facet
    # over-claims coverage and the project's own statement is discarded without
    # a word -- which is the refusal `paths` itself carries for a mapping
    # carrying an unknown key, applied one level up where the same mistake is
    # likelier. ⚠️ The host's own spelling is **not** refused here: its names
    # are the drift check's and this reader carries none of them, and a stray
    # one is caught there whenever the file it describes states a filter.
    if EXCLUDING in node:
        raise ConfigError(
            f"{where[:-len('.paths')]}.{EXCLUDING}" if where.endswith(".paths") else where,
            f"states `{EXCLUDING}` beside `paths` rather than inside it, and § 2 "
            "makes the sense the **value's** shape: a filter's excluding sense "
            f"is `paths:` carrying a mapping under `{EXCLUDING}`. Written at this "
            "level it is a key no consumer reads, so the level would report no "
            "filter at all and the run would read as covering every change.",
        )
    if "paths" not in node:
        return None
    value = node["paths"]
    # ⛔ The excluding sense is a mapping under one key, and a mapping stating
    # anything else is refused with the key named rather than read as the
    # watching sense or as nothing at all: § 2 states one spelling per sense, so
    # a key nothing reads is a filter the project wrote and no consumer applies.
    if isinstance(value, dict):
        # ⚠️ Sorted by how each key is *shown* and never by the key itself: a
        # mapping's keys need not be strings, and YAML resolves a bare `on:`,
        # `yes:` or a numeral to one that is not -- measured by review, two such
        # keys beside each other left this line raising `TypeError` out of the
        # loader, which is a stated refusal arriving as a crash.
        unknown = sorted((key for key in value if key != EXCLUDING), key=repr)
        if unknown or not value:
            raise ConfigError(
                where,
                f"is {value!r}; § 2 states a path filter's excluding sense as a "
                f"mapping carrying `{EXCLUDING}` and nothing else"
                + (
                    f", and this one carries {', '.join(repr(key) for key in unknown)}"
                    if unknown else ", and this one carries no key at all"
                )
                + ". The sense is the value's shape, so a key no consumer reads "
                "is a filter the project stated and nothing applies.",
            )
        excluded: list[Value] = []
        excluded.extend(_globs(value[EXCLUDING], f"{where}.{EXCLUDING}", omittable=False))
        return {EXCLUDING: True, "globs": excluded}
    watched: list[Value] = []
    watched.extend(_globs(value, where, omittable=True))
    return {EXCLUDING: False, "globs": watched}


def _globs(value: Value, where: str, omittable: bool) -> list[str]:
    """The globs one sense of a § 2 path filter states, held to being a list of them.

    ⛔ One list rule for both senses, called from each rather than written
    twice: an empty list and a blank glob are refused identically whichever key
    they are written under, and a rule that reached one sense only would read as
    a statement about the other.

    ⚠️ `omittable` is the one thing that is **not** the same at the two keys,
    and it is the message rather than the rule: `paths` may be left out and the
    level then bounds nothing, while `excluding` inside a stated mapping may not
    -- a mapping carrying no key is refused one level up. Measured by review as
    a refusal telling its reader to do the thing the next rule forbids.
    """
    if not isinstance(value, list) or not value:
        raise ConfigError(
            where,
            f"is {value!r}; § 2 states each sense of a path filter as a list of "
            "globs"
            + (
                ", or the key omitted where that level carries none"
                if omittable else
                ", and this key is inside a mapping that states the sense -- so "
                "leaving it out is not the absence of a filter but a mapping "
                "carrying no key, which § 2 refuses one level up"
            )
            + ". A single glob written as a string is read as a list of its "
            "characters by anything that walks it, and an empty list is the key "
            "written blank -- which § 2 refuses rather than reading as the "
            "absence it looks like.",
        )
    globs: list[str] = []
    for position, pattern in enumerate(value):
        if not isinstance(pattern, str) or not pattern.strip():
            raise ConfigError(
                f"{where}[{position}]",
                f"is {pattern!r}; each entry of a path filter is a glob (§ 2). A "
                "blank one matches nothing while reading as a filter somebody "
                "wrote.",
            )
        globs.append(pattern)
    return globs


# § 2's trigger grammar, in one place. The event, the types of it the workflow
# listens for, and the ref the run is against -- and ⛔ a second spelling of this
# anywhere is the defect the facet exists against, a key stated in two
# vocabularies being the thing § 17 refuses for the half of it that it owns.
#
# ⚠️ It is a parse and not a refusal: § 2 holds no pattern to this shape, a
# trigger a consumer cannot read being no answer about the run rather than a
# configuration to reject. What `_triggers` below refuses is the *clause* rules
# the surface does state, which are reachable only once a pattern has parsed.
TRIGGER = re.compile(
    r"^\s*(?P<event>[A-Za-z_][\w-]*)"
    r"(?:\s*\((?P<types>[^()]*)\))?"
    r"\s*->\s*(?P<ref>\S.*?)\s*$"
)

# What a trigger states as its ref where it filters on none (§ 2), and what
# `host.pull_request_title.into` states to be held on every pull request. ⛔ One
# spelling for one vocabulary: the title facet states its refs in a trigger's
# own, and a second literal would be a second vocabulary for the same fact.
ANY_REF = "*"

# Where a work item's identifier goes inside `host.pull_request_title.reference`
# (§ 2). ⛔ The reference is a form and not a pattern, because the one statement
# has two readers and only one of them is matching: a role *writes* a title, so
# what it reads has to say where the identifier it already holds belongs.
PLACEHOLDER = "<number>"


def parse_trigger(pattern: str) -> tuple[str, list[str] | None, str] | None:
    """(event, types, ref) for one § 2 trigger, or None where it does not parse.

    `types` is the list the clause states, or None where the pattern carries no
    clause at all -- which § 2 makes two different statements: no clause means
    the workflow's event block states no `types:` key, and is never read as the
    host's default set for that event.
    """
    match = TRIGGER.match(pattern)
    if not match:
        return None
    clause: str | None = match.group("types")
    types = None if clause is None else [t.strip() for t in clause.split(",")]
    event: str = match.group("event")
    ref: str = match.group("ref")
    return event, types, ref


def _type_clauses(value: Value, where: str) -> None:
    """§ 2's two clause refusals, over patterns already held to their shape.

    ⛔ Reached from both ends of the one mapping -- `host.checks[].triggers` and
    § 17's `counts_when`, which is stated in the same form -- because a refusal
    one of them has and the other does not is the two vocabularies § 17 refuses,
    arriving as behaviour instead of as text.

    ⚠️ The pattern itself is not held: § 2 refuses none, a trigger a consumer
    cannot read being no answer about the run. What this rejects is a clause
    written empty and a type written blank inside one -- each the same text as
    something somebody meant to write, which is why neither is read as the
    absence it looks like.
    """
    patterns = value if isinstance(value, list) else [value]
    for position, pattern in enumerate(patterns):
        parsed = parse_trigger(pattern) if isinstance(pattern, str) else None
        if parsed is None:
            continue
        _event, types, _ref = parsed
        if types is None:
            continue
        at = f"{where}[{position}]" if isinstance(value, list) else where
        if types == [""]:
            raise ConfigError(
                at,
                f"is {pattern!r}, whose type clause is empty; § 2 refuses that "
                "rather than reading it as the absence it looks like. A trigger "
                "whose workflow filters on no type states no clause at all, and "
                "one that meant to state its types and stated none is the same "
                "text.",
            )
        if any(not t for t in types):
            raise ConfigError(
                at,
                f"is {pattern!r}, whose type clause states a blank type (§ 2). "
                "It matches no event the host sends while reading as a type "
                "somebody wrote.",
            )


def _triggers(entry: Block, where: str) -> None:
    """§ 2's `triggers`, held to its shape and then to its clause rules.

    Read by `host_checks.py`, which answers from the parse above whether a
    mirroring run reaches a change, and held anyway for the reason
    `_path_filter` is: the natural mistakes here are silent ones.
    """
    if "triggers" not in entry:
        return
    value = entry["triggers"]
    patterns = value if isinstance(value, list) else [value]
    if not patterns or any(
        not isinstance(p, str) or not p.strip() for p in patterns
    ):
        raise ConfigError(
            where,
            f"is {value!r}; § 2 states a trigger as `<event>(<types>) -> <ref>`, "
            "one pattern or a list of them where a workflow has more than one. "
            "Written blank it states what starts a run while naming no event, "
            "and a conjunction improvised inside one string is the shape the "
            "list exists instead of.",
        )
    _type_clauses(value, where)


# § 1's two per-root keys that say where a command runs, and the key a command
# names one of them with. ⛔ Spelled once here rather than at each use, and ⚠️
# held to the surface by the suite rather than by this comment: the first two are
# in `PER_ROOT_BLOCKS` because the surface's own entry shows them, so a literal
# here the surface stopped showing reddens there.
COMMAND_ROOTS = "command_roots"
CODE_ROOT_RUNS_NOTHING = "code_root_runs_nothing"
COMMAND_ROOT_REF = "command_root"
# § 2's key beside a `mirrors`: the commands that command runs, each answered for
# by the same run.
PARTS = "parts"
RUN_CHECKS_LOCALLY = "host.run_checks_locally"
LOCAL_ENVIRONMENT = "host.local_environment"
NOT_LOCALLY = "not_locally"
STEP = "step"
# § 33's own reference into § 1's roots: which repository a target's act is in.
# ⚠️ Not `COMMAND_ROOT_REF`'s neighbour by accident -- the two sit together
# because an entry states both and they name different things, which is § 1's
# `A command root is not a code root` read at the one key pair that carries it.
DEPLOY_CODE_ROOT = "code_root"

# § 33's shape for a target the project names and nothing reaches yet, and the
# keys such an entry carries. ⛔ The shape's word is on the surface's `invoke`
# line and is read from there by `vocabulary`; it is named here because the
# readers below branch on it, and the keys are a literal because what the
# surface states is the rule *every other key is refused*, which a fence cannot
# carry -- the suite holds the two together by planting each key the fence
# declares beside the shape and asserting the refusal.
NOT_IMPLEMENTED = "not_implemented"
NOT_IMPLEMENTED_REASON = "reason"
NOT_IMPLEMENTED_KEYS = ("name", "invoke", NOT_IMPLEMENTED_REASON)


def _not_implemented_refusal(entry: Block) -> "ConfigError | None":
    """The stop § 33 makes for a target nothing reaches yet, or `None`.

    ⛔ One wording for every ask -- a deploy, a batch, an advance -- so the
    person asking hears the project's own reason whichever act they asked for.
    """
    if entry.get("invoke") != NOT_IMPLEMENTED:
        return None
    reason = " ".join(str(entry.get(NOT_IMPLEMENTED_REASON)).split())
    return ConfigError(
        f"deploy.{entry.get('name')}",
        f"is not implemented (`invoke: {NOT_IMPLEMENTED}`): {reason} Nothing "
        "reaches this target yet, so nothing is run, batched or advanced for it "
        "(§ 33).",
    )

# § 33's key naming the checks a target's advance rests on, and the outcomes one
# comes back with. ⛔ The outcomes are a literal because the surface states them
# in a table rather than on a key line -- they are what a role hands the carrier,
# not a value a configuration writes -- and what holds the two together is the
# suite, which reads the table back and refuses a surface and a carrier that
# disagree. ⛔ `passed` is the one outcome that releases an advance, and
# `failed` the one the stated default holds on where a target names no check.
ADVANCE_REQUIRES = "advance_requires"
# § 33's leaving out of a target's set: the key, and the two things it names.
EXCLUDES = "excludes"
EXCLUDES_KEYS = ("labels", "types")
ADVANCE_OUTCOMES = ("passed", "failed", "skipped", "deselected", "unread", "running")
ADVANCE_RELEASES = "passed"
ADVANCE_DEFAULT_HOLDS = "failed"
ADVANCE_UNREPORTED = "unread"
FIGURES = "figures"
FIGURE_BOUNDS = "bounds"
# ⛔ § 33's figure line: one word, then one number. The name's alphabet is the
# one `names` is held to at the load, so a name the configuration may carry is a
# name the command's output can carry and the other way round.
FIGURE_NAME = re.compile(r"[A-Za-z0-9_.-]+")
FIGURE_LINE = re.compile(r"([A-Za-z0-9_.-]+)[ \t]+(-?[0-9]+(?:\.[0-9]+)?)")

# § 33's key naming the steps a target runs once its verification is clean, the
# outcomes a performed step comes back with, and what a step's command may place.
# ⛔ The outcomes are a literal for `ADVANCE_OUTCOMES`'s reason -- the surface
# states them in a table, as what a role hands the carrier -- and the suite holds
# the two together. ⛔ `done` is the one outcome that lets the next step run.
AFTER_VERIFIED = "after_verified"
STEP_OUTCOMES = ("done", "failed", "running", "unanswered")
STEP_DONE = "done"
STEP_UNREPORTED = "unanswered"
STEP_NOT_RUN = "not_run"

# Where the command goes inside an `invoke` form (§ 1). ⛔ A form and not a
# pattern, which is `PLACEHOLDER`'s own reason one facet over: what reads this
# already holds the command and has to be told where it belongs, so a form
# carrying no placeholder has nowhere to put it.
COMMAND_PLACEHOLDER = "<command>"

# The keys a command root carries (§ 1). ⛔ Both optional and ⛔ not both absent:
# the rule is in `command_roots` below, because *neither* is the shape this facet
# exists against -- a root with no path and no form is the code root wearing a
# name, which omitting the block already says.
#
# ⚠️ This tuple **is** a second statement of the surface's own entry, the first
# being the fence § 1 shows, and the suite holds it to that fence rather than
# claiming otherwise -- which is `ANSWERS`'s shape in the module beside this one.
# ⛔ Not derived from `facts` like `per_root` one key up, and the reason is the
# call graph rather than a preference: `defined_runs` resolves this block and
# takes no `facts`, so deriving it would thread the surface through two
# accessors a check beside this module calls, and a reader that validated the
# block only where facts happened to be in scope would skip the refusal exactly
# where `host.checks` is walked on its own. Found by review.
COMMAND_ROOT_KEYS = ("invoke", "path")


def command_roots(data: Block) -> dict[str, Block]:
    """§ 1's command roots for one code root, held to their shape.

    ⛔ Read off **one view** and never off the project, which is what makes this
    per code root with no rule written twice: `_resolve` puts each root's block
    at the top of its own view, so a read here is that root's -- and a project
    whose code is one repository reads the project's own dict, which is the same
    object. A reader that looped the collection itself would be a second
    resolution of § 1 free to disagree with the one every other key goes through.

    ⚠️ An absent block is `{}` and is the ordinary case: § 1 makes the absence
    keep today's meaning, every command running at the code root.
    """
    stated = _get(data, COMMAND_ROOTS)
    if stated is None:
        return {}
    if not isinstance(stated, dict) or not stated:
        raise ConfigError(
            COMMAND_ROOTS,
            f"is {stated!r}; § 1 states it as the roots a command of this code "
            "root runs in, keyed by name. A project whose commands run at the "
            "code root omits the key -- written blank it reads as that absence "
            "while looking like a block somebody filled in, and every command "
            "naming a root would then be refused for naming one nothing carries.",
        )
    roots: dict[str, Block] = {}
    for name, root in stated.items():
        at = f"{COMMAND_ROOTS}.{name}"
        if not isinstance(root, dict):
            raise ConfigError(
                at,
                f"is {root!r}, and § 1 states a command root as a block carrying "
                f"{' and '.join(f'`{k}`' for k in COMMAND_ROOT_KEYS)}. A bare "
                "path written here is the natural mistake and makes the root "
                "unreadable rather than wrong in one key.",
            )
        unknown = sorted(set(root) - set(COMMAND_ROOT_KEYS))
        if unknown:
            raise ConfigError(
                f"{at}.{unknown[0]}",
                "is not a key a command root carries. § 1 shows an entry with "
                f"{' and '.join(f'`{k}`' for k in COMMAND_ROOT_KEYS)}, and a key "
                "beside those would be a fact about where a command runs that "
                "nothing reads.",
            )
        for key in COMMAND_ROOT_KEYS:
            stated_key = root.get(key)
            if key in root and (not isinstance(stated_key, str) or not stated_key.strip()):
                raise ConfigError(
                    f"{at}.{key}",
                    f"is {stated_key!r}; § 1 states each of a command root's two "
                    "keys as a string, and absent where the other reaches the "
                    "root. Written blank it reads as that absence while looking "
                    "like a value somebody wrote.",
                )
        if not any(key in root for key in COMMAND_ROOT_KEYS):
            raise ConfigError(
                at,
                "states neither `path` nor `invoke`, and § 1 refuses a root with "
                "neither: it is the code root wearing a name, which is what "
                "omitting this block already says. State the directory the "
                "command runs in, or the form it is run through.",
            )
        form = root.get("invoke")
        if isinstance(form, str) and form.count(COMMAND_PLACEHOLDER) != 1:
            # ⛔ Both directions, and neither is a shape a role could recover
            # from. None: the form runs and reports a verdict having run
            # something other than the command. Two: the command runs twice, and
            # § 17 states that a command name is a verdict under one root and a
            # rewrite under another -- so the second run is a repair performed
            # twice wherever this one is not the pure check it was taken for.
            raise ConfigError(
                f"{at}.invoke",
                f"is {form!r}, which carries `{COMMAND_PLACEHOLDER}` "
                f"{form.count(COMMAND_PLACEHOLDER)} times; § 1 states the form "
                "carries it exactly once. With none the form runs and reports a "
                "verdict about something other than the command; with two the "
                "command runs twice, which repairs the tree twice wherever it is "
                "not the pure check it was read as.",
            )
        roots[name] = root
    return roots


def runs_nothing_at_the_code_root(data: Block) -> bool:
    """§ 1's flag for one code root, held to being the one value it states.

    ⛔ Presence is not the test and truthiness is not either: the key states a
    fact about this root, so a value that is neither boolean is refused rather
    than read as the permissive half. Read as truthy, `false` written as the
    string `"no"` would stop every command in the project; read as presence, the
    same key written `false` would do it too.
    """
    stated = _get(data, CODE_ROOT_RUNS_NOTHING)
    if stated is None:
        return False
    if not isinstance(stated, bool):
        raise ConfigError(
            CODE_ROOT_RUNS_NOTHING,
            f"is {stated!r}; § 1 states it as whether any command is valid at "
            "this code root -- `true`, or the key omitted. A value of another "
            "shape is read as the permissive half by anything that tests it for "
            "truth, so a project that meant to say its root runs nothing would "
            "have every command run there anyway.",
        )
    return stated


def command_in(roots: dict[str, Block], name: Value, command: str, where: str) -> Block:
    """§ 1's resolution of one command: the form to run, and the root it runs in.

    ⛔ One implementation, so no two consumers compose a command differently --
    the facet exists because a directory buried in a command string is a fact
    each consumer read its own way, and a second join written in a role or a
    guard would be that defect with a key in front of it.

    ⛔ Neither refusal falls back to the code root: a blank name and a name
    nothing declares are each a stop naming the roots there are, because running
    at the code root instead produces a failure that reads as the change's rather
    than as the configuration's.

    ⚠️ What this function does **not** apply is § 1's
    `code_root_runs_nothing` -- that one is `stops_at_the_code_root` below, and
    the split is the section's own: the flag stops a *role* about to run a
    command, and is not a refusal of the configuration. Applied here it refused
    every project the facet was written for the moment the install step ran:
    the body-section gate's own entry mirrors a command of the toolkit's that
    legitimately runs at the code root and names no package root, so a load-time
    refusal made the facet and the install step mutually exclusive. Measured.
    """
    if not isinstance(name, str) or not name.strip():
        if name is not None:
            raise ConfigError(
                where,
                f"is {name!r}; § 1 states `{COMMAND_ROOT_REF}` as the name of one "
                f"of this code root's `{COMMAND_ROOTS}`, and omitted where the "
                "command runs at the code root. Written blank it reads as that "
                "omission while looking like a root somebody named.",
            )
        return {
            COMMAND_ROOT_REF: None,
            "command": command,
            "path": None,
            "invoke": None,
        }
    if name not in roots:
        raise ConfigError(
            where,
            f"names the command root {name!r}, which this code root's "
            f"`{COMMAND_ROOTS}` does not carry. It carries "
            f"{', '.join(repr(k) for k in roots) or 'none'} (§ 1); a consumer "
            "handed a name nothing declares stops rather than running at the "
            "code root.",
        )
    root = roots[name]
    form = root.get("invoke")
    return {
        COMMAND_ROOT_REF: name,
        "command": (
            form.replace(COMMAND_PLACEHOLDER, command)
            if isinstance(form, str) and form
            else command
        ),
        "path": root.get("path"),
        "invoke": form,
    }


def stops_at_the_code_root(roots: dict[str, Block], runs_nothing: bool, name: Value,
                           where: str) -> None:
    """§ 1's `code_root_runs_nothing`, applied where a command is about to run.

    ⛔ **A stop and never a fall-back.** A command naming no root runs at the
    code root, and a code root the project says runs nothing is a code root the
    command cannot work at -- so the failure it would produce there reads as the
    change's rather than as this key's.

    ⛔ **And it is applied at the resolution rather than at the load**, which is
    the arm `command_in` above records the measurement for: the gate the install
    step registers mirrors a command of the toolkit's that runs at the code root
    and names no package root, so a refusal at the load made this facet and that
    step mutually exclusive on every project the facet was written for.

    ⛔ **Absence and never falsiness**, which is the arm this refusal has to get
    right to name the right key: a `command_root` written blank, or written as
    something that is not a string at all, *is* a value somebody wrote, and
    reported here it comes back as *names no `command_root`* -- a sentence about
    a key the file carries. Those two are `command_in`'s shape refusals and are
    reached by falling through this one. Found by review, on this function's
    first form.
    """
    if runs_nothing and name is None:
        raise ConfigError(
            where,
            f"names no `{COMMAND_ROOT_REF}` while this code root states "
            f"`{CODE_ROOT_RUNS_NOTHING}: true`, so the command would run where "
            "the project has said no command is valid -- and the failure that "
            "follows reads as the change's rather than as this key's. The roots "
            f"it may name: {', '.join(repr(k) for k in roots) or 'none'} (§ 1).",
        )


def _mirrored_commands(data: Block) -> dict[tuple[str | None, str], str]:
    """Normalised command -> where the host's runs mirror it (§ 2).

    The value is the phrase § 13's refusal names, so a collision reports the
    **job** where a job is what mirrors the command and the workflow where the
    entry does. A map to the workflow alone would answer a question § 2 stopped
    asking: one entry can now carry four commands, and *the `Checks` workflow
    already mirrors it* is the per-workflow answer this form exists to replace.

    Both forms are walked, and ⛔ **an entry stating both is refused**: § 2 makes
    them exclusive, and a reader preferring one would decide a question the
    surface answers. An entry stating neither mirrors nothing, which is the
    shape a workflow with no local counterpart has always had.

    ⚠️ A shape the facet cannot be read in is refused rather than skipped, and
    the refusals are the walk's below rather than this function's -- skipping
    any of them would empty this map in silence, and a collision check with
    nothing in its map is a check that reports green. Measured on this
    function's first form, which refused an unreadable `mirrors` and then
    tolerated the two shapes one key up: a `host.checks` written as a string or
    a mapping, or an entry written as a bare command, each let every colliding
    `run` load clean. `host.checks` is required and non-empty-checked and had
    never been type-checked, so the shapes were harmless until something read
    the entries.

    ⛔ The key is the **pair**, the command root and the normalised command, and
    not the command alone. § 1 states why: one command name is a verdict in one
    package root and work in another, so a map keyed on the text answers for a
    root nobody asked about -- measured as a collision refusal firing on the
    strength of a run in the other root, and as the guard beside this module
    refusing a local run the host had made somewhere else.
    """
    out: dict[tuple[str | None, str], str] = {}
    for record in mirrored_runs(data):
        root_ref = record[COMMAND_ROOT_REF]
        out.setdefault(
            (root_ref if isinstance(root_ref, str) else None, as_text(record["normalised"])),
            as_text(record["mirrored_by"]),
        )
    return out


def mirrored_runs(data: Block) -> list[Block]:
    """Every mirrored command the facet states, with the run that answers it.

    § 2's facet as a consumer reads it, walked **once** here rather than once
    per consumer: the mapping, what starts the run, and the path filters at the
    two levels the surface states them at. The map above is this list keyed, and
    `host_checks.py` is the consumer that answers from the rest of it -- ⛔ two
    walks of one facet being two readings allowed to disagree about what the
    project wrote, which is the defect the facet exists to delete one level up.

    ⚠️ The entry's filter and the job's are carried **separately**, because § 2
    makes neither inherited and neither an override: a command's run covers a
    change within both, and a merged filter could not say which level excluded
    it. `triggers` stays the entry's for the same section's reason -- the event
    block is the workflow's and no job's -- and is carried on every record of
    that entry rather than resolved here, a consumer with no trigger to match
    having no answer rather than a default.

    ⚠️ A shape this cannot read is refused rather than skipped -- the list and
    an entry here, and a `mirrors`, a `jobs`, a member of one, a trigger and a
    path filter below. Skipping any of them empties this list in silence, and
    both consumers of it report an absence where the project stated a run.

    ⚠️ Each record carries the command **as written** and the command **as it
    runs**, which § 1's `invoke` form makes two different strings. The first is
    what a reader of the configuration recognises; the second is what a guard
    matches a shell call against, and a consumer given only one of them would
    either fail to recognise the call or report a command the project never
    wrote.
    """
    out: list[Block] = []
    for run in defined_runs(data):
        for mirrored in as_blocks(run["commands"]):
            out.append(
                {
                    "command": mirrored["command"],
                    "normalised": mirrored["normalised"],
                    "parts": mirrored["parts"],
                    "parts_run": mirrored["parts_run"],
                    COMMAND_ROOT_REF: mirrored[COMMAND_ROOT_REF],
                    "runs": mirrored["runs"],
                    "runs_normalised": mirrored["runs_normalised"],
                    "runs_in": mirrored["runs_in"],
                    "mirrored_by": mirrored["mirrored_by"],
                    "workflow": run["workflow"],
                    "job": mirrored["job"],
                    STEP: mirrored[STEP],
                    "check": mirrored[STEP] or run["workflow"],
                    "triggers": run["triggers"],
                    "paths": {"workflow": run["paths"], "job": mirrored["paths"]},
                    NOT_LOCALLY: mirrored[NOT_LOCALLY],
                }
            )
    return out


def defined_runs(data: Block) -> list[Block]:
    """§ 2's `host.checks` as one record per **entry**, walked once.

    The facet keyed by the one key it has, with every refusal the facet carries
    in this one walk. `mirrored_runs` above is this list exploded per mirrored
    command, and the drift check beside it reads it per entry -- ⛔ two walks of
    one facet being two readings allowed to disagree about what the project
    wrote, which is the defect the facet exists to delete one level up.

    ⚠️ **An entry mirroring nothing is a record here and no record there**, and
    that is the whole reason this accessor exists beside the other: § 2 makes the
    facet the single statement of which runs *exist*, so a run with no local
    counterpart is an entry stating neither `mirrors` nor `jobs` -- which a
    per-command view legitimately drops and a check holding the facet to the
    host's own definitions may not.
    """
    checks = _absent_as(_get(data, "host.checks"), [])
    if not isinstance(checks, list):
        raise ConfigError(
            "host.checks",
            f"is {type(checks).__name__}, and § 2 states it as the host's runs -- "
            "a list of entries, or `[]` where every verdict is local. § 13's "
            "refusal reads them to find a done check the host already runs, and "
            "would hold nothing against a shape it cannot walk.",
        )
    # § 1's command roots, resolved once for the walk and off **this view**: a
    # `host.checks` list is the code root's, so the roots a reference may name
    # are that same root's. ⛔ Read here rather than per entry, so a block the
    # reader cannot walk is refused before any entry resolves against half of it.
    roots = command_roots(data)
    out: list[Block] = []
    # ⛔ The key held to being *a* key, which § 2 states one paragraph on from the
    # rule that an entry carries one. ⚠️ Not folded, unlike § 20's heading one
    # facet over: the name is matched against the host's own definitions character
    # for character, so two entries differing only in case name two workflows a
    # repository may both define, and folding would refuse a facet the drift check
    # beside this module tells apart.
    keyed: dict[str, int] = {}
    for index, entry in enumerate(checks):
        if not isinstance(entry, dict):
            raise ConfigError(
                f"host.checks[{index}]",
                f"is {entry!r}, and has to be a mapping stating at least a "
                "`workflow` (§ 2). An entry this reader cannot walk takes "
                "whatever it mirrors out of § 13's refusal in silence.",
            )
        run = _entry_run(entry, index, roots)
        first = keyed.setdefault(as_text(run["workflow"]), index)
        if first != index:
            raise ConfigError(
                f"host.checks[{index}].workflow",
                f"is {run['workflow']!r}, which host.checks[{first}] states as "
                "well. § 2 keys the facet on the workflow name, so a second entry "
                "under one name is two statements of what one run mirrors and "
                "every consumer reading either would be right: a consumer "
                "resolving by that name answers for both entries without saying "
                "which one it read, and the check holding this facet to the "
                "host's own definitions matches both against one definition and "
                "reports nothing.",
            )
        out.append(run)
    _hold_check_names(out, keyed)
    return out


def _hold_check_names(runs: list[Block], workflows: dict[str, int]) -> None:
    named: dict[str, str] = {name: f"host.checks[{index}].workflow"
                             for name, index in workflows.items()}
    for run in runs:
        for position, command in enumerate(as_blocks(run["commands"])):
            step = command[STEP]
            if step is None:
                continue
            at = f"{run['where']}.jobs[{position}].{STEP}"
            first = named.setdefault(as_text(step), at)
            if first != at:
                raise ConfigError(
                    at,
                    f"is {step!r}, which {first} states as well. § 2 uses a check's name "
                    "once in all of `host.checks`, since a reply or a release list naming "
                    "it could not say which of the two it means.",
                )


def _entry_run(entry: Block, index: int, roots: dict[str, Block]) -> Block:
    """One entry's record: every fact § 2 states about the run, held to its shape.

    `commands` is the per-command half, one member per command this entry
    mirrors and empty where it mirrors none.
    """
    where = f"host.checks[{index}]"
    workflow = _entry_workflow(entry, where)
    # ⛔ The record and never the raw value, for both levels: § 2 makes the sense
    # the value's shape, and a consumer handed the shape would be reading the
    # facet a second time.
    filters = _path_filter(entry, f"{where}.paths")
    # ⛔ The entry's and never a job's: § 2 puts the event block on the workflow,
    # so a `triggers` inside a `jobs` member is a key nothing states and nothing
    # would read.
    _triggers(entry, f"{where}.triggers")
    commands: list[Value] = []
    commands.extend(_entry_commands(entry, index, roots))
    return {
        "index": index,
        "where": where,
        "workflow": workflow,
        "triggers": entry.get("triggers"),
        "paths": filters,
        "jobs": entry.get("jobs") if "jobs" in entry else None,
        "commands": commands,
        NOT_LOCALLY: _not_locally(entry, where),
    }


def _entry_workflow(entry: Block, where: str) -> str:
    """The key the whole facet is keyed on, held because an entry without one has none.

    It read as `unnamed` before: every entry missing a workflow collapsed into
    one answer, and § 13's refusal then named a workflow no file contains.
    """
    workflow = entry.get("workflow")
    if not isinstance(workflow, str) or not workflow.strip():
        raise ConfigError(
            f"{where}.workflow",
            f"is {workflow!r}; § 2 keys an entry by its workflow's name, so an "
            "entry stating none has no key. Every consumer reads this facet by "
            "that name, and a refusal naming a workflow nothing is called sends "
            "a reader to a file their repository does not have.",
        )
    return workflow


def _entry_commands(entry: Block, index: int, roots: dict[str, Block]) -> Iterator[Block]:
    """Yield one record per command this entry mirrors.

    The two forms § 2 states, read in one place so that neither can grow a
    refusal the other does not have. An entry stating neither yields nothing,
    which is a run the host makes with no local counterpart -- `defined_runs`
    above is the walk that still carries it.

    Each record carries the command as written, its normalised form, § 1's root
    it runs in and the command as that root runs it, the phrase naming where it
    is mirrored, the job's id where a job is what mirrors it, and that job's own
    path filter. ⚠️ The entry's own facts -- its workflow, its triggers and its
    filter -- sit on the entry's record rather than being copied onto each of
    these, `mirrored_runs` being what joins the two.
    """
    where = f"host.checks[{index}]"
    workflow = _entry_workflow(entry, where)

    def record(command: str, root: Value, at: str, mirrored_by: str, job: str | None,
               filters: Block | None, parts: list[str], left_out: str | None,
               step: str | None = None) -> Block:
        # ⛔ § 1's one resolution, called rather than reproduced: the join of a
        # form and a command is stated once, and a second join written here
        # would be the per-consumer reading this facet exists to delete.
        #
        # ⚠️ `code_root_runs_nothing` is **not** applied here, and that is § 1's
        # own split rather than an omission: this facet states what the *host*
        # ran, and one of its entries is the gate the install step registers --
        # a command of the toolkit's that runs at the code root and names no
        # package root. The flag stops a role about to run a command, which is
        # `Config.command` below.
        resolved = command_in(roots, root, command, at)
        # ⛔ Each part through the same resolution as the command it is a part of,
        # in the same root: a part is the command as that root runs it, and a part
        # matched in its written form would never recognise the call (§ 1).
        ran = [as_text(command_in(roots, root, part, at)["command"]) for part in parts]
        return {
            "command": command,
            "normalised": _normalised_command(command),
            "parts": [_normalised_command(part) for part in parts],
            "parts_run": [_normalised_command(part) for part in ran],
            COMMAND_ROOT_REF: resolved[COMMAND_ROOT_REF],
            "runs": resolved["command"],
            "runs_normalised": _normalised_command(as_text(resolved["command"])),
            "runs_in": resolved["path"],
            "mirrored_by": mirrored_by,
            "job": job,
            STEP: step,
            "paths": filters,
            NOT_LOCALLY: left_out,
        }

    # Presence and never value, for both keys below: a `mirrors` written with
    # nothing after it would otherwise satisfy the exclusivity rule and the
    # absence rule at once, so an entry could state both forms and be read as
    # stating one.
    if "jobs" in entry and "mirrors" in entry:
        raise ConfigError(
            f"{where}.jobs",
            "is stated beside a `mirrors` on the same entry, and § 2 makes the "
            "two exclusive: whichever one an entry states is the whole of what "
            "it mirrors. Read together they leave a consumer choosing which of "
            "two statements of one fact to believe.",
        )
    # ⛔ § 2's level rule for this key, refused where it is written: a
    # `command_root` on an entry whose commands are its jobs' would read as a
    # default each member inherits, and this form exists precisely because one
    # workflow's jobs may run in different roots. ⚠️ Presence and never value,
    # for the reason the exclusivity above is read that way.
    if "jobs" in entry and COMMAND_ROOT_REF in entry:
        raise ConfigError(
            f"{where}.{COMMAND_ROOT_REF}",
            "is stated on an entry whose commands are its `jobs`, and § 2 puts "
            "this key on the member: the directory belongs to the command, and "
            "this form exists because one workflow's jobs may each run "
            "somewhere else. Written here it reads as a default the members "
            "inherit, which is what the filter rule beside it already refuses.",
        )
    if "jobs" in entry and NOT_LOCALLY in entry:
        raise ConfigError(
            f"{where}.{NOT_LOCALLY}",
            "is stated on an entry whose commands are its `jobs`, and § 2 puts this key "
            "on the member: it says why one command is not run here, and written on the "
            "entry it would leave out every job of the workflow under one job's reason.",
        )
    # ⛔ § 2's level rule again, and it covers an entry whose commands are its
    # jobs: each job states the parts of its own command, so a `parts` on that
    # entry is beside no `mirrors` and would read as parts of every job at once.
    # ⚠️ Presence and never value, as above.
    if PARTS in entry and "mirrors" not in entry:
        raise ConfigError(
            f"{where}.{PARTS}",
            "is stated on an entry with no `mirrors` beside it, and § 2 makes it the "
            "parts of the command a `mirrors` states -- on an entry whose commands are "
            "its `jobs`, each job states its own. Here the list names parts of no one "
            "command, and a guard reading it would refuse a call on the strength of a "
            "run the facet never says duplicates it.",
        )
    if "mirrors" in entry:
        if entry["mirrors"] is None:
            raise ConfigError(
                f"{where}.mirrors",
                "is written with nothing after it, which § 2 refuses rather than "
                "reading as the absence it looks like: an entry mirroring no "
                "local command states neither this key nor `jobs`, and one that "
                "meant to state a command and stated none is the same text.",
            )
        yield record(
            _command(entry["mirrors"], f"{where}.mirrors"),
            entry.get(COMMAND_ROOT_REF),
            f"{where}.{COMMAND_ROOT_REF}",
            f"the `{workflow}` workflow",
            None,
            None,
            _parts(entry, f"{where}.{PARTS}"),
            _not_locally(entry, where),
        )
        return
    if "jobs" not in entry:
        return
    jobs = entry["jobs"]
    if not isinstance(jobs, list) or not jobs:
        raise ConfigError(
            f"{where}.jobs",
            f"is {jobs!r}; § 2 states it as the jobs of one workflow that mirror "
            "a local command each, and an entry mirroring nothing states neither "
            "this key nor `mirrors`. Written blank it reads as that absence while "
            "looking like a list somebody filled in.",
        )
    shared = {job.get("job") for job in jobs
              if isinstance(job, dict) and STEP in job and isinstance(job.get("job"), str)}
    for position, job in enumerate(jobs):
        at = f"{where}.jobs[{position}]"
        if not isinstance(job, dict):
            raise ConfigError(
                at,
                f"is {job!r}, and has to be a mapping stating the job's `job` name "
                "and the command it `mirrors` (§ 2).",
            )
        name = job.get("job")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"{at}.job",
                f"is {name!r}; § 2 states the job's id as the workflow file spells "
                "it. Without it nothing can ask the host about this command's own "
                "job, which is the whole of what this form adds.",
            )
        if job.get("mirrors") is None:
            raise ConfigError(
                f"{at}.mirrors",
                "is required (§ 2): a job mirroring no local command is left out "
                "of the list rather than written into it with nothing to mirror.",
            )
        step = _step(job, at, name in shared)
        yield record(
            _command(job["mirrors"], f"{at}.mirrors"),
            job.get(COMMAND_ROOT_REF),
            f"{at}.{COMMAND_ROOT_REF}",
            f"the `{name}` job of the `{workflow}` workflow" if step is None
            else f"the `{step}` check, a step of the `{workflow}` workflow",
            name,
            _path_filter(job, f"{at}.paths"),
            _parts(job, f"{at}.{PARTS}"),
            _not_locally(job, at),
            step,
        )


def _step(job: Block, at: str, shared: bool) -> str | None:
    if STEP not in job:
        if shared:
            raise ConfigError(
                f"{at}.{STEP}",
                "is required (§ 2): another member of the same job states one, so the job is "
                "shared by several checks and its own result is red for any of them. Name the "
                "step that runs this command.",
            )
        return None
    step = job[STEP]
    if not isinstance(step, str) or not step.strip() or step != step.strip():
        raise ConfigError(
            f"{at}.{STEP}",
            f"is {step!r}; § 2 states it as the check's name, as the workflow file names "
            "its step. A blank one names no check.",
        )
    if "paths" in job:
        raise ConfigError(
            f"{at}.paths",
            f"is stated beside `{STEP}`, and the host filters a workflow or a job and never a "
            "step (§ 2), so the filter would state a run that does not happen.",
        )
    return step


def _not_locally(node: Block, where: str) -> str | None:
    if NOT_LOCALLY not in node:
        return None
    reason = node[NOT_LOCALLY]
    if not isinstance(reason, str) or not reason.strip():
        raise ConfigError(
            f"{where}.{NOT_LOCALLY}",
            f"is {reason!r}; § 2 states it as the sentence saying why this command is not "
            "run on a session's machine before a push. The reply and the change's own plan "
            "name the check with it, so a blank one leaves a check out with no reason said.",
        )
    return reason.strip()


def host_run_checks_locally(data: Block) -> bool:
    host = _get(data, "host")
    if not isinstance(host, dict) or "run_checks_locally" not in host:
        return True
    stated = host["run_checks_locally"]
    if not isinstance(stated, bool):
        raise ConfigError(
            RUN_CHECKS_LOCALLY,
            f"is {stated!r}; § 2 states it as a flag: `true` runs the checks a push starts "
            "on the session's machine before it, and `false` leaves them to the host.",
        )
    return stated


def host_local_environment(data: Block) -> str | None:
    host = _get(data, "host")
    if not isinstance(host, dict) or "local_environment" not in host:
        return None
    stated = host["local_environment"]
    if not isinstance(stated, str) or not stated.strip():
        raise ConfigError(
            LOCAL_ENVIRONMENT,
            f"is {stated!r}; § 2 states it as one command printing the directory the local "
            "checks find their tools in. A project whose checks need nothing prepared "
            "leaves the key out.",
        )
    return stated.strip()


def host_runner(data: Block) -> Block | None:
    """§ 2's `host.runner`, held to its shape, or `None` where none is stated.

    The one facet of § 2 that is the **project's** rather than an entry's: it
    states one answer for every job the host runs, which is why it is walked
    here beside the per-entry accessors rather than inside one.

    ⛔ `None` is the stated absence and not a gap -- § 2 makes the block omitted
    where the host kind's own default runner is the answer, and that default is
    the host's and is carried nowhere on this surface. A reader that invented
    one would hold every workflow file to a label the project never chose.

    ⛔ **Presence and never truthiness**, which is § 2's rule for every key here
    whose absence is itself an answer: `supersedes:` written with nothing after
    it is the same text as one somebody meant to fill in, and the omission that
    means *no run retires one made for another event* is the key not being there.
    """
    block = _get(data, "host.runner")
    if block is None:
        return None
    if not isinstance(block, dict):
        raise ConfigError(
            "host.runner",
            f"is {block!r}; § 2 states it as the block saying where this project's "
            "jobs run -- a label, the account's capacity and one job's budget. "
            "Omitted, it means the host kind's own default answers; written as "
            "anything else it reads as a statement and holds nothing.",
        )
    # ⛔ Stated, the block states all three. § 2 defaults none of them: each is a
    # measurement of an account rather than a preference about it, and the
    # permissive direction is what makes that matter -- a budget nobody wrote is
    # a generated job that can hold the only runner there is for as long as it
    # likes, while every reader reports the runner as configured.
    for key in ("label", "concurrent_jobs", "budget_minutes"):
        if block.get(key) in (None, ""):
            raise ConfigError(
                f"host.runner.{key}",
                "is missing. § 2 states all three of `label`, `concurrent_jobs` and "
                "`budget_minutes` wherever the block is stated at all, and defaults "
                "none of them.",
            )
    label = block["label"]
    if not isinstance(label, str) or not label.strip():
        raise ConfigError(
            "host.runner.label",
            f"is {label!r}; § 2 states it as the label every job of this project's "
            "workflows states. A job asking for a label the account has no runner "
            "for never starts at all, so a value nothing can match is a check that "
            "never reports rather than one that fails.",
        )
    for key in ("concurrent_jobs", "budget_minutes"):
        value = block[key]
        # ⛔ `bool` is excluded by name, as § 10's `cap` excludes it: it is an
        # `int` in this language, so `concurrent_jobs: true` would read as a
        # single-runner account and turn every budget into a queue budget on a
        # project that said no such thing.
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ConfigError(
                f"host.runner.{key}",
                f"is {value!r}; it is a whole number of at least one (§ 2). An "
                "account that takes no job at once runs nothing, and a budget below "
                "one minute is a job cancelled before it can start.",
            )
    supersedes = block.get("supersedes")
    walked_supersedes: Value = None
    if isinstance(supersedes, dict):
        # ⛔ The mapping form states a group per workflow and per pull request,
        # which the host kind writes as an expression (§ 2). Exactly one key and
        # exactly one value are admitted: a mapping carrying anything else reads
        # as a statement and holds nothing a reader could compare a file with.
        if set(supersedes) != {"per"} or supersedes.get("per") != "pull_request":
            raise ConfigError(
                "host.runner.supersedes",
                f"is {supersedes!r}; § 2 states it as a group name, or as "
                "`per: pull_request` -- a group per workflow and per pull request, "
                "a manual run its own -- and omits the key where no run retires "
                "another. A mapping stating anything else is no group a reader can "
                "hold a workflow file to.",
            )
        walked_supersedes = {"per": "pull_request"}
    elif "supersedes" in block:
        if not isinstance(supersedes, str) or not supersedes.strip():
            raise ConfigError(
                "host.runner.supersedes",
                f"is {supersedes!r}; § 2 states it as the group a newer run retires "
                "an older one in, or as `per: pull_request`, and omits the key where "
                "none does. Written blank it is the same text as a group somebody "
                "meant to name, and the two readings send a consumer meeting a "
                "cancelled run opposite ways.",
            )
        walked_supersedes = supersedes.strip()
    return {
        "label": label.strip(),
        "concurrent_jobs": block["concurrent_jobs"],
        "budget_minutes": block["budget_minutes"],
        "supersedes": walked_supersedes,
        # ⚠️ Derived and not a key: § 2 states that `concurrent_jobs` is what
        # gives the budget its meaning, so the one fact a consumer reads off the
        # pair is carried here rather than recomputed per reader.
        "budget_is_a_queue_budget": block["concurrent_jobs"] == 1,
    }


def host_pull_request_title(data: Block) -> Block | None:
    """§ 2's `host.pull_request_title`, held to its shape, or `None` where none is stated.

    The facet beside `host.runner` and the project's rather than an entry's for
    the same reason: it states one answer for every pull request this project
    opens. ⛔ `None` is the stated absence -- a project whose titles are prose
    has no rule for anything to hold them to, and a reader inventing one would
    refuse every title that project has ever written.

    ⛔ **Shape only, and no derivation.** What the form composes into -- the
    expression a gate enforces, the title a role writes -- is one derivation
    read through its own consumer, so a second one here would be free to
    disagree with the file that gets installed.
    """
    block = _get(data, "host.pull_request_title")
    if block is None:
        return None
    if not isinstance(block, dict):
        raise ConfigError(
            "host.pull_request_title",
            f"is {block!r}; § 2 states it as the block saying what a pull request "
            "title opens with -- one reference, whether more than one may appear, "
            "and the base refs a title is held on. Omitted, it means titles here "
            "carry no reference; written as anything else it reads as a statement "
            "and holds nothing.",
        )
    reference = block.get("reference")
    if not isinstance(reference, str) or not reference.strip():
        raise ConfigError(
            "host.pull_request_title.reference",
            f"is {reference!r}; § 2 states it as one work-item reference, with "
            f"`{PLACEHOLDER}` standing where the identifier goes.",
        )
    # ⛔ Exactly one placeholder, and both directions refused. ⚠️ Neither is a
    # shape a reader could repair: none leaves the finishing role with no place
    # to put the identifier it is writing the title for -- a value that reads as
    # a form and renders nothing -- and several leave it with no answer about
    # which identifier is which, on a facet whose whole point is that one
    # statement serves the role and the gate alike.
    occurrences = reference.count(PLACEHOLDER)
    if occurrences != 1:
        raise ConfigError(
            "host.pull_request_title.reference",
            f"is {reference!r}, which states `{PLACEHOLDER}` {occurrences} times; "
            "§ 2 states it exactly once. A reference with no place for the "
            "identifier is one no role can render a title from, and a reference "
            "with two says nothing about which identifier is which.",
        )
    # ⛔ A flag and never truthiness, which is this surface's rule for every key
    # whose two values send a consumer opposite ways: `repeated: "no"` is a
    # non-empty string, so a reader asking whether it is set would admit more
    # than one reference on a project that wrote the opposite word.
    repeated = block.get("repeated")
    if not isinstance(repeated, bool):
        raise ConfigError(
            "host.pull_request_title.repeated",
            f"is {repeated!r}; § 2 states it as a flag, written wherever the block "
            "is written and defaulted neither way. A form admitting one reference "
            "refuses what a role writes for a change closing two items, and a form "
            "admitting several admits what a project meant to refuse.",
        )
    into = block.get("into")
    if not isinstance(into, list) or not into:
        raise ConfigError(
            "host.pull_request_title.into",
            f"is {into!r}; § 2 states it as the base refs a title is held on, in a "
            f"trigger's own ref vocabulary, with {ANY_REF!r} for every pull "
            "request. An empty list is a gate that never fires while reading as "
            "one that does.",
        )
    for index, ref in enumerate(into):
        if not isinstance(ref, str) or not ref.strip():
            raise ConfigError(
                f"host.pull_request_title.into[{index}]",
                f"is {ref!r}; each member is one base ref pattern, and a blank one "
                "is the same text as a pattern somebody meant to write.",
            )
    return {
        "reference": reference,
        "repeated": repeated,
        "into": [ref.strip() for ref in into if isinstance(ref, str)],
    }


CLASSIFICATION_KEY = "work_item.classification"
# The facets § 4.9 names whose `label` carrier owns every label opening with its
# prefix, so a label one of them carries is that facet's fact and not a stray.
CLASSIFICATION_PREFIXED = (
    "work_item.type",
    "work_item.estimate",
    "work_item.priority",
    "work_item.code_root",
    "work_item.grouping",
)


def _label_owner(data: Block, label: str) -> str | None:
    """The key § 4.9 says accounts for a label other than the classification set.

    ⛔ The owners are the ones the section lists and no others: a prefixed facet
    carried on labels, § 27's map read off a label, a `label_absent` gate and a
    route. Whatever else a repository's label set holds -- a host default, a label
    left over from older practice -- has no owner, which is the case the facet is
    there to refuse.
    """
    for facet in CLASSIFICATION_PREFIXED:
        if _get(data, f"{facet}.carrier") != "label":
            continue
        prefix = _get(data, f"{facet}.label_prefix")
        prefix = prefix if isinstance(prefix, str) else ""
        if prefix and label.startswith(prefix):
            return f"{facet}.label_prefix"
        # ⚠️ A prefix is not required of every facet on labels -- § 4.1's type may
        # be carried on bare labels, which `route_for` reads the same way -- so the
        # facet's own values, each under whatever prefix it states, are its labels
        # too. Without this the item's type label reads as a stray.
        values = _get(data, f"{facet}.values")
        if isinstance(values, list) and label in {f"{prefix}{one}" for one in values}:
            return f"{facet}.values"
    prefix = _get(data, f"{PEOPLE_KEY}.label_prefix")
    if (
        _get(data, f"{PEOPLE_KEY}.key") == "label"
        and isinstance(prefix, str) and prefix
        and label.startswith(prefix)
    ):
        return f"{PEOPLE_KEY}.label_prefix"
    gate = _get(data, "readiness")
    for index, entry in enumerate(gate if isinstance(gate, list) else []):
        if (
            isinstance(entry, dict) and entry.get("check") == "label_absent"
            and str(entry.get("label")) == label
        ):
            return f"readiness[{index}]"
    routes = _get(data, ROUTES_KEY)
    for index, entry in enumerate(routes if isinstance(routes, list) else []):
        if isinstance(entry, dict) and entry.get("label") is not None and str(
            entry["label"]
        ) == label:
            return f"{ROUTES_KEY}[{index}]"
    return None


def _count(data: Block, key: str, floor: int) -> int | None:
    """One of § 4.9's two bounds, held to being a whole number no lower than `floor`.

    ⛔ A boolean is refused although Python reads it as a number: `at_most: true`
    is somebody's yes to a question the key does not ask, and read as 1 it would
    refuse every item carrying two values.
    """
    value = _get(data, f"{CLASSIFICATION_KEY}.{key}")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < floor:
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.{key}",
            f"is {value!r}; § 4.9 states it as a whole number of labels, no lower "
            f"than {floor}.",
        )
    return value


def work_item_classification(data: Block) -> Block | None:
    """§ 4.9's facet, held to its shape: `None` where the project states none.

    ⛔ Optional, and the absence is the old behaviour rather than a gap: the facet
    is new, and a key made required would invalidate every configuration written
    before it. `carrier: none` with its reason is the stated absence; the reason
    itself is the surface's `# absent_reason` marker, held where every facet's is.
    """
    facet = _get(data, CLASSIFICATION_KEY)
    if facet is None:
        return None
    if not isinstance(facet, dict):
        raise ConfigError(
            CLASSIFICATION_KEY,
            f"is {facet!r}; § 4.9 states it as a block with a `carrier`.",
        )
    carrier = facet.get("carrier")
    if carrier is None:
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.carrier",
            "required where the facet is written: § 4.9 reads `label` or `none` "
            "here, and a block with neither says nothing about which.",
        )
    if carrier == "none":
        return {"carrier": "none",
                "absent_reason": " ".join(str(facet.get("absent_reason")).split())}
    name = facet.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.name",
            f"is {name!r}; required when the carrier is `label`. It is what a report "
            "calls the axis, so a refusal can say which classification an item "
            "lacks (§ 4.9).",
        )
    values = facet.get("values")
    if not isinstance(values, list) or not values:
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.values",
            f"is {values!r}; § 4.9 states the closed set as a list, written as one "
            "even where it holds one label. A single label written bare reads as "
            "its letters, each of them a label nothing carries.",
        )
    for index, value in enumerate(values):
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{CLASSIFICATION_KEY}.values[{index}]",
                f"is {value!r}, which names no label (§ 4.9).",
            )
        owner = _label_owner(data, value)
        if owner:
            raise ConfigError(
                f"{CLASSIFICATION_KEY}.values[{index}]",
                f"is {value!r}, which `{owner}` already reads as its own label. Two "
                "keys reading one label each as their own fact disagree about what "
                "the item carries (§ 4.9).",
            )
    if len(set(values)) != len(values):
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.values",
            f"repeats a label in {values!r} (§ 4.9).",
        )
    at_least = _count(data, "at_least", 0)
    at_least = 1 if at_least is None else at_least
    at_most = _count(data, "at_most", max(at_least, 1))
    if at_least > len(values):
        raise ConfigError(
            f"{CLASSIFICATION_KEY}.at_least",
            f"is {at_least}, and `values` holds {len(values)}: no item could carry "
            "enough of them, so every filing would be refused (§ 4.9).",
        )
    return {
        "carrier": "label",
        "name": name.strip(),
        "values": [value.strip() for value in values if isinstance(value, str)],
        "at_least": at_least,
        "at_most": at_most,
    }


def classification_for(data: Block, labels: list[str]) -> Block:
    """§ 4.9's verdict on the labels one item carries.

    ⛔ Every problem is named, not the first: a verify step that heard about one
    stray label would fix it and be refused again on the count.
    """
    facet = work_item_classification(data)
    if facet is None:
        return {
            "verdict": "unstated",
            "detail": f"`{CLASSIFICATION_KEY}` is not stated, so no label set is held "
            "and the item is filed as it was before the key existed (§ 4.9).",
        }
    if facet["carrier"] == "none":
        return {
            "verdict": "none",
            "absent_reason": facet["absent_reason"],
            "detail": "the project classifies with no closed set, by its own stated "
            "reason, so nothing is held (§ 4.9).",
        }
    held = [str(label) for label in labels]
    values = as_texts(facet["values"])
    at_least, at_most = facet["at_least"], facet["at_most"]
    allowed = set(values)
    classified = [label for label in held if label in allowed]
    owned: Block = {}
    stray: list[str] = []
    for label in held:
        if label in allowed:
            continue
        owner = _label_owner(data, label)
        if owner:
            owned[label] = owner
        else:
            stray.append(label)
    problems: list[Value] = []
    if isinstance(at_least, int) and len(classified) < at_least:
        problems.append(
            f"carries {len(classified)} {facet['name']} label(s) and needs at least "
            f"{facet['at_least']}, out of {', '.join(values)}"
        )
    if isinstance(at_most, int) and len(classified) > at_most:
        problems.append(
            f"carries {len(classified)} {facet['name']} label(s) "
            f"({', '.join(classified)}) and allows at most {facet['at_most']}"
        )
    for label in stray:
        problems.append(
            f"carries {label!r}, which is not in the {facet['name']} set and which no "
            "other key accounts for"
        )
    return {
        "verdict": "refused" if problems else "holds",
        "name": facet["name"],
        "values": facet["values"],
        "at_least": facet["at_least"],
        "at_most": facet["at_most"],
        "classified": [*classified],
        "accounted_elsewhere": owned,
        "problems": problems,
    }


# § 2 → Which way history moves between an item branch and its base. What each
# landing method admits onto a held branch, said by the reader so a role reads
# it from the one place the guard (§ 7) reads the method from.
INTO_AN_ITEM_BRANCH = ("the base merged into the item branch and pushed; never a rebase of a "
                       "pushed item branch and a force push")
LINEAR_FORMS = ("a local merge or pull only in a form that writes no merge commit "
                "(`--ff-only`, `--squash`, or a pull's `--rebase`)")
ONTO_A_HELD_BRANCH = {
    "squash": f"a change by the host's squash merge; {LINEAR_FORMS}; no merge commit by any route",
    "rebase": f"a change by the host's rebase merge; {LINEAR_FORMS}; no merge commit by any route",
    "merge_commit": f"a change by the host's merge, as that change's one merge commit; "
                    f"{LINEAR_FORMS}; no other merge commit, so a push carrying a merge commit "
                    f"no held branch on the remote holds yet is refused as under the other "
                    f"methods",
}


def history_direction(method: Value) -> Block:
    """§ 2's two rules for this project's landing method, as the reader states them.

    ⛔ `merge_commit` is admitted and not refused: it is a method an adopter states,
    and what it admits is the host's own merge commit and nothing beside it.
    """
    stated = str(method) if isinstance(method, str) else ""
    return {
        "into_an_item_branch": INTO_AN_ITEM_BRANCH,
        "onto_a_held_branch": ONTO_A_HELD_BRANCH.get(
            stated, "unstated: `host.landing.method` names none of the three methods"),
        "host_merge_commit_admitted": stated == "merge_commit",
    }


def host_landing_bases(data: Block) -> list[str]:
    """§ 2's `host.landing.bases`, held to its shape: the branches a change lands on.

    ⛔ An empty list where the key is not stated, which is the project landing on the
    integration branch alone -- the derivation § 10 makes and this key never restates.
    ⚠️ A single string is refused rather than read as one pattern: this list widens what a
    reader counts as landed work, so a misspelt shape is reported rather than read as either
    more or less than the project wrote.
    """
    bases = _get(data, "host.landing.bases")
    if bases is None:
        return []
    if not isinstance(bases, list):
        raise ConfigError(
            "host.landing.bases",
            f"is {bases!r}; § 2 states it as a list of the branches a pull request lands "
            "on beside the integration branch, each a glob matched against the whole "
            "branch name. Omitted, changes land on the integration branch alone.",
        )
    for index, pattern in enumerate(bases):
        if not isinstance(pattern, str) or not pattern.strip():
            raise ConfigError(
                f"host.landing.bases[{index}]",
                f"is {pattern!r}; each member is one branch pattern, and a blank one "
                "is the same text as a pattern somebody meant to write.",
            )
    return [pattern.strip() for pattern in bases if isinstance(pattern, str)]


def _command(mirrors: Value, where: str) -> str:
    """The one command a `mirrors` states, wherever it sits.

    ⛔ A list is refused here and was tolerated before § 2 stated the second
    form: several commands behind one workflow name are the jobs that mirror
    them, each stating its own, so a list would be a second shape for a fact the
    surface now states once -- and the one that cannot say which command a
    filter or a job name belongs to. § 13's refusal reads this to find a done
    check the host already runs, and would hold nothing against a shape it
    cannot read.
    """
    if not isinstance(mirrors, str):
        raise ConfigError(
            where,
            f"is {mirrors!r}, and § 2 states one local command per `mirrors`. "
            "Several behind one workflow name are its `jobs`, each mirroring the "
            "command its own run answers about.",
        )
    return mirrors


def _parts(node: Block, where: str) -> list[str]:
    """The parts a mirrored command states, or `[]` where it states none (§ 2).

    ⛔ **Presence and never value**, which is § 2's rule for every key of this
    facet whose absence is itself an answer: a `parts` written blank is the same
    text as one somebody meant to fill in, and the omission that means *no part
    of this command is answered for on its own* is the key not being there.
    """
    if PARTS not in node:
        return []
    parts = node[PARTS]
    if not isinstance(parts, list) or not parts:
        raise ConfigError(
            where,
            f"is {parts!r}; § 2 states it as a list of the commands the mirrored "
            "command runs, each of which its run also answers for, and omitted where "
            "no part is. Written as anything else it reads as a list somebody filled "
            "in and guards nothing.",
        )
    for index, part in enumerate(parts):
        if not isinstance(part, str) or not part.strip():
            raise ConfigError(
                f"{where}[{index}]",
                f"is {part!r}, which names no command (§ 2). A part naming nothing "
                "matches no call while reading as one somebody stated.",
            )
    return [str(part) for part in parts]


def _every_key(data: Value, prefix: str = "") -> Iterator[tuple[str, str]]:
    """Yield (bare key, the path it sits at) for every key in a configuration.

    At any depth and through lists, which is what the marker's own statement on
    the surface asks for.
    """
    if isinstance(data, dict):
        for key, value in data.items():
            # ⚠️ A non-string key is quoted in the path, because YAML admits one
            # and `on:` reads back as `True`: a refusal naming `True.audit_trail`
            # sends a reader to a key their file does not contain, out of the one
            # module whose whole promise is naming the key.
            path = f"{prefix}{key}" if isinstance(key, str) else f"{prefix}{key!r}"
            yield str(key), path
            yield from _every_key(value, f"{path}.")
    elif isinstance(data, list):
        for index, item in enumerate(data):
            yield from _every_key(item, f"{prefix[:-1]}[{index}].")


def _memory(data: Block, parts: list[Value]) -> None:
    """§ 25's block, against the third that writes it.

    ⛔ **Both directions, because the two misconfigurations fail opposite ways.**
    A store configured where the third does not run is a path nothing ever writes,
    which reads from the configuration exactly like a store that is kept current.
    A third that runs with `carrier: none` is the role choosing a path of its own,
    which is the one fact § 25 exists to have given it.

    ⚠️ The shape rules alone. Whether `carrier` is written at all is the surface's
    `# required` marker, which values it and `write_from` may take is its
    alternation, and whether `store`, `index` and `write_from` are written is its
    conditional marker -- each performed by the generic rules above. What is left
    here is the agreement with `session.parts`, the keys a carrier cannot read,
    and the one pairing of two stated values that is the hazard as a permission.
    """
    carrier = _get(data, f"{MEMORY_KEY}.carrier")
    # ⛔ A shape rule answers what a value has to be and never whether it is
    # written: requiredness is the `# required` marker, enforced above, and a
    # rule refusing absence here would state one fact twice -- outliving the
    # first the day a resolved surface stops marking the key (§ 1).
    if carrier is None:
        return

    runs = MEMORY_THIRD in parts
    if runs and carrier == "none":
        raise ConfigError(
            f"{MEMORY_KEY}.carrier",
            f"is `none` while `session.parts` names the `{MEMORY_THIRD}` third "
            "(§ 25), which is a third mapped to write a store the project says it "
            "keeps none of. A role meeting that writes to a path of its own "
            "choosing -- under a derived location, a different path in every tree, "
            "reported as a save that succeeded. State a carrier, or drop the third.",
        )
    if not runs and carrier != "none":
        raise ConfigError(
            f"{MEMORY_KEY}.carrier",
            f"states a memory store while `session.parts` does not run the "
            f"`{MEMORY_THIRD}` third, so nothing here ever writes it (§ 25). A "
            "store configured for a third nothing runs reads from the "
            "configuration exactly like one being kept current. Run the third, or "
            "state `carrier: none` with the reason.",
        )

    # ⛔ Refused rather than accepted and unread, carrier by carrier: a key naming
    # a location nothing opens is a project believing its store is pinned while
    # every tree still derives its own.
    unread = {
        "derived": (
            ("store", "index"),
            "Under that carrier the harness decides where the store is and the "
            "procedure resolves nothing inside it, so this key is read by nothing "
            "while reading as a store somebody pinned. State `carrier: path` with "
            "the store, or drop the key.",
        ),
        "none": (
            ("store", "index", "write_from"),
            "Under that carrier the memory third does not run, so there is nothing "
            "to write and nobody to read this. Run the third with a carrier, or "
            "drop the key.",
        ),
    }.get(carrier) if isinstance(carrier, str) else None
    if unread:
        keys, why = unread
        for key in keys:
            if _has(data, f"{MEMORY_KEY}.{key}"):
                raise ConfigError(
                    f"{MEMORY_KEY}.{key}",
                    f"is written beside `carrier: {carrier}` (§ 25). {why}",
                )
    index = _get(data, f"{MEMORY_KEY}.index")
    if isinstance(index, str) and (
        os.path.isabs(index) or ".." in index.replace("\\", "/").split("/")
    ):
        # ⛔ The store is the unit this facet addresses, so an index outside it is
        # a second store with one file in it, pointed at by the key that was
        # meant to name the first one's. ⚠️ Refused here rather than at the write,
        # where a role meeting it has already resolved a path it may not write.
        raise ConfigError(
            f"{MEMORY_KEY}.index",
            f"is {index!r}, which reaches outside the store (§ 25). It names the "
            "one file inside `store` that every session reads -- an absolute path "
            "or one climbing out with `..` makes it a second store with a single "
            "file in it, under the key that was supposed to name the first one's.",
        )
    if carrier == "derived" and _get(data, f"{MEMORY_KEY}.write_from") == "any_tree":
        # ⛔ The one pairing of two individually legal values that is the hazard
        # itself, and the one rule here no single-key marker reaches. Under a
        # derived store *wherever the session is standing* is a different store,
        # so this pair licenses exactly the write § 25 is written to stop -- and
        # licenses it in the shape that reports success.
        raise ConfigError(
            f"{MEMORY_KEY}.write_from",
            "is `any_tree` beside `carrier: derived` (§ 25), which is the hazard "
            "written as a permission: a derived store is derived from the working "
            "directory, so a save from a tree writes a store the checkout never "
            "reads and reports that it succeeded. Pin the store with "
            "`carrier: path`, or state `main_tree` and let the third refuse from "
            "a tree.",
        )


def _place_marker(data: Block, path: str, marker: str) -> None:
    """Write `marker` at `path`, making the blocks above it where they are absent.

    Used by the report alone. ⚠️ A listed key's parents may be missing entirely
    -- a project that moved every chat facet out writes no `chat:` block -- so
    the marker is placed rather than assigned, and a parent that is some other
    kind of value is left alone: this is a report, and refusing inside one would
    replace a project's statement with a traceback.
    """
    parts = path.split(".")
    node = data
    for part in parts[:-1]:
        child = node.get(part)
        if child is None:
            child = {}
            node[part] = child
        elif not isinstance(child, dict):
            return
        node = child
    node[parts[-1]] = marker


def _valued(value: Value) -> bool:
    """Whether a resolved value is an answer rather than a shape.

    ⛔ Null, an empty list and an empty string state nothing, and § 28 turns on
    that distinction rather than on a key's presence: a project that moves a
    value out leaves the key behind, and a marked default lands on it whether
    the project wrote one or not.
    """
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict)):
        return bool(value)
    # ⚠️ A number or a boolean is a value, zero and false included: what this
    # asks is whether the key was answered, not whether the answer is truthy.
    return True


def _private(data: Block, facts: Facts) -> list[str]:
    """§ 28's listed keys, held to the surface's marks. Returns what it supplies.

    ⛔ Read before requiredness is enforced, and that order is the rule rather
    than an implementation detail: a key the private layer supplies is *stated*,
    so the other order refuses every project that moves a conditionally required
    value out of its tracked file -- § 9's archive address being exactly that
    key.

    ⚠️ What is **not** here is the resolution. The values are read where they are
    read (`Config.get`), because the file is outside the repository and may be
    absent on a machine that only validates -- the examples load on every
    machine this suite runs on, and each one of them would otherwise need a
    private file shipped beside it, which is the value this facet exists to keep
    out of the tree.
    """
    marked = facts.get("private") or {}
    carrier = _get(data, f"{PRIVATE_KEY}.carrier")
    listed = _get(data, PRIVATE_KEYS_PATH)
    if carrier != PRIVATE_FILE:
        if _valued(listed):
            raise ConfigError(
                PRIVATE_KEYS_PATH,
                f"names {len(_walked(listed))} key(s) under `{PRIVATE_KEY}.carrier: "
                f"{carrier}`, so the list is a set of keys nothing answers (§ 28). "
                f"The pointer and the list are halves of one statement: carry "
                f"`{PRIVATE_FILE}` and address the file, or delete the list.",
            )
        return []
    if listed is not None and not isinstance(listed, list):
        raise ConfigError(
            PRIVATE_KEYS_PATH,
            f"is {type(listed).__name__} rather than a list of dotted key paths (§ 28).",
        )
    # ⚠️ An empty list is half a statement only where no block is named either:
    # a project moving a whole facet out and no single value is a pointer that
    # supplies something, and `blocks` is where it says what.
    if not listed and not _private_block_rows(data):
        raise ConfigError(
            PRIVATE_KEYS_PATH,
            f"is empty under `{PRIVATE_KEY}.carrier: {PRIVATE_FILE}`, and "
            f"`{PRIVATE_BLOCKS_PATH}` names no block, so the pointer addresses a "
            "file nothing is read out of (§ 28). Every path resolved privately is "
            "named in one of the two, which is what makes a missing layer a named "
            "absence rather than a silent empty value.",
        )
    listed = listed or []
    if not str(_get(data, PRIVATE_SOURCE_PATH) or "").strip():
        raise ConfigError(
            PRIVATE_SOURCE_PATH,
            f"is blank under `{PRIVATE_KEY}.carrier: {PRIVATE_FILE}` (§ 28). The "
            "pointer is the whole of what the tracked file carries about these "
            "values, so one that addresses nothing is reported here rather than "
            "at the first read.",
        )
    supplied: list[str] = []
    for entry in listed:
        path = str(entry).strip()
        if path in supplied:
            raise ConfigError(
                PRIVATE_KEYS_PATH,
                f"names {path!r} twice (§ 28). One statement per key: a path listed "
                "twice reads as two facts the private file answers once.",
            )
        if path not in marked:
            raise ConfigError(
                PRIVATE_KEYS_PATH,
                f"names {path!r}, which the surface marks `# private` nowhere "
                "(§ 28). The mark is what makes a key eligible, and that section "
                "states why an unmarked key may not be listed.",
            )
        if _valued(_get(data, path)):
            raise ConfigError(
                path,
                f"carries a value and is named in `{PRIVATE_KEYS_PATH}` (§ 28). Two "
                "statements of one fact are free to disagree, and this pair "
                "disagrees in the direction that matters: the tracked half is the "
                "one in review. The key may keep its shape -- null, or an empty "
                "list -- and the value belongs in the private file alone.",
            )
        supplied.append(path)
    return supplied


def _private_block_rows(data: Block) -> list[Value]:
    """§ 28's `blocks` as written, or `[]` where none is stated."""
    rows = _get(data, PRIVATE_BLOCKS_PATH)
    return rows if isinstance(rows, list) else ([] if rows is None else [rows])


def _private_blocks(data: Block, facts: Facts) -> list[str]:
    """§ 28's named blocks, held to the surface's marks. Returns their paths.

    ⛔ Every row names a block the surface marks `# private_block` and states why
    it is outside review, and the reason is required rather than optional: what a
    reviewer is not being shown is readable in the tracked file, never a facet
    simply missing. ⚠️ Held here against the tracked file alone, so it runs
    before the layer is read -- a refusal of the list never waits on a file.
    """
    rows = _private_block_rows(data)
    if not rows:
        return []
    carrier = _get(data, f"{PRIVATE_KEY}.carrier")
    if carrier != PRIVATE_FILE:
        raise ConfigError(
            PRIVATE_BLOCKS_PATH,
            f"names {len(rows)} block(s) under `{PRIVATE_KEY}.carrier: {carrier}`, "
            "so the list is a set of blocks nothing answers (§ 28). Carry "
            f"`{PRIVATE_FILE}` and address the file, or delete the list.",
        )
    marked = facts.get("private_blocks") or {}
    keys = [str(key).strip() for key in _walked(_get(data, PRIVATE_KEYS_PATH))]
    named: list[str] = []
    for index, row in enumerate(rows):
        at = f"{PRIVATE_BLOCKS_PATH}[{index}]"
        if not isinstance(row, dict) or set(row) - {"block", "reason"}:
            raise ConfigError(
                at,
                "is not a row of `block` and `reason` (§ 28). A block is named by "
                "its dotted path and carries why it is outside review, and nothing "
                "else.",
            )
        path = str(row.get("block") or "").strip()
        if not path:
            raise ConfigError(f"{at}.block", "is blank; a row names one block (§ 28).")
        if not str(row.get("reason") or "").strip():
            raise ConfigError(
                f"{at}.reason",
                f"is blank for {path!r} (§ 28). The reason a block is outside review "
                "is the one statement about it the tracked file carries, so a "
                "reviewer sees what they are not being shown rather than finding a "
                "facet simply missing.",
            )
        if path not in marked:
            raise ConfigError(
                f"{at}.block",
                f"names {path!r}, which the surface marks `# private_block` nowhere "
                "(§ 28). The mark is what makes a block eligible: a loop facet -- "
                "statuses, the readiness list, the host's checks -- is a rule the "
                "migration exists to make reviewable and is never marked.",
            )
        if path in named:
            raise ConfigError(
                f"{at}.block",
                f"names {path!r} a second time (§ 28). One statement per block: two "
                "rows over one block read as two facts the private file answers once.",
            )
        for key in keys:
            if key == path or key.startswith(f"{path}."):
                raise ConfigError(
                    f"{at}.block",
                    f"holds {key!r}, which `{PRIVATE_KEYS_PATH}` also names (§ 28). A "
                    "key inside a named block is supplied with the block, so listing "
                    "it too is a second statement of it.",
                )
        named.append(path)
    if not str(_get(data, PRIVATE_SOURCE_PATH) or "").strip():
        raise ConfigError(
            PRIVATE_SOURCE_PATH,
            f"is blank under `{PRIVATE_KEY}.carrier: {PRIVATE_FILE}`, and "
            f"`{PRIVATE_BLOCKS_PATH}` names {', '.join(named)} (§ 28).",
        )
    return named


def _main_checkout_path(skills_root: str, path: str) -> str | None:
    """Where `path`, inside the tree `skills_root` is in, sits in the main checkout.

    `None` where there is no other place to look: `skills_root` is not in a git
    tree, the tree is the main checkout itself, the repository is bare, or `path`
    lies outside the tree. The main checkout is the parent of the repository's
    common directory, which every tree of one repository shares (§ 28).
    """
    import subprocess  # noqa: PLC0415 -- read only where a tree lacks the file

    try:
        read = subprocess.run(
            ["git", "-C", skills_root, "rev-parse", "--path-format=absolute",
             "--show-toplevel", "--git-common-dir"],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    lines = read.stdout.splitlines()
    if read.returncode != 0 or len(lines) != 2:
        return None
    top, common = (os.path.realpath(line) for line in lines)
    if os.path.basename(common) != ".git":
        return None
    main = os.path.dirname(common)
    held = os.path.realpath(path)
    if main == top or os.path.commonpath([held, top]) != top:
        return None
    return os.path.join(main, os.path.relpath(held, top))


def _untracked_source(skills_root: str, source: Value) -> tuple[str, list[str]]:
    """The path an untracked file the configuration points at is read from, and
    every path tried for it.

    ⛔ **A tree's own copy first, then the main checkout's** (§ 28): the file is
    git-ignored by design, so a tree the procedure cuts is a fresh checkout that
    carries none, and the same relative path resolved against the main checkout
    is the one copy the machine holds. Where neither holds it, the first path is
    the one to open and both are the ones a refusal names. The main checkout
    reads exactly the one path it always read.
    """
    own = os.path.normpath(os.path.join(skills_root, str(source)))
    if os.path.isfile(own):
        return own, [own]
    other = _main_checkout_path(skills_root, own)
    if other is None:
        return own, [own]
    if os.path.isfile(other):
        return other, [own, other]
    return own, [own, other]


def _tried(paths: list[str]) -> str:
    """The paths an untracked file was looked for at, as a refusal names them."""
    if len(paths) == 1:
        return f"at {paths[0]!r}"
    return f"at {paths[0]!r}, nor in the main checkout at {paths[1]!r}"


def _read_private_file(skills_root: str, source: Value, supplies: list[str]) -> Block:
    """§ 28's private file as a mapping of dotted path to value. Every failure stops.

    One reader for both halves of the facet, so the listed keys and the named
    blocks are held to one statement of what the file is.
    """
    path, tried = _untracked_source(skills_root, source)
    try:
        with open(path, encoding="utf-8") as handle:
            values = _load_yaml(handle.read(), PRIVATE_SOURCE_PATH)
    except OSError as error:
        raise ConfigError(
            PRIVATE_SOURCE_PATH,
            f"names {source!r}, which did not open {_tried(tried)} "
            f"({error.__class__.__name__}). It was to supply "
            f"{', '.join(supplies)} (§ 28), and a layer that is not there is "
            "reported by name rather than resolved to nothing -- a value "
            "measured from an absent file looks exactly like one measured "
            "from an empty project.",
        ) from None
    if not isinstance(values, dict) or not values:
        # ⚠️ The empty mapping is named as empty rather than as the wrong
        # type: *read as dict rather than a mapping* is a sentence about a
        # dict, which reads as a bug in the reader to whoever gets it.
        held = "nothing at all" if isinstance(values, dict) else type(values).__name__
        raise ConfigError(
            PRIVATE_SOURCE_PATH,
            f"names {source!r}, which read as {held} rather than a mapping of "
            f"dotted key path to value (§ 28) -- and it was to supply "
            f"{', '.join(supplies)}. Nested blocks are not read and a document is "
            "not parsed: a second resolver of this surface is free to disagree "
            "with the one that validated the list.",
        )
    return values


def _with_private_blocks(data: Block, skills_root: str, facts: Facts,
                         layer: Block | None = None) -> tuple[Block, list[str]]:
    """The configuration with § 28's named blocks put in place, and their paths.

    ⛔ **Read at load and not at read, which is the opposite of a listed key**, and
    the reason is what a block is: it holds rules this reader validates and every
    accessor reads, so a block left out until something asked for it would be a
    facet nothing ever checked. ⚠️ The cost is stated in § 28: a project naming a
    block does not load on a machine without the file, and the refusal names the
    file and the blocks.

    Each block is taken whole from the one entry naming its path, never merged
    with anything in the tracked file -- which carries nothing at or under it.

    ⚠️ `layer` is the private file's contents handed in rather than read, for a
    writer holding a layer it has not written yet: setup reads its own edit back
    through this resolver before writing either file.
    """
    named = _private_blocks(data, facts)
    if not named:
        return data, []
    for path in named:
        if _has(data, path):
            raise ConfigError(
                path,
                f"is stated in the tracked file and named in `{PRIVATE_BLOCKS_PATH}` "
                "(§ 28). A named block is supplied whole by the private file, so "
                "anything at or under it here is a second statement of it -- and the "
                "one in review. Delete it here.",
            )
    source = _get(data, PRIVATE_SOURCE_PATH)
    values = layer if layer is not None else _read_private_file(skills_root, source, named)
    merged = copy.deepcopy(data)
    for path in named:
        if path not in values:
            raise ConfigError(
                PRIVATE_SOURCE_PATH,
                f"names {source!r}, which carries no {path!r} -- a block "
                f"`{PRIVATE_BLOCKS_PATH}` says it supplies (§ 28). The block is one "
                "entry, keyed by its absolute path and holding the block whole.",
            )
        if not _valued(values[path]):
            raise ConfigError(
                PRIVATE_SOURCE_PATH,
                f"names {source!r}, which carries {path!r} with nothing under it "
                f"({values[path]!r}). A named block is the project's statement that "
                "this file answers it (§ 28).",
            )
        _set_path(merged, path, copy.deepcopy(values[path]))
    return merged, named


def _set_path(data: Block, path: str, value: Value) -> None:
    """Put `value` at a dotted path, making the mappings above it."""
    *parents, leaf = path.split(".")
    node = data
    for part in parents:
        child = node.get(part)
        if not isinstance(child, dict):
            child = {}
            node[part] = child
        node = child
    node[leaf] = value


def _workflows_anywhere(data: Block, facts: Facts) -> set[str]:
    """Every workflow name this project states, across every code root.

    ⛔ Read from the whole configuration rather than from the view being
    validated, and that is a correctness fix rather than a convenience: § 1's
    collection resolves one view per root, each carrying **that root's** `host`
    block, while § 31's facet is the project's and not a root's. So a suite
    naming a workflow stated under one root is validated against another root's
    checks as well — and a reference check reading only the view would refuse a
    configuration somebody legitimately wrote, every time a project with several
    roots stated a tier. ⚠️ The direction matters: a false refusal at load time
    stops every role on that project, which is the one way this guard may not
    fail.

    ⚠️ `checks_local` needs no such union, being a project-level key: § 1's
    per-root blocks are `branch_model` and `host`, read off the surface rather
    than listed here, so a command resolves the same in every view.
    """
    out = {entry.get("workflow") for entry in as_blocks(_get(data, "host.checks"))}
    # ⚠️ The single form states `roots.code` as a path string, so the collection
    # walk below is skipped rather than attempted on it: § 1 gives the key two
    # shapes and a reader assuming the richer one raises on every project that
    # wrote the simpler one. Found by this module's own suite, which loads a
    # configuration of each shape.
    collection = _get(data, "roots.code")
    for named in (collection.values() if isinstance(collection, dict) else ()):
        if not isinstance(named, dict):
            continue
        for name in facts.get("per_root") or ():
            block = named.get(name)
            if not isinstance(block, dict):
                continue
            out.update(entry.get("workflow") for entry in as_blocks(block.get("checks")))
    return {name for name in out if isinstance(name, str) and name}


KEPT_RESOURCES_PATH = "branch_model.resource_kept"
KEPT_RESOURCE_KEYS = ("matches", "why")


def _kept_resources(data: Block, listed: bool) -> None:
    """§ 10's `resource_kept`, entry by entry: what a stack leaves that the project keeps."""
    kept = _get(data, KEPT_RESOURCES_PATH)
    if kept is None:
        return
    if not isinstance(kept, list):
        raise ConfigError(
            KEPT_RESOURCES_PATH,
            f"is {type(kept).__name__} and § 10 states a list of blocks. `[]` is the empty "
            "form, where nothing a stack leaves is kept by choice.",
        )
    if not listed:
        raise ConfigError(
            KEPT_RESOURCES_PATH,
            "is stated with no `branch_model.resource_left`, so nothing prints a line for it "
            "to be read against (§ 10).",
        )
    for index, entry in enumerate(kept):
        at = f"{KEPT_RESOURCES_PATH}[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                at,
                f"is {type(entry).__name__} and § 10 states each entry as a block of "
                f"{', '.join(f'`{k}`' for k in KEPT_RESOURCE_KEYS)}.",
            )
        for key in entry:
            if key not in KEPT_RESOURCE_KEYS:
                raise ConfigError(
                    f"{at}.{key}",
                    "is not a key of a kept resource. § 10 states "
                    f"{', '.join(f'`{k}`' for k in KEPT_RESOURCE_KEYS)}.",
                )
        for key in KEPT_RESOURCE_KEYS:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{at}.{key}",
                    f"is {value!r} and § 10 states a non-empty string: what is kept, and the "
                    "reason the release gives for keeping it.",
                )
        try:
            re.compile(str(entry["matches"]))
        except re.error as error:
            raise ConfigError(
                f"{at}.matches",
                f"is {entry['matches']!r}, which is no regular expression ({error}). One that "
                "matches nothing would let the release remove what it was written to keep (§ 10).",
            ) from None


def _branch_rules(data: Block, facts: Facts) -> None:
    """§ 6's branch rules, entry by entry."""
    rules = _get(data, BRANCH_RULES_PATH)
    if rules is not None and not isinstance(rules, list):
        raise ConfigError(
            BRANCH_RULES_PATH,
            f"is {type(rules).__name__} and § 6 states a list of rules. `[]` is the "
            "empty form -- no branch is ruled, and every commit is today's.",
        )
    for index, rule in enumerate(rules or []):
        at = f"{BRANCH_RULES_PATH}[{index}]"
        if not isinstance(rule, dict):
            raise ConfigError(
                at,
                f"is {type(rule).__name__} and § 6 states each rule as a block of "
                f"{', '.join(f'`{k}`' for k in BRANCH_RULE_KEYS)}.",
            )
        # ⛔ An unknown key is refused: a misspelt `otherwise` would otherwise
        # read as absent and leave the rule deciding nothing a reader can see.
        for key in rule:
            if key not in BRANCH_RULE_KEYS:
                raise ConfigError(
                    f"{at}.{key}",
                    f"is not a key of a branch rule. § 6 states "
                    f"{', '.join(f'`{k}`' for k in BRANCH_RULE_KEYS)}.",
                )
        branches = rule.get("branches")
        if not isinstance(branches, list) or not branches:
            raise ConfigError(
                f"{at}.branches",
                f"is {branches!r} and § 6 states a non-empty list of branch globs. "
                "A rule naming no branch applies to none, which reads as a rule "
                "and holds nothing.",
            )
        for position, glob in enumerate(branches):
            if not isinstance(glob, str) or not glob.strip():
                raise ConfigError(
                    f"{at}.branches[{position}]",
                    f"is {glob!r} and a branch glob is a non-empty string (§ 6).",
                )
        pushes = vocabulary(facts, PUSH_PATH, "whether a branch rule's commits are pushed")
        if "push" in rule and rule["push"] not in pushes:
            raise ConfigError(
                f"{at}.push",
                f"is {rule['push']!r}; § 6 states {' | '.join(pushes)}. Absent, "
                "the commit is pushed as it is today.",
            )
        never = rule.get("push") == PUSH_NEVER
        # ⛔ Only `push: never` may state no paths: a rule there says *commit,
        # and publish nothing*, which narrows no path. Anywhere else a rule with
        # no paths would admit everything and read as a rule holding something.
        if never and "paths" not in rule:
            if "otherwise" in rule:
                raise ConfigError(
                    f"{at}.otherwise",
                    "is stated on a rule naming no `paths`, so there is no path it "
                    "could be otherwise of (§ 6).",
                )
            continue
        globs = rule.get("paths")
        if not isinstance(globs, list) or not globs:
            raise ConfigError(
                f"{at}.paths",
                f"is {globs!r} and § 6 states a non-empty list of path globs. ⛔ An "
                "empty list is not *admit nothing*: a rule admitting nothing is a "
                "branch closed to commits, which is stated by `otherwise: stop` "
                "over a glob, never by an empty value read either way. A branch "
                "that takes commits and publishes none is `push: never` with no "
                "`paths`.",
            )
        _held_to_the_class_globs(globs, at)
        published = vocabulary(facts, OTHERWISE_PATH, "what a branch rule does otherwise")
        if never and rule.get("otherwise") == OTHERWISE_KEEPS:
            raise ConfigError(
                f"{at}.otherwise",
                f"is `{OTHERWISE_KEEPS}` on a `push: {PUSH_NEVER}` rule, where every "
                "commit already stays local, so it splits nothing. State `leave_out` "
                "or `stop` for what the branch does not take (§ 6).",
            )
        if rule.get("otherwise") not in published:
            raise ConfigError(
                f"{at}.otherwise",
                f"is {rule.get('otherwise')!r}; § 6 states {' | '.join(published)}. "
                "⛔ No default: whether a commit stops or drops what the branch "
                "refuses is the project's decision, and either default would make "
                "it silently.",
            )


def _held_to_the_class_globs(globs: list[Value], at: str) -> None:
    """The glob forms § 30 refuses, for every class written in its grammar.

    ⛔ Called from § 30's classes and from § 4.2's classed writers rather than
    written twice: a form refused under one key and read under the other is one
    spelling with two meanings.
    """
    for position, glob in enumerate(globs):
        where = f"{at}.paths[{position}]"
        if not isinstance(glob, str) or not glob.strip():
            raise ConfigError(
                where, f"is {glob!r} and a glob is a non-empty string (§ 30)."
            )
        # ⛔ The glob that matches every path: `*` crosses a directory separator
        # here, so a class whose glob is a bare star narrows nothing. ⚠️ § 15's
        # `cases` carries the same refusal.
        if set(glob.strip()) <= set("*"):
            raise ConfigError(
                where,
                f"is {glob!r}, which matches every path this project has: `*` "
                "crosses a directory separator here (§ 30), so this class "
                "covers every change rather than narrowing anything.",
            )
        # ⛔ Refused rather than read: `*` already crosses a directory separator
        # here, so this form means nothing different.
        if CROSSING_GLOB in glob:
            raise ConfigError(
                where,
                f"is {glob!r}, and `{CROSSING_GLOB}` is refused: § 30 matches a "
                "glob against the repository-relative path with `*` already "
                "crossing a directory separator, so `docs/*` covers that subtree "
                "whole and this form states a rule nothing here performs.",
            )


def _held_to_a_status_list(statuses: list[Value], key: str, facts: Facts) -> None:
    """One list of § 4.2's statuses, each entry held to that section's shape.

    ⛔ **One statement for `statuses` and for every type's list under
    `statuses_by_type`**, so a type's workflow is held to exactly the rules the
    project-wide one is and the two cannot drift.
    """
    for index, status in enumerate(statuses):
        where = f"{key}[{index}]"
        if not isinstance(status, dict):
            raise ConfigError(where, "must be a mapping of name, role and writer.")
        classed = STATUS_WRITERS in status
        if classed:
            _held_to_a_status_writers(status, where, facts)
        for field in ("role",) if classed else ("role", "writer"):
            allowed = vocabulary(facts, field, f"a status {field}")
            if field not in status:
                raise ConfigError(f"{where}.{field}", "required (§ 4.2).")
            if status[field] not in allowed:
                raise ConfigError(
                    f"{where}.{field}",
                    f"is {status[field]!r}; the surface states "
                    f"{' | '.join(allowed)}.",
                )
        if "name" not in status:
            raise ConfigError(f"{where}.name", "required (§ 4.2).")


def _held_to_statuses_by_type(data: Block, facts: Facts) -> None:
    """`work_item.type.statuses_by_type`: a workflow per item type (§ 4.2).

    ⛔ **Keyed by `type.values` and refused under `carrier: none`**, for
    `template.by_type`'s reason: a key no type answers is a workflow no item is
    ever held to, and a project carrying no type has no item to pick a list by.
    ⛔ **A role is mapped at most once within one type's list**, refused here
    rather than met against an item, the port's own refusal answering only a
    configuration that did not come through this reader.
    """
    key = f"work_item.type.{STATUSES_BY_TYPE}"
    if not _has(data, key):
        return
    by_type = _get(data, key)
    if not isinstance(by_type, dict) or not by_type:
        raise ConfigError(
            key, "must be a mapping of a type to its list of statuses (§ 4.2)."
        )
    if _get(data, "work_item.type.carrier") == "none":
        raise ConfigError(
            key,
            "is stated beside `work_item.type.carrier: none`, so no item carries a "
            "type to pick a list by (§ 4.2). Delete it, or state the type's carrier.",
        )
    values = [as_text(value) for value in as_list(_get(data, "work_item.type.values") or [])]
    for kind, listed in by_type.items():
        where = f"{key}.{kind}"
        if kind not in values:
            raise ConfigError(
                where,
                f"names the type {kind!r}, which `work_item.type.values` does not "
                f"list ({', '.join(values) or 'none'}). § 4.2 keys a workflow by a "
                "type an item can carry.",
            )
        if not isinstance(listed, list):
            raise ConfigError(where, "must be a list of statuses, as `statuses` is.")
        _held_to_a_status_list(listed, where, facts)
        roles = [as_text(as_block(status).get("role")) for status in listed]
        for role in sorted({role for role in roles if roles.count(role) > 1}):
            raise ConfigError(
                where,
                f"maps the `{role}` role to more than one status. § 4.2 maps a role "
                "to at most one, so the move to it would be undefined.",
            )


def _held_to_a_blocker_bar(data: Block, entry: Block, where: str, facts: Facts) -> None:
    """A `no_open_blockers` entry's `clears_at`: a § 4.2 role every status list maps (§ 5).

    ⛔ **Refused where it is written rather than met against a blocker**: a bar
    naming a role a status list does not map is one no blocker held to that
    list can ever reach, so every dependent would wait for ever. Every list is
    read -- `statuses` and each of `statuses_by_type` -- because a blocker's
    standing is read off its own type's list (§ 4.2).
    """
    at = f"{where}.{CLEARS_AT_KEY}"
    if entry.get("check") != BLOCKERS_CHECK:
        raise ConfigError(
            at,
            f"is stated on `{entry.get('check')}`, and only a `{BLOCKERS_CHECK}` entry "
            "states the status a blocker clears at (§ 5).",
        )
    bar = entry[CLEARS_AT_KEY]
    roles = vocabulary(facts, "role", "the status a blocker clears at")
    if not isinstance(bar, str) or bar not in roles:
        raise ConfigError(at, f"is {bar!r}; the surface states {' | '.join(roles)}.")
    lists: list[tuple[str, Value]] = [("statuses", _absent_as(_get(data, "statuses"), []))]
    by_type = _get(data, f"work_item.type.{STATUSES_BY_TYPE}")
    if isinstance(by_type, dict):
        lists.extend(
            (f"work_item.type.{STATUSES_BY_TYPE}.{kind}", listed)
            for kind, listed in by_type.items()
        )
    for named, listed in lists:
        if bar not in {as_text(status.get("role")) for status in as_blocks(listed)}:
            raise ConfigError(
                at,
                f"is {bar!r}, which no status in `{named}` maps (§ 5). A blocker held to "
                "that list could never reach the bar, so every item it blocks would wait "
                "for ever; map the role there, or name one every list maps.",
            )


def _one_blocker_bar(readiness: Value) -> None:
    """At most one bar across `no_open_blockers` entries, unset reading as terminal (§ 5)."""
    bars = {
        index: as_text(entry.get(CLEARS_AT_KEY)) or TERMINAL_ROLE
        for index, entry in enumerate(as_list(readiness))
        if isinstance(entry, dict) and entry.get("check") == BLOCKERS_CHECK
    }
    if len(set(bars.values())) > 1:
        raise ConfigError(
            "readiness",
            "states more than one bar a blocker clears at ("
            + ", ".join(f"readiness[{index}]: `{bar}`" for index, bar in bars.items())
            + "). § 5 reads one bar, so a listing and a start never disagree about the same "
            "item; state one `clears_at`, or drop the second entry.",
        )


def _held_to_a_status_writers(status: Block, where: str, facts: Facts) -> None:
    """§ 4.2's classed form: several writers of one status, a class each."""
    at = f"{where}.{STATUS_WRITERS}"
    if "writer" in status:
        raise ConfigError(
            at,
            "is written beside `writer`. § 4.2 states a status's writer in one of "
            "two forms, and a status carrying both names two answers to who may "
            "make the same move.",
        )
    entries = status[STATUS_WRITERS]
    if not isinstance(entries, list) or len(entries) < 2:
        raise ConfigError(
            at,
            f"is {entries!r}; § 4.2 takes two or more writers with a class each. A "
            "status with one writer states `writer`.",
        )
    allowed = [w for w in vocabulary(facts, "writer", "a status writer") if w != "never"]
    seen: set[str] = set()
    claimed: dict[str, str] = {}
    remainder: str | None = None
    emptied: str | None = None
    for index, entry in enumerate(entries):
        each = f"{at}[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(each, "must be a mapping of a writer and its class (§ 4.2).")
        for key in entry:
            if key not in ("writer", "paths", CLASS_REST, CLASS_EMPTY):
                raise ConfigError(
                    f"{each}.{key}",
                    "is not a key of a classed writer; § 4.2 states `writer` and "
                    f"one of `paths`, `{CLASS_REST}` and `{CLASS_EMPTY}`. A key "
                    "nothing reads is a narrowing nothing performs.",
                )
        writer = entry.get("writer")
        if not isinstance(writer, str) or writer not in allowed:
            raise ConfigError(
                f"{each}.writer",
                f"is {writer!r}; a classed writer is one of {' | '.join(allowed)}. "
                "`never` is the absence of a writer, so it holds no class (§ 4.2).",
            )
        if writer in seen:
            raise ConfigError(
                f"{each}.writer",
                f"is {writer!r}, which another entry already states. One writer "
                "has one class, and its globs belong in one list (§ 4.2).",
            )
        seen.add(writer)
        stated = [key for key in ("paths", CLASS_REST, CLASS_EMPTY) if key in entry]
        if len(stated) != 1:
            named = " and ".join(f"`{key}`" for key in stated) or "none"
            raise ConfigError(
                each,
                f"states {named} of `paths`, `{CLASS_REST}` and `{CLASS_EMPTY}`; "
                "§ 4.2 takes exactly one, the class being what separates this "
                "writer from the others.",
            )
        for flag, held_by in ((CLASS_REST, remainder), (CLASS_EMPTY, emptied)):
            if flag not in entry:
                continue
            if entry[flag] is not True:
                raise ConfigError(
                    f"{each}.{flag}",
                    f"is {entry[flag]!r}; it takes `true` and is otherwise "
                    "left out (§ 4.2).",
                )
            if held_by is not None:
                raise ConfigError(
                    f"{each}.{flag}",
                    f"is stated by {held_by!r} already. Two entries stating "
                    f"`{flag}` are one class with two writers (§ 4.2).",
                )
        if CLASS_REST in entry:
            remainder = writer
            continue
        if CLASS_EMPTY in entry:
            if writer in CHANGE_WRITERS:
                raise ConfigError(
                    f"{each}.writer",
                    f"is {writer!r} on the `{CLASS_EMPTY}` class. That writer acts on "
                    "a change, and an item answered with no change has none, so it "
                    "would never make the move (§ 4 → An item answered with no change).",
                )
            emptied = writer
            continue
        globs = entry["paths"]
        if not isinstance(globs, list) or not globs:
            raise ConfigError(
                f"{each}.paths",
                f"is {globs!r}; § 4.2 takes a non-empty list of § 30's globs.",
            )
        _held_to_the_class_globs(globs, each)
        for position, glob in enumerate(as_texts(globs)):
            if claimed.get(glob, writer) != writer:
                raise ConfigError(
                    f"{each}.paths[{position}]",
                    f"is {glob!r}, which {claimed[glob]!r} states too. The classes "
                    "are disjoint (§ 4.2), and an item under this glob would be "
                    "in two.",
                )
            claimed[glob] = writer


def _a_named_call(entry: Value, where: str) -> None:
    """One `command`, with `args_match` where the command alone does not decide (§ 10)."""
    if not isinstance(entry, dict):
        raise ConfigError(
            where,
            f"is {entry!r}; § 10 states each as a block carrying `command`, and `args_match` "
            "where the command alone does not decide.",
        )
    unknown = sorted(str(key) for key in set(entry) - {"command", "args_match"})
    if unknown:
        raise ConfigError(
            where,
            f"carries {', '.join(unknown)}; § 10 states `command` and `args_match` and no "
            "other key. A misspelled pattern narrows nothing.",
        )
    command = entry.get("command")
    if not isinstance(command, str) or len(command.split()) != 1:
        raise ConfigError(
            f"{where}.command",
            f"is {command!r}; it is the one word standing in a command position, its "
            "arguments being `args_match`'s (§ 10). Anything else matches no call.",
        )
    if "args_match" in entry:
        pattern = entry["args_match"]
        if not isinstance(pattern, str) or not pattern.strip():
            raise ConfigError(
                f"{where}.args_match",
                f"is {pattern!r}; it is the pattern the arguments carry, and absent where the "
                "command alone decides (§ 10). Blank, it matches every call of that command.",
            )
        try:
            re.compile(pattern)
        except re.error as error:
            raise ConfigError(
                f"{where}.args_match",
                f"does not compile as a pattern -- {error}. ⛔ It would match no call (§ 10).",
            ) from None


ADDENDUM = "work_item.template.sections.addendum"
DATE_SLOT = "{date}"


def _validate_addendum_heading(data: Block) -> None:
    """§ 4.4's `sections.addendum`: the dated heading § 3's `append` writes.

    Whether it must be stated is the surface's `required_when` marker; what it
    has to *be* is here. ⛔ `{date}` exactly once: a heading with no slot writes
    an undated section, and one with two writes a date nobody can tell apart.
    """
    heading = _get(data, ADDENDUM)
    if heading is None:
        return
    if not isinstance(heading, str) or not heading.strip():
        raise ConfigError(
            ADDENDUM,
            f"is {heading!r}, and § 4.4 states it as the heading text a confirmed "
            "duplicate's dated section is written under.",
        )
    if heading.count(DATE_SLOT) != 1:
        raise ConfigError(
            ADDENDUM,
            f"is {heading!r}, which carries `{DATE_SLOT}` {heading.count(DATE_SLOT)} "
            "times. § 4.4 states it once, where the filing's date is written, so the "
            "section § 3's `append` adds is dated and its date reads one way.",
        )


DECLARED = "work_item.template.declared"


def _validate_declared_sections(data: Block, facts: Facts) -> None:
    """§ 4.4's `declared`: the sections a project requires beyond the procedure's.

    ⛔ The keys an entry may carry, the procedure's own section names and the
    `source` alternation are each read off the surface rather than listed here,
    which is the division § 20's walk above already keeps.
    """
    declared = _absent_as(_get(data, DECLARED), [])
    if not isinstance(declared, list):
        raise ConfigError(
            DECLARED,
            f"is {type(declared).__name__}, and § 4.4 states it as the sections a project "
            "requires beyond the procedure's -- a list of entries, or `[]` where it "
            "requires none.",
        )
    # ⛔ Nothing declared is answered before the fence is asked for: a tree whose
    # branch predates the key carries a surface with no fence, and `surface_for`
    # reads that surface, so refusing there would make every such tree's
    # configuration unreadable the moment the installed reader moved on.
    if not declared:
        return
    prefix = f"{DECLARED}."
    entry_keys = {path[len(prefix):] for path in facts["declared"] if path.startswith(prefix)}
    if not entry_keys:
        raise ConfigError(
            DECLARED,
            "the surface declares no key under this one, so an entry could be held to "
            "nothing. § 4.4 states the entry's keys in a fence of its own, and a surface "
            "that has lost it is refused rather than read as permitting anything.",
        )
    sources = vocabulary(facts, f"{DECLARED}.source", "where a declared section comes from")
    mapped = "work_item.template.sections."
    procedure = {path[len(mapped):] for path in facts["declared"] if path.startswith(mapped)}
    # ⛔ A heading `sections` already maps is one a body states for a procedure
    # section, so a declared entry under it would be a second reading of it.
    taken = {
        str(heading).strip().casefold(): f"work_item.template.sections.{name}"
        for name, heading in as_block(_get(data, "work_item.template.sections")).items()
        if isinstance(heading, str) and heading.strip()
    }
    names: dict[str, int] = {}
    for index, entry in enumerate(declared):
        where = f"{DECLARED}[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating the section's `name`, the "
                "`heading` a body carries, what `fills` it, its `source` and whether it is "
                "`required` (§ 4.4).",
            )
        for stated_key in entry:
            if stated_key not in entry_keys:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 4.4 does not declare on a section, so it is a fact about "
                    "the section that nothing reads. The keys it declares are: "
                    f"{', '.join(sorted(entry_keys))}.",
                )
        for key, what in (
            ("name", "the semantic name the project gives the section"),
            ("heading", "the heading a body states it under"),
            ("fills", "what the filing role writes under it"),
        ):
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{where}.{key}",
                    f"is {value!r}; § 4.4 states it as {what}, written on every entry. "
                    "Written blank it reads as a key somebody set while stating nothing.",
                )
        if "source" not in entry:
            raise ConfigError(
                f"{where}.source",
                "required (§ 4.4). It says whether the content is the request's or was read "
                "off the code, and only the second owes the files it read.",
            )
        if entry["source"] not in sources:
            raise ConfigError(
                f"{where}.source",
                f"is {entry['source']!r}; the surface states {' | '.join(sources)} (§ 4.4).",
            )
        # ⛔ A boolean and nothing else: `"no"` is a non-empty string, and a
        # string read for its truth would make every such section required.
        if not isinstance(entry.get("required"), bool):
            raise ConfigError(
                f"{where}.required",
                f"is {entry.get('required')!r}; § 4.4 states it as true or false, written "
                "on every entry. Read for its truth, a word would require a section its "
                "author meant to leave optional.",
            )
        name = as_text(entry["name"]).strip()
        if name in procedure:
            raise ConfigError(
                f"{where}.name",
                f"is {name!r}, which the procedure already names (§ 4.4). `sections` maps "
                "its heading, so a declared entry would be a second statement of it.",
            )
        if name in names:
            raise ConfigError(
                f"{where}.name",
                f"is {name!r}, which {DECLARED}[{names[name]}] already states (§ 4.4).",
            )
        names[name] = index
        folded = as_text(entry["heading"]).strip().casefold()
        if folded in taken:
            raise ConfigError(
                f"{where}.heading",
                f"is {entry['heading']!r}, which {taken[folded]} already states (§ 4.4). "
                "A body is read by the heading's text, so two sections under it leave a "
                "reader choosing between two statements of what it is for.",
            )
        taken[folded] = f"{DECLARED}[{index}].heading"


def _members(value: Value) -> list[Value]:
    """What iterating a stated value reads, in order: a list's items, a mapping's
    keys, a string's characters -- and the TypeError iterating anything else raises."""
    if isinstance(value, list):
        return list(value)
    if isinstance(value, (dict, str)):
        return list(value)
    raise TypeError(f"'{type(value).__name__}' object is not iterable")


def _contains(container: Value, member: str) -> bool:
    """`member in container` for a stated value, raising where `in` would."""
    if isinstance(container, (str, list, dict)):
        return member in container
    raise TypeError(f"argument of type '{type(container).__name__}' is not iterable")


def _whole(value: Value) -> int:
    """`value` where it is an integer, else zero -- for a read past validation."""
    return value if isinstance(value, int) else 0


ORDER_BETWEEN = "ordering.record.order"
ORDER_SEQUENCE = "ordering.record.sequence"


def _ordering_between_groupings(data: Block) -> None:
    """§ 40's order between groupings, refused where nothing could read it.

    ⛔ **Under `carrier: grouping` and nowhere else.** A row table orders its own
    places and `none` keeps no record, so either key under those is an order no
    pass reads -- refused rather than ignored, since a project that wrote one
    believes its groupings are ordered.

    ⛔ **A sequence is a list of distinct, non-empty grouping values.** A value
    named twice gives one grouping two places, and an empty one names nothing a
    tracker could hold.
    """
    carrier = _get(data, "ordering.record.carrier")
    order = _get(data, ORDER_BETWEEN)
    sequence = _get(data, ORDER_SEQUENCE)
    if carrier != "grouping":
        for key, stated in ((ORDER_BETWEEN, order not in (None, "none")),
                            (ORDER_SEQUENCE, sequence is not None)):
            if stated:
                raise ConfigError(
                    key,
                    f"is stated under `ordering.record.carrier: {carrier}`. An order "
                    "between groupings is read only where the record is a grouping: "
                    "a row table orders its own places, and `none` keeps no record "
                    "(§ 40).",
                )
        return
    if sequence is None:
        return
    if not isinstance(sequence, list):
        raise ConfigError(
            ORDER_SEQUENCE,
            f"is {sequence!r}, and a sequence is a list of grouping values, earliest "
            "first (§ 40).",
        )
    seen: set[str] = set()
    for index, value in enumerate(sequence):
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{ORDER_SEQUENCE}[{index}]",
                f"is {value!r}, and each entry is a grouping's own value as the "
                "tracker holds it (§ 40).",
            )
        if value.strip() in seen:
            raise ConfigError(
                f"{ORDER_SEQUENCE}[{index}]",
                f"names {value!r} a second time, which would give one grouping two "
                "places in the order (§ 40).",
            )
        seen.add(value.strip())
    if order != "stated":
        raise ConfigError(
            ORDER_SEQUENCE,
            f"is stated while `{ORDER_BETWEEN}` is {order or 'none'!r}, so nothing "
            "reads it. Write `order: stated`, or delete the sequence (§ 40).",
        )


ITEM_AUDIENCE = "language.artifacts.work_item"
ITEM_AUDIENCE_KEYS = ("language", "register", "audience", "exempt")


def item_section_headings(data: Block) -> dict[str, str]:
    """Each section name an item's body can carry, mapped to its heading.

    The procedure's own names where `work_item.template.sections` maps one to a
    heading, and every declared entry's `name`. ⛔ The one mapping § 8's
    `exempt` resolves through, for the reader that refuses a name and for the
    consumer that reads a body against the names that pass.
    """
    headings: dict[str, str] = {}
    for name, heading in as_block(_get(data, "work_item.template.sections")).items():
        if isinstance(heading, str) and heading.strip():
            headings[str(name)] = heading.strip()
    for entry in as_blocks(_get(data, DECLARED)):
        named = entry.get("name")
        if isinstance(named, str):
            headings[named.strip()] = str(entry.get("heading") or "").strip()
    return headings


def _validate_item_audience(data: Block) -> None:
    """§ 8's `work_item` triple: who an item's governed sections are written for."""
    triple = _get(data, ITEM_AUDIENCE)
    if triple is None:
        return
    if not isinstance(triple, dict):
        raise ConfigError(
            ITEM_AUDIENCE,
            f"is {type(triple).__name__}; § 8 states it as a triple -- `language`, "
            "`register` and `audience` -- with the `exempt` sections beside them.",
        )
    for stated_key in triple:
        if stated_key not in ITEM_AUDIENCE_KEYS:
            raise ConfigError(
                f"{ITEM_AUDIENCE}.{stated_key}",
                "is a key § 8 does not state on an item's triple, so nothing reads it. "
                f"The keys it states are: {', '.join(ITEM_AUDIENCE_KEYS)}.",
            )
    for key in ("language", "register", "audience"):
        value = triple.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"{ITEM_AUDIENCE}.{key}",
                f"is {value!r}; § 8 writes it on every triple, this one included.",
            )
    written_in = _get(data, "language.work_item")
    if triple["language"] != written_in:
        raise ConfigError(
            f"{ITEM_AUDIENCE}.language",
            f"is {triple['language']!r} while `language.work_item` is {written_in!r} (§ 8). "
            "An item is written in one language, so two statements of it leave the filing "
            "role choosing which one to write in.",
        )
    exempt = _absent_as(triple.get("exempt"), [])
    if not isinstance(exempt, list):
        raise ConfigError(
            f"{ITEM_AUDIENCE}.exempt",
            f"is {type(exempt).__name__}; § 8 states it as a list of section names, or "
            "`[]` where the triple governs every section.",
        )
    headings = item_section_headings(data)
    seen: set[str] = set()
    for index, name in enumerate(exempt):
        where = f"{ITEM_AUDIENCE}.exempt[{index}]"
        if not isinstance(name, str) or not headings.get(name.strip()):
            known = ", ".join(sorted(n for n, h in headings.items() if h)) or "none"
            raise ConfigError(
                where,
                f"is {name!r}, which names no section with a heading (§ 8): an exemption "
                "that resolves to no heading governs nothing. The names that resolve "
                f"here are: {known}.",
            )
        if name.strip() in seen:
            raise ConfigError(where, f"is {name!r}, which this list already names (§ 8).")
        seen.add(name.strip())


def validate(data: Block, facts: Facts, workflows: set[str]) -> None:
    # ⛔ Walked rather than looked up by path, because a retired key may sit
    # inside a list: `_get` descends a dict and returns the default the moment it
    # meets one, so `done.run` read that way is a refusal that never fires on the
    # only shape a project can write it in -- silently, and green.
    retired = {path for path, _ in RETIRED}
    for _key, at in _every_key(data):
        path = INDEX.sub("", at)
        if path in retired:
            where = next(reason for name, reason in RETIRED if name == path)
            raise ConfigError(at, f"is retired -- {where}.")

    # A key the surface marked procedure, wherever a configuration put it. The
    # section the clause sits under is what the refusal cites, so the rule's own
    # statement is what a reader is sent to rather than a gloss written here.
    marked = facts.get("procedure") or {}
    if marked:
        for key, path in _every_key(data):
            heading = marked.get(key)
            if heading:
                raise ConfigError(
                    path,
                    f"is procedure, not configuration -- the rule it would turn off is "
                    f"stated under § {heading}, and no key on the surface turns it off. "
                    "Delete the key.",
                )

    # § 28's list, read before the two requiredness loops below for the reason
    # `_private` states: a listed key is stated, and the enforcement moves to
    # the layer, where a key the private file omits is refused by name.
    supplied = _private(data, facts)

    for path, section in sorted(facts["required"].items()):
        where = f"marked `# required` under § {section}"
        if path in supplied:
            continue
        if not _has(data, path):
            raise ConfigError(path, f"required -- {where}.")
        # Present and empty is not present. YAML reads a key with nothing after
        # it as null, which satisfied a presence test and then arrived in a
        # path join as None -- a traceback naming no key, out of the one module
        # whose whole promise is naming the key.
        if _get(data, path) is None:
            raise ConfigError(path, f"is empty -- {where}.")

    # The same question asked where the surface states a condition for it. ⛔ A
    # configuration that does not meet the condition is not merely unchecked
    # here: the key is meaningless under any other value, so its absence is
    # correct and its presence is somebody else's business (§ 3's blocks are the
    # case this is for -- `board` addresses a Trello board and nothing else).
    for (path, on, wanted), section in sorted(facts["required_when"].items()):
        if _get(data, on) != wanted or path in supplied:
            continue
        where = f"marked `# required_when: {on} = {wanted}` under § {section}"
        if not _has(data, path):
            raise ConfigError(
                path, f"required where `{on}` is `{wanted}` -- {where}."
            )
        if _get(data, path) is None:
            raise ConfigError(path, f"is empty -- {where}.")

    for path, allowed in sorted(facts["enums"].items()):
        if path in CONTEXTUAL or not _has(data, path):
            continue
        value = _get(data, path)
        # An alternation constrains a value that is stated; it says nothing
        # about one that is absent. Several keys are null under a condition the
        # surface states beside them -- `work_in_shared_checkout` under
        # `in_place` is the case that found this -- and whether a key may be
        # absent at all is `REQUIRED`'s question, answered above.
        if value is None:
            continue
        if value not in allowed:
            raise ConfigError(
                path, f"is {value!r}; the surface allows {' | '.join(allowed)}."
            )

    for facet in sorted(facts["absent_reason"]):
        if _get(data, f"{facet}.carrier") == "none" and not _get(
            data, f"{facet}.absent_reason"
        ):
            raise ConfigError(
                f"{facet}.absent_reason",
                "required when the carrier is `none`. A deliberately absent "
                "facet states its reason; an unset one is a misconfiguration, "
                "and the two read identically without it.",
            )

    # § 11. Three facts are in hand by the time this runs -- the branch model,
    # the store's path and whether it is committed -- so the section's in-tree
    # rule is decidable rather than advisory, and refusing it here is the
    # standard that section sets for itself when it declines to state a
    # threshold nothing could enforce.
    if _get(data, "context.artifacts.carrier") == "file":
        directory = _get(data, "context.artifacts.dir")
        committed = _get(data, "context.artifacts.committed")
        if not isinstance(committed, bool):
            raise ConfigError(
                "context.artifacts.committed",
                f"is {committed!r}; it takes true or false (§ 11). It is the "
                "key the in-tree rule hinges on, so a value that merely reads "
                "as truthy would resolve to the permissive arm.",
            )
        # Absent, the store is the default under the clone's common git
        # directory (`save_store`), which no commit can carry.
        if not directory:
            if committed:
                raise ConfigError(
                    "context.artifacts.committed",
                    "is true while `context.artifacts.dir` is not stated. The "
                    "default store is under the clone's common git directory, "
                    "which no commit carries: state an in-tree directory to "
                    "commit the store, or set `committed` to false (§ 11).",
                )
            directory = None
        # In-tree is a path read relative to the skills root, per § 11: one
        # that is absolute, or begins with a variable the shell expands, is
        # somewhere a tree's teardown cannot reach.
        in_tree = directory is not None and not str(directory).startswith(("/", "$", "~"))
        if in_tree and not committed and _get(data, "branch_model.kind") == "worktree":
            raise ConfigError(
                "context.artifacts.dir",
                f"is {directory!r}, inside the tree, while `committed` is false "
                "and `branch_model.kind` is `worktree`. The teardown takes "
                "everything git does not have, so the plan for the work would "
                "go with the tree it was planning: commit the store, or put it "
                "outside every tree (§ 11).",
            )

    # §§ 4.1 and 4.4. The two keys that are functions of the type, held to its
    # domain. Both are conditional on `type.values` being stated, which is why
    # neither is a `# required` marker: that marker answers "must this key be
    # written at all" and states it does not carry a condition.
    #
    # ⚠️ Only where the type is actually carried. A project whose `type.carrier`
    # is `none` has no domain for either map to be total over, and `values` is
    # then absent legitimately -- so a rule applied unconditionally here would
    # refuse every configuration that deliberately carries no type, which is this
    # repository's own.
    type_values = _get(data, "work_item.type.values")
    if _get(data, "work_item.type.carrier") not in (None, "none") and type_values:
        known = _members(type_values)
        # ⛔ The map is read whole rather than through a dotted path per value: a
        # type whose name carries a dot would have the path descend into a
        # nesting that is not there and read as a prefix nobody wrote, which is a
        # refusal against a configuration that is correct.
        prefixes = as_block(_get(data, "work_item.type_branch_prefix"))
        for value in known:
            if not (isinstance(value, str) and prefixes.get(value)):
                raise ConfigError(
                    f"work_item.type_branch_prefix.{value}",
                    f"is missing, while `work_item.type.values` carries "
                    f"{value!r}. The prefix is a function of the type and a "
                    "function is total over its domain (§ 4.1): an item of this "
                    "type is one no role can cut a branch for, and the gap "
                    "surfaces once the branch is already named.",
                )
        by_type = _get(data, "work_item.template.by_type") or {}
        for keyed in _members(by_type):
            if keyed not in known:
                raise ConfigError(
                    f"work_item.template.by_type.{keyed}",
                    f"keys a template to {keyed!r}, which is not one of "
                    f"`work_item.type.values` ({', '.join(map(str, known))}). "
                    "A template keyed to a type the project cannot assign is a "
                    "template nothing selects, and the filing role's "
                    "type-versus-template cross-check would hold a body against "
                    "a file no item can legitimately have used (§ 4.4).",
                )

    # § 4.6. The one facet another facet's check reads, so what a stated carrier
    # owes is what `queue_position` cannot run without. Whether the carrier is
    # written at all is the surface's `# required` marker; these are held here for
    # the reason § 4.5's `field` is -- the role that meets the gap is a gate
    # refusing an item, which is the one role that may not ask for anything.
    #
    # ⚠️ `None` is in the guard below and is not dead: the suite resolves a copy of
    # the surface with this carrier's `# required` marker stripped, to assert that
    # no rule here answers whether the key is written. Under that surface a
    # configuration carrying no carrier reaches this block, and every rule in it
    # has to stay silent for one.
    priority = _get(data, "work_item.priority.carrier")
    if priority not in (None, "none"):
        values = _get(data, "work_item.priority.values")
        # ⛔ Held to being a list, and the direction that matters is the shape
        # rather than the length: one value is a legitimate axis -- a project
        # may label its top tier alone -- while a single value written bare
        # reads as a sequence of characters, and the comparison § 5's check
        # performs would then rank two items letter by letter.
        if not isinstance(values, list) or not values:
            raise ConfigError(
                "work_item.priority.values",
                f"is {values!r}; § 4.6 states it as the values the axis holds, "
                "ordered most important first and written as a list even where "
                "there is one. It is the whole of what makes two items "
                "comparable, so a carrier stating none leaves `queue_position` "
                "(§ 5) with nothing to compare.",
            )
        for index, value in enumerate(values):
            if value is None or (isinstance(value, str) and not value.strip()):
                raise ConfigError(
                    f"work_item.priority.values[{index}]",
                    f"is {value!r}, which names no tier (§ 4.6). An entry naming "
                    "nothing still takes a rank in the order while matching no "
                    "item, so every tier below it is compared against one the "
                    "tracker cannot hold.",
                )
        if len(set(map(str, values))) != len(values):
            raise ConfigError(
                "work_item.priority.values",
                f"repeats a value in {values!r}, and § 4.6 reads the list itself "
                "as the order: a tier written twice holds two ranks at once, so "
                "the comparison between those two ranks has no answer.",
            )
        if priority == "label" and not _get(data, "work_item.priority.label_prefix"):
            raise ConfigError(
                "work_item.priority.label_prefix",
                "required when the carrier is `label`: the prefix is what keeps "
                "this axis apart from every other label on an item (§ 4.6), and "
                "without it a reader matching a bare value picks up whatever "
                "else the project happens to label with that word.",
            )
        if priority == "field" and not _get(data, "work_item.priority.field"):
            raise ConfigError(
                "work_item.priority.field",
                "required when the carrier is `field`: there is nowhere to read "
                "the tier from, which is § 4.5's rule for the same carrier on "
                "the date.",
            )
        # ⛔ Who writes it, out of § 4.2's vocabulary and never a second one: the
        # alternation is read from the surface at the path that states it, so a
        # value added there is accepted here with no edit, and a facet that
        # carried its own narrower copy would be free to disagree with it.
        writers = vocabulary(facts, "writer", "a priority writer")
        writer = _get(data, "work_item.priority.writer")
        if writer is None:
            raise ConfigError(
                "work_item.priority.writer",
                "required where a priority is carried: § 4.6 states who writes "
                f"it out of § 4.2's vocabulary ({' | '.join(writers)}). A tier "
                "with no stated writer reads as one any role may set, which is "
                "the derivation § 4.6 forbids.",
            )
        if writer not in writers:
            raise ConfigError(
                "work_item.priority.writer",
                f"is {writer!r}; § 4.6 takes § 4.2's writers "
                f"({' | '.join(writers)}).",
            )
    # ⛔ And the check that reads the facet, refused where the facet is absent
    # rather than left to report itself unanswered on every item forever. ⚠️ The
    # reason quoted is the **project's own**: `absent_reason` says why it carries
    # no tier, and that is the sentence whoever configured this gate has to read.
    # A message of this reader's own would be a second answer to a question the
    # configuration already answers, one facet over.
    #
    # ⚠️ `none` is the whole of the absent case reachable here, and that is the
    # surface's doing rather than an assumption: the `# required` marker above
    # refuses a missing or empty carrier, and the `# absent_reason` loop above
    # refuses `none` with no reason -- so a branch for either would be a branch
    # no configuration can reach and no plant could redden.
    gate = _get(data, "readiness")
    if priority == "none" and isinstance(gate, list) and any(
        isinstance(entry, dict) and entry.get("check") == "queue_position"
        for entry in gate
    ):
        stated = " ".join(str(_get(data, "work_item.priority.absent_reason")).split())
        raise ConfigError(
            "work_item.priority.carrier",
            "is `none` while `readiness` configures `queue_position`, which reads "
            "this facet and nothing else (§ 5). The check would be comparing this "
            "item against work it has no way to rank, and the facet's own stated "
            f"reason for carrying no tier is: {stated!r}. Carry the facet, or drop "
            "the check.",
        )

    # § 27's axis discriminators, each required under one reading of `key` and
    # meaningless under the others -- § 4.6's pair of rules for the same two key
    # names reaching a different fact, and rules here rather than markers for the
    # reason `MARKED_REQUIRED_WHEN` states: a marked condition obliges an example
    # to meet it, and these two readings are the ones no example ships under.
    people_key = _get(data, f"{PEOPLE_KEY}.key")
    if people_key == "label" and not _get(data, f"{PEOPLE_KEY}.label_prefix"):
        raise ConfigError(
            f"{PEOPLE_KEY}.label_prefix",
            "required when `key` is `label`: the prefix is what keeps the person "
            "apart from every other label on an item (§ 27, § 4.6), and without it "
            "a reader matching a bare value picks up whatever else the project "
            "happens to label with that word -- which here resolves a role to the "
            "wrong person rather than to no person.",
        )
    if people_key == "field" and not _get(data, f"{PEOPLE_KEY}.field"):
        raise ConfigError(
            f"{PEOPLE_KEY}.field",
            "required when `key` is `field`: there is nowhere to read the person "
            "from, which is § 4.6's rule for the same carrier on the tier (§ 27).",
        )

    # § 27's pair of rules about the same gate, and the first is the sibling
    # above with the facet changed: a check that reads the role-to-person map is
    # refused where the project carries none, rather than left to report itself
    # unanswered on every item forever. ⚠️ The reason quoted is the project's own,
    # for the reason § 4.6's refusal quotes it -- a message of this reader's own
    # would be a second answer to a question the configuration already answers.
    #
    # ⚠️ The direction is `queue_position`'s and **not** § 4.7's: a project may
    # carry the map and configure no check, the map having readers besides the
    # gate, so there is no inverse refusal here and § 27 states why.
    entries = [
        (index, entry)
        for index, entry in enumerate(gate if isinstance(gate, list) else [])
        if isinstance(entry, dict) and entry.get("check") == ASSIGNEE_CHECK
    ]
    if entries and _get(data, f"{PEOPLE_KEY}.carrier") == "none":
        stated = " ".join(str(_get(data, f"{PEOPLE_KEY}.absent_reason")).split())
        raise ConfigError(
            f"{PEOPLE_KEY}.carrier",
            f"is `none` while `readiness` configures `{ASSIGNEE_CHECK}`, which "
            "reads § 27's map and nothing else (§ 5). The check would be asking "
            "who holds a role with nowhere to look one up -- and the one answer "
            "available to it then is whoever is running the gate, which § 27 "
            "refuses outright. The facet's own stated reason for carrying no map "
            f"is: {stated!r}. Carry the facet, or drop the check.",
        )
    # ⛔ And the role the check compares against, carried by the entry because
    # the surface publishes none of the map's keys (§ 27): which roles a project
    # distinguishes is how that project is organised. A check with no role has no
    # question, and the only answer available to a role-less check is the running
    # user -- so this is refused where the configuration is read rather than
    # meeting a gate that has already admitted the item.
    for index, assigned in entries:
        role = assigned.get("role")
        if role is None or (isinstance(role, str) and not role.strip()):
            raise ConfigError(
                f"readiness[{index}].role",
                f"required on `{ASSIGNEE_CHECK}`: § 27's map is keyed by role and "
                "this surface publishes none of those keys, so the entry names the "
                "role the item's person is compared against. An entry naming none "
                "leaves the check with no question, and the resolution it would "
                "fall back to is the one § 27 forbids.",
            )

    # § 30's classes, checked entry by entry. ⛔ Hand-written rather than marked,
    # for a mechanical reason rather than a preference: an entry's keys sit behind
    # a `- ` that `_walk_keys` cannot see, so the surface declares `paths` and
    # `kinds` and declares `name` nowhere -- and a marker on a key the walk misses
    # is a requirement enforced nowhere.
    classes = _get(data, EXEMPT_CLASSES_PATH)
    if classes is not None and not isinstance(classes, list):
        raise ConfigError(
            EXEMPT_CLASSES_PATH,
            f"is {type(classes).__name__} and § 30 states a list of classes. `[]` is "
            "the empty form -- a project stating that every change it makes goes "
            "through the loop.",
        )
    seen_names: set[str] = set()
    for index, entry in enumerate(classes or []):
        at = f"{EXEMPT_CLASSES_PATH}[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                at,
                f"is {type(entry).__name__} and § 30 states each class as a block "
                "carrying a name and at least one of `paths` and `kinds`.",
            )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(
                f"{at}.name",
                "required on every class: § 30 has the run report name the class an "
                "exempt change was committed under, and a class with no name leaves "
                "that report saying a change bypassed the loop without saying which "
                "stated decision let it.",
            )
        # ⛔ **Refused rather than stripped**, because the name is what a run
        # report prints: normalising it here would leave the configuration saying
        # one thing and the report another, which is this facet's own defect one
        # level down. Found by review -- the blankness test above already strips,
        # so `"prose"` and `"prose "` passed as two names and arrived in one
        # report as the same word twice.
        if name != name.strip():
            raise ConfigError(
                f"{at}.name",
                f"is {name!r}, which carries surrounding whitespace. ⛔ Not trimmed: "
                "the name is what a run report identifies the exemption by (§ 30), "
                "so a value this reader silently changed would be a report naming "
                "something the configuration does not say -- and two names "
                "differing only in a space read as one class in that report.",
            )
        if name in seen_names:
            raise ConfigError(
                f"{at}.name",
                f"is {name!r}, which another class already carries. ⛔ A name is what "
                "a run report identifies the exemption by (§ 30), so two classes "
                "under one name leave a reader unable to tell which decision was "
                "applied -- and the two may state different paths and different "
                "kinds.",
            )
        seen_names.add(name)
        globs, kinds = entry.get("paths"), entry.get("kinds")
        # ⛔ A class stating neither facet exempts every change this project will
        # ever make: `paths` is matched against every changed path and meets that
        # vacuously when there is nothing to match, and `kinds` is what would
        # otherwise narrow it.
        if globs is None and kinds is None:
            raise ConfigError(
                at,
                f"carries neither `paths` nor `kinds`. ⛔ A class with no facet "
                "matches every change this project makes, which is the whole loop "
                "switched off by a block that reads like a narrowing (§ 30).",
            )
        for key, value in (("paths", globs), ("kinds", kinds)):
            if value is None:
                continue
            if not isinstance(value, list) or not value:
                raise ConfigError(
                    f"{at}.{key}",
                    f"is {value!r} and § 30 states a non-empty list. ⛔ An empty one "
                    "is not the absent case: a facet a project does not state is "
                    "left out, while an empty list reads as a facet that constrains "
                    "nothing.",
                )
        _held_to_the_class_globs(as_list(globs), at)
        # ⛔ Asked only of a class that states `kinds`, and ⚠️ **the phrase is a
        # noun phrase** -- `vocabulary_list` supplies *would be unchecked* itself,
        # so the first form of this read "unchecked would be unchecked". Both found
        # by review: the gate also refused a `paths`-only configuration over a
        # vocabulary it never consults, which is `session.parts`' own `if parts:`
        # one facet over.
        for position, member in enumerate(as_list(kinds)):
            published = vocabulary_list(
                facts, EXEMPT_KINDS_PATH, "a class's change kinds"
            )
            if member not in published:
                raise ConfigError(
                    f"{at}.kinds[{position}]",
                    f"is {member!r}, and § 30 states a closed set: "
                    f"{' | '.join(published)}. ⛔ Behavioural change is not among "
                    "them and no class may name it -- which is § 30's own statement "
                    "of where the review pass earns its keep, cited rather than "
                    "listed again here.",
                )
    _branch_rules(data, facts)
    destination = _get(data, EXEMPT_DESTINATION_PATH)
    if destination is not None and (
        not isinstance(destination, str) or not destination.strip()
    ):
        raise ConfigError(
            EXEMPT_DESTINATION_PATH,
            f"is {destination!r} and § 30 states a branch name. ⚠️ Null is the answer "
            "for a project whose exempt changes go to the integration branch, which "
            "is derived rather than named on this surface -- so an empty string is a "
            "value that resolves to no branch rather than to that default.",
        )

    # § 10. Where a tree is created is required under the mode that creates trees
    # and meaningless under the mode that does not, which is the shape
    # `work_in_shared_checkout` already has. ⚠️ It stays required rather than
    # becoming a default now that § 10 rules the depth: the directory below the
    # harness's managed root is still a project's own word, and a default would
    # write a path into every configuration that did not notice the key -- which
    # is the one value the work-tree reading is keyed on.
    if _get(data, "branch_model.kind") == "worktree" and not _get(
        data, "branch_model.tree_dir"
    ):
        raise ConfigError(
            "branch_model.tree_dir",
            "required under `kind: worktree`: a role that cuts a tree has "
            "nowhere to cut it, and the standing convention that used to answer "
            "this is readable by a person and by nothing shipped (§ 10).",
        )

    # § 10. The command a removal runs first. ⛔ Absent is the ordinary answer and
    # is never refused; what is refused is a value that reads as one and runs
    # nothing.
    teardown = _get(data, "branch_model.teardown")
    if teardown is not None:
        if not isinstance(teardown, str) or not teardown.strip():
            raise ConfigError(
                "branch_model.teardown",
                f"is {teardown!r}; it is a command, or `null` where this project has "
                "nothing to take down (§ 10). An empty one exits zero, so every removal "
                "would report a teardown that ran.",
            )
        if _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                "branch_model.teardown",
                "is stated where no tree is ever cut, so no removal runs it (§ 10).",
            )

    # § 10. What answers whether a tree's resource is up. ⛔ Absent is the ordinary
    # answer and is never refused; what is refused is a value that reads as one and
    # asks nothing.
    resource_up = _get(data, "branch_model.resource_up")
    if resource_up is not None:
        if not isinstance(resource_up, str) or not resource_up.strip():
            raise ConfigError(
                "branch_model.resource_up",
                f"is {resource_up!r}; it is a command, or `null` where nothing a tree "
                "starts outlives it (§ 10). An empty one exits zero and prints nothing, "
                "so every resource would read as down.",
            )
        if _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                "branch_model.resource_up",
                "is stated where no tree is ever cut, so no removal asks it (§ 10).",
            )

    # § 10. What lists every running resource with the tree it belongs to, and what
    # stops one whose tree is gone. ⛔ Absent is the ordinary answer for both; a stop
    # with no listing is refused, there being nothing to tell it which resource.
    listing = _get(data, "branch_model.resources_running")
    for key, what in (
        ("branch_model.resources_running", "prints nothing, so every resource would "
         "read as having its tree"),
        ("branch_model.resource_stop", "exits zero, so every stop would read as run"),
    ):
        value = _get(data, key)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                key,
                f"is {value!r}; it is a command, or `null` where this project states none "
                f"(§ 10). An empty one {what}.",
            )
        if _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                key, "is stated where no tree is ever cut, so no sweep asks it (§ 10)."
            )
    if _get(data, "branch_model.resource_stop") is not None and listing is None:
        raise ConfigError(
            "branch_model.resource_stop",
            "is stated with no `branch_model.resources_running`, so nothing names a "
            "resource whose tree is gone for it to stop (§ 10).",
        )

    # § 10 → What a stopped stack leaves. ⛔ Absent is the ordinary answer for all
    # three. A removal is refused with no listing to name what it removes, and with
    # no `resource_up`: it would take the data of a stack that is still running.
    left = _get(data, "branch_model.resource_left")
    for key, what in (
        ("branch_model.resource_left", "prints nothing, so every stack would read as "
         "having left nothing"),
        ("branch_model.resource_remove", "exits zero and removes nothing"),
    ):
        value = _get(data, key)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                key,
                f"is {value!r}; it is a command, or `null` where this project states none "
                f"(§ 10). An empty one {what}.",
            )
        if _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                key, "is stated where no tree is ever cut, so no removal asks it (§ 10)."
            )
    if _get(data, "branch_model.resource_remove") is not None:
        for needed, why in (
            ("branch_model.resource_left", "nothing names what a stack left for it to remove"),
            ("branch_model.resource_up", "nothing says the stack is down before what it left "
             "is removed"),
        ):
            if _get(data, needed) is None:
                raise ConfigError(
                    "branch_model.resource_remove",
                    f"is stated with no `{needed}`, so {why} (§ 10).",
                )
    _kept_resources(data, left is not None)

    # § 10. Whether the sweep also runs after a merge the session makes with a
    # bare command. ⛔ Absent is `false` and is never refused; what is refused is
    # a value that is not a boolean, since a string like "no" would read as true.
    prune_on_merge = _get(data, "branch_model.prune_on_merge")
    if prune_on_merge is not None:
        if not isinstance(prune_on_merge, bool):
            raise ConfigError(
                "branch_model.prune_on_merge",
                f"is {prune_on_merge!r}; it is `true` or `false` (§ 10), and a string "
                "would read as `true` to anything that tested it.",
            )
        if prune_on_merge and _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                "branch_model.prune_on_merge",
                "is `true` where no tree is ever cut, so no merge has a tree to prune (§ 10).",
            )

    # § 10 → The resource a merged change's tree holds. ⛔ Absent is `false`;
    # `true` needs a tree and both commands, one to ask what the tree holds and
    # one to stop it, since either missing makes the key a stop that stops nothing.
    stop_on_merge = _get(data, "branch_model.stop_on_merge")
    if stop_on_merge is not None:
        if not isinstance(stop_on_merge, bool):
            raise ConfigError(
                "branch_model.stop_on_merge",
                f"is {stop_on_merge!r}; it is `true` or `false` (§ 10), and a string "
                "would read as `true` to anything that tested it.",
            )
        if stop_on_merge and _get(data, "branch_model.kind") != "worktree":
            raise ConfigError(
                "branch_model.stop_on_merge",
                "is `true` where no tree is ever cut, so no merge has a tree whose "
                "resource it could stop (§ 10).",
            )
        for needed, why in (
            ("branch_model.resource_up", "nothing asks what the merged change's tree holds"),
            ("branch_model.resource_stop", "nothing stops what the merged change's tree holds"),
        ):
            if stop_on_merge and _get(data, needed) is None:
                raise ConfigError(
                    "branch_model.stop_on_merge",
                    f"is `true` with no `{needed}`, so {why} (§ 10).",
                )

    # § 10. Whether the sweep on the event that opens a session removes or only
    # lists. ⚠️ The two values are the surface's enumeration, which the reader
    # already holds every key to; what is held here is the kind it is read under.
    if (
        _get(data, "branch_model.prune_on_open") == "list"
        and _get(data, "branch_model.kind") != "worktree"
    ):
        raise ConfigError(
            "branch_model.prune_on_open",
            "is `list` where no tree is ever cut, so no sweep has a tree to list (§ 10).",
        )

    # § 10. What a rebuild writes again, which is the only half of the pruning
    # oracle a project states. ⛔ Whether the key is *written* is the surface's
    # `# required_when` marker and not a rule here; what is held here is its
    # shape, and the direction that matters is the permissive one -- an entry
    # that is not a path reads as an exemption and licenses the removal of a
    # tree holding the file it failed to name.
    #
    # ⚠️ Each entry is held to being a non-empty string and to nothing further.
    # Whether a path exists is not a question about the configuration: the paths
    # are relative to a tree that does not exist yet, and most of them name
    # something no tree has until its build has run once.
    regenerable = _get(data, "branch_model.regenerable")
    if regenerable is not None:
        if not isinstance(regenerable, list):
            raise ConfigError(
                "branch_model.regenerable",
                f"is {regenerable!r}; § 10 states it as a list of ignored paths a rebuild "
                "writes again, and `[]` where a tree of this project holds none.",
            )
        for index, entry in enumerate(regenerable):
            if not isinstance(entry, str) or not entry.strip():
                raise ConfigError(
                    f"branch_model.regenerable[{index}]",
                    f"is {entry!r}; each entry is a path (§ 10). ⛔ Refused rather than "
                    "skipped: an entry that names nothing exempts nothing, and the tree it "
                    "was written to protect is removed with the file still in it.",
                )

    # § 10. Each exclusive resource, held key by key. ⛔ Every one of them is
    # stated on the surface with no default, so an entry missing one is refused
    # here rather than resolved to something the project never said -- and the
    # direction that matters is the permissive one: a `claimed_by` nobody wrote
    # is a resource no call ever claims, which is a guard installed and holding
    # nothing while every reader reports the resource as configured.
    resources = _get(data, "branch_model.exclusive_resources")
    if resources is not None:
        if not isinstance(resources, list):
            raise ConfigError(
                "branch_model.exclusive_resources",
                f"is {resources!r}; § 10 states it as a list of entries, and `[]` where "
                "nothing in this project is exclusive.",
            )
        subjects = vocabulary(
            facts, "branch_model.exclusive_resources.subject", "what holds a place"
        )
        endings = vocabulary(
            facts, "branch_model.exclusive_resources.background_end",
            "how the end of background work is established",
        )
        outputs = vocabulary(
            facts, "branch_model.exclusive_resources.probe_prints", "what a probe prints",
        )
        reaches = vocabulary(
            facts, "branch_model.exclusive_resources.probe_reaches",
            "whose holders a probe counts",
        )
        shared_at: dict[str, str] = {}
        for index, entry in enumerate(resources):
            at = f"branch_model.exclusive_resources[{index}]"
            if not isinstance(entry, dict):
                raise ConfigError(
                    at,
                    f"is {entry!r}; § 10 states each entry as a block of keys, every one of "
                    "them written.",
                )
            for key in ("name", "cap", "subject", "claimed_by", "ttl"):
                if entry.get(key) in (None, ""):
                    raise ConfigError(
                        f"{at}.{key}",
                        "is missing. § 10 states every key of an entry and defaults none of "
                        "them, each being a measurement of the resource rather than a "
                        "preference about it.",
                    )
            if entry["subject"] not in subjects:
                raise ConfigError(
                    f"{at}.subject",
                    f"is {entry['subject']!r}; § 10 states {' | '.join(subjects)}. A place is "
                    "held by a tree or by a call, and the two release differently.",
                )
            for key in ("cap", "ttl"):
                value = entry[key]
                # ⛔ `bool` is excluded by name: it is an `int` in this language,
                # so `cap: true` would read as a cap of one and install a guard
                # the project never described.
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise ConfigError(
                        f"{at}.{key}",
                        f"is {value!r}; it is a whole number of at least one (§ 10). A cap "
                        "below one is a resource nothing may ever hold, and a lifetime below "
                        "one is a lease that has expired before the call it covers starts.",
                    )
            ttl = _whole(entry["ttl"])
            wait = entry.get("wait_up_to")
            if wait is not None and (
                isinstance(wait, bool) or not isinstance(wait, int) or wait < 1
            ):
                raise ConfigError(
                    f"{at}.wait_up_to",
                    f"is {wait!r}; it is a whole number of seconds of at least one, or `null` "
                    "where a call over the cap is refused and nothing waits (§ 10).",
                )
            holds = entry.get("wait_holds_for")
            if holds is not None:
                if not wait:
                    raise ConfigError(
                        f"{at}.wait_holds_for",
                        "is stated and `wait_up_to` is not, so nothing waits and no line is "
                        "kept for it to hold a place in (§ 10).",
                    )
                least = (WAIT_HOLDS_LEAST if entry.get("room") is None
                         else WAIT_HOLDS_LEAST_ASKING_ROOM)
                if (isinstance(holds, bool) or not isinstance(holds, int)
                        or not least <= holds <= ttl):
                    raise ConfigError(
                        f"{at}.wait_holds_for",
                        f"is {holds!r}; it is a whole number of seconds from "
                        f"{least} to {entry['ttl']} (§ 10). Below that a waiter "
                        "loses its place between two of its own readings, and past the "
                        "lease's lifetime a place handed over outlives the place it stands for.",
                    )
            for key, most in (("grace", ttl), ("probe_timeout", 8)):
                value = entry.get(key)
                if value is None:
                    continue
                if entry.get("probe") is None:
                    raise ConfigError(
                        f"{at}.{key}",
                        "is stated beside `probe: null`. It qualifies a probe's count, and a "
                        "resource with no probe is counted by its leases alone (§ 10).",
                    )
                if (isinstance(value, bool) or not isinstance(value, int)
                        or not 1 <= value <= most):
                    raise ConfigError(
                        f"{at}.{key}",
                        f"is {value!r}; it is a whole number of seconds from one to {most} "
                        "(§ 10). A grace past the lease's lifetime leaves no lease out, and a "
                        "probe shares the guard's own budget with every other read it makes.",
                    )
            room = entry.get("room")
            if room is not None and (not isinstance(room, str) or not room.strip()):
                raise ConfigError(
                    f"{at}.room",
                    f"is {room!r}; it is one command, whose first line is `room` or `no room` "
                    "(§ 10). Left unwritten, the cap alone decides.",
                )
            for key, most in (("room_grace", ttl), ("room_timeout", 8)):
                value = entry.get(key)
                if room is None:
                    if value is not None:
                        raise ConfigError(
                            f"{at}.{key}",
                            "is stated and `room` is not, so nothing would read it (§ 10).",
                        )
                    continue
                if value is None and key == "room_timeout":
                    continue
                if (isinstance(value, bool) or not isinstance(value, int)
                        or not 1 <= value <= most):
                    raise ConfigError(
                        f"{at}.{key}",
                        f"is {value!r}; beside `room` it is a whole number of seconds from one "
                        f"to {most} (§ 10). With no `room_grace` a second call is admitted on "
                        "room the first has not used yet, and `room` shares the guard's own "
                        "budget with every other read it makes.",
                    )
            prints = entry.get("probe_prints")
            if prints is not None:
                if entry.get("probe") is None:
                    raise ConfigError(
                        f"{at}.probe_prints",
                        "is stated beside `probe: null`, so there is no output for it to "
                        "describe (§ 10).",
                    )
                if prints not in outputs:
                    raise ConfigError(
                        f"{at}.probe_prints",
                        f"is {prints!r}; § 10 states {' | '.join(outputs)}.",
                    )
            marks = entry.get("standing")
            if marks is not None:
                if prints != "holders":
                    raise ConfigError(
                        f"{at}.standing",
                        "is stated and `probe_prints` is not `holders`, so the probe names no "
                        "holder for it to mark (§ 10).",
                    )
                if not isinstance(marks, list):
                    raise ConfigError(
                        f"{at}.standing",
                        f"is {marks!r}; § 10 states it as a list of patterns.",
                    )
                for place, mark in enumerate(marks):
                    try:
                        compiles = isinstance(mark, str) and bool(mark) and bool(
                            re.compile(mark).pattern)
                    except re.error:
                        compiles = False
                    if not compiles:
                        raise ConfigError(
                            f"{at}.standing[{place}]",
                            f"is {mark!r}; each entry is a pattern searched for in a holder's "
                            "line (§ 10). ⛔ Refused rather than skipped: a mark that matches "
                            "nothing leaves a standing holder waited on for the whole bound.",
                        )
            ending = entry.get("background_end")
            if ending is not None and ending not in endings:
                raise ConfigError(
                    f"{at}.background_end",
                    f"is {ending!r}; § 10 states {' | '.join(endings)}.",
                )
            asked = entry.get("background_probe")
            settled = entry.get("background_grace")
            if ending != "probe":
                for key, value in (("background_probe", asked), ("background_grace", settled)):
                    if value is not None:
                        raise ConfigError(
                            f"{at}.{key}",
                            "is stated and `background_end` is not `probe`, so nothing would "
                            "read it (§ 10).",
                        )
            else:
                if not isinstance(asked, str) or not asked.strip():
                    raise ConfigError(
                        f"{at}.background_probe",
                        f"is {asked!r}; `background_end: probe` states the command that says "
                        "whether the work is running (§ 10).",
                    )
                if (isinstance(settled, bool) or not isinstance(settled, int)
                        or not 1 <= settled <= ttl):
                    raise ConfigError(
                        f"{at}.background_grace",
                        f"is {settled!r}; it is a whole number of seconds from one to "
                        f"{entry['ttl']} (§ 10). A probe asked before the work is up says "
                        "`ended` about work that has not started.",
                    )
            shared = entry.get("shared_as")
            reach = entry.get("probe_reaches")
            if shared is None:
                if reach is not None:
                    raise ConfigError(
                        f"{at}.probe_reaches",
                        "is stated and `shared_as` is not. A resource counted per repository "
                        "has no other project's holders for a probe to miss (§ 10).",
                    )
            else:
                if not isinstance(shared, str) or not SHARED_NAME.fullmatch(shared):
                    raise ConfigError(
                        f"{at}.shared_as",
                        f"is {shared!r}; it is a name of lower-case letters, digits, dots, "
                        "dashes and underscores, starting with a letter or a digit (§ 10). ⛔ "
                        "Two projects meet on it by its exact spelling, so a form that varies "
                        "by case or a space would count them apart with nothing said.",
                    )
                if shared in shared_at:
                    raise ConfigError(
                        f"{at}.shared_as",
                        f"is {shared!r}, which {shared_at[shared]} states too. One name is one "
                        "count, and two entries of one project would each state its cap (§ 10).",
                    )
                shared_at[shared] = at
                if wait and holds is None:
                    raise ConfigError(
                        f"{at}.wait_holds_for",
                        "is missing. A shared resource serves every project's waits in arrival "
                        "order, and a wait holding no place in line has no arrival to keep "
                        "(§ 10).",
                    )
                if entry.get("probe") is None:
                    if reach is not None:
                        raise ConfigError(
                            f"{at}.probe_reaches",
                            "is stated beside `probe: null`, so there is no count for it to "
                            "describe (§ 10).",
                        )
                elif reach not in reaches:
                    raise ConfigError(
                        f"{at}.probe_reaches",
                        ("is missing" if reach is None else f"is {reach!r}")
                        + f"; § 10 states {' | '.join(reaches)}. Whether the probe counts every "
                        "project's holders or this one's cannot be read off its output, and a "
                        "partial count taken for the machine's lets a holder past the cap.",
                    )
            claimed = entry["claimed_by"]
            spared = entry.get("never_claims")
            if not isinstance(claimed, (str, list)) or claimed == []:
                raise ConfigError(
                    f"{at}.claimed_by",
                    f"is {claimed!r}; § 10 states it as one pattern, or as a list of at least "
                    "one claiming command.",
                )
            if spared is not None and not isinstance(spared, list):
                raise ConfigError(
                    f"{at}.never_claims",
                    f"is {spared!r}; § 10 states it as a list of the forms that claim nothing, "
                    "and absent where there is none.",
                )
            if spared and not isinstance(claimed, list):
                raise ConfigError(
                    f"{at}.never_claims",
                    "is stated beside a `claimed_by` written as one pattern, which is searched "
                    "for in the call and reads no command to spare (§ 10). State `claimed_by` "
                    "as a list.",
                )
            for key, forms in (("claimed_by", claimed), ("never_claims", spared)):
                for place, one in enumerate(forms if isinstance(forms, list) else []):
                    _a_named_call(one, f"{at}.{key}[{place}]")
            try:
                re.compile(claimed if isinstance(claimed, str) else "")
            except re.error as error:
                raise ConfigError(
                    f"{at}.claimed_by",
                    f"does not compile as a pattern -- {error}. ⛔ Refused rather than left to "
                    "the guard: a pattern that cannot be compiled matches no call, so the "
                    "resource reads as guarded and nothing is ever held (§ 10).",
                ) from None
            probe = entry.get("probe")
            if probe is not None and (not isinstance(probe, str) or not probe.strip()):
                raise ConfigError(
                    f"{at}.probe",
                    f"is {probe!r}; it is a command, or `null` where the resource cannot be "
                    "asked how many are held (§ 10). An empty string is neither: it reads as "
                    "a command and prints no count.",
                )

    # § 14. The one key of the three halves of the boundary, and the one thing a
    # reader can hold about it: it is names. `[]` is a real statement and is
    # accepted -- a project whose roles need nothing beyond the shell's own
    # variables -- so what is refused here is a list carrying something that is
    # not a variable name.
    #
    # ⚠️ The limit, stated rather than discovered: a name-shaped entry that is
    # somehow a secret passes. Refusing that would need the credential grammar,
    # which lives in the boundary carrier, and a copy of it here would be a
    # second grammar allowed to disagree with the one that runs.
    inherited = _get(data, "environment.inherits")
    if inherited is not None:
        if not isinstance(inherited, list):
            raise ConfigError(
                "environment.inherits",
                f"is {inherited!r}; § 14 states it as a list of variable names, and `[]` "
                "where a role's commands need none.",
            )
        for index, name in enumerate(inherited):
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ConfigError(
                    f"environment.inherits[{index}]",
                    f"is {name!r}, which is not a variable name. § 14 states the list as "
                    "names and never values: a configuration carrying the value would be "
                    "the leak the section exists to prevent.",
                )

    # § 4.5. A `field` carrier owes the field's name, for the reason § 12's
    # `command` carrier owes a command: the one role that writes a date would
    # discover the gap holding a date it has nowhere to put, and the item is by
    # then the only thing left saying what was committed to.
    #
    # ⚠️ Only `field` is held. `native` names the tracker's own date and has no
    # name to state, and whether the tracker in fact has one is the adapter's
    # answer rather than this reader's (§ 3).
    if _get(data, "work_item.due_date.carrier") == "field" and not _get(
        data, "work_item.due_date.field"
    ):
        raise ConfigError(
            "work_item.due_date.field",
            "required when the carrier is `field`: there is nowhere to write the "
            "date, and the gating role is the only thing on this surface that "
            "writes one (§ 4.5).",
        )

    # § 12. A command carrier owes a command, for the reason § 11's `file`
    # carrier owes a directory: the absence surfaces at the moment a role needs
    # the answer, which is the one moment it cannot be asked for.
    if _get(data, "ordering.carrier") == "command" and not _get(
        data, "ordering.command"
    ):
        raise ConfigError(
            "ordering.command",
            "required when the carrier is `command`: there is nothing to run, "
            "and a role invoked with no item would have to invent an ordering "
            "rather than report one it could not read (§ 12).",
        )

    # § 40. The two rules a marker cannot reach, each carrying an argument a
    # marker's message has nowhere to put -- the division § The file itself draws
    # for §§ 10, 11 and 12 and the shape § 25 already has between a carrier and
    # the third that writes it.
    # ⛔ One direction only, and the other is legitimate: a project may keep this
    # record by hand and map no role, which is § The loop's absent-leg case. What
    # is refused is a role whose whole subject is the record, mapped against a
    # project stating there is none -- a role that will compose one.
    #
    # ⚠️ The record's *other* rule -- that a `grouping` carrier names a grouping
    # § 4.8 actually carries -- is **not** here, and the position is the rule:
    # under the collection form the keys it reads sit one level deeper than any
    # absolute path in this function reaches, and § 4.8's own refusals have to
    # come first or a project with a malformed grouping is told about its ordering
    # instead. It is `_grouping_facet`'s, for that facet's own stated reason.
    if _get(data, "ordering.record.carrier") == "none" and _contains(
        _absent_as(_get(data, "carriers"), {}), CLOSE_OUT_ROLE
    ):
        raise ConfigError(
            "ordering.record.carrier",
            f"is `none` while `carriers.{CLOSE_OUT_ROLE}` maps the role whose "
            "whole subject is that record (§ 40). The two are one statement made "
            "twice: either the project keeps an order of work somewhere this "
            "toolkit can read and write, or it maps no role to keep it. "
            "⚠️ The other direction is legitimate -- a record kept by hand with no "
            "role mapped is § The loop's absent-leg case.",
        )
    _ordering_between_groupings(data)

    # § 15. The two keys of this facet whose *shape* the comparisons walk, held
    # here for the reason `environment.inherits` is: requiredness is marked on
    # the surface and answers whether the key is written, never what it is.
    #
    # ⛔ A shape the check cannot walk is refused rather than skipped, which is
    # the fail-closed direction and the only one that matters here. `judged`
    # written as a string is a plausible mistake — one tree is the common case —
    # and read as a sequence it would judge a change over each *character* of the
    # path, matching no file: the change arm would then find nothing in a judged
    # tree and report green over every change there is.
    if _get(data, "e2e_register.carrier") == "file":
        judged = _get(data, "e2e_register.judged")
        if not isinstance(judged, list):
            raise ConfigError(
                "e2e_register.judged",
                f"is {judged!r}; § 15 states it as the trees a change is judged "
                "over — a list, even where there is one. Read as a sequence of "
                "characters it matches no path, so every change would pass as "
                "touching nothing judged.",
            )
        for index, tree in enumerate(judged):
            if not isinstance(tree, str) or not tree.strip():
                raise ConfigError(
                    f"e2e_register.judged[{index}]",
                    f"is {tree!r}, which is not a tree a change can be judged "
                    "over (§ 15). An entry nothing can match narrows the "
                    "judgement in silence, and the run's own report of what it "
                    "left unjudged would still name every other tree.",
                )
        cases = _get(data, "e2e_register.cases")
        if cases is not None and (not isinstance(cases, str) or not cases.strip()):
            raise ConfigError(
                "e2e_register.cases",
                f"is {cases!r}; § 15 states it as the glob a case file matches, "
                "and the default where it is absent is every file under the "
                "suite. A value of another shape matches nothing, which reads as "
                "a suite with no cases in it.",
            )
        covers = _get(data, "e2e_register.covers")
        if covers is not None and (not isinstance(covers, str) or not covers.strip()):
            raise ConfigError(
                "e2e_register.covers",
                f"is {covers!r}; § 15 states it as the header of the column naming "
                "the trees a row covers, one string. A value of another shape names "
                "no column, so every change would read as reaching no scenario.",
            )

    # § 16. Requiredness is marked on the surface and answers whether each
    # command is written; what each value has to *be* is here.
    if _get(data, "executed.carrier") == "command":
        for key in ("declares", "reports"):
            command = _get(data, f"executed.{key}")
            if not isinstance(command, str) or not command.strip():
                raise ConfigError(
                    f"executed.{key}",
                    f"is {command!r}; § 16 states it as a command whose output "
                    "the arithmetic is read from. A value of another shape runs "
                    "as no command, and a count that could not be read is "
                    "reported as unanswered — so a verdict would be withheld on "
                    "a configuration defect rather than on a tier that ran "
                    "nothing.",
                )
        # ⛔ The one floor § 16 judges, and the refusal is the section's
        # not-a-threshold rule rather than a type check. A project writing
        # `min: 40` has asked for coverage enforcement, which this facet does not
        # state — and accepting it would ship exactly the threshold the rule is
        # defined against, reddening on the count being wrong rather than on the
        # tier having executed nothing.
        floor = _get(data, "executed.min")
        # ⚠️ The boolean arm runs **first**, because `True == 1` in Python: the
        # value comparison below would accept `min: true` as the floor and
        # refuse `min: false` with a message about which numbers are allowed.
        # Both are the same mistake and are named as the one they are.
        if isinstance(floor, bool):
            raise ConfigError(
                "executed.min",
                "is a boolean; § 16 states it as the floor that must have "
                "executed, which is a count. A boolean compares equal to `1`, so "
                "`true` would otherwise be read as that floor.",
            )
        # ⚠️ And an integer, not merely something equal to one: `1.0` compares
        # equal and is not the count § 16 states. The same trap as the boolean
        # above, one line down, and missed there on the first pass — found by
        # review on this change.
        if floor is not None and (not isinstance(floor, int) or floor != 1):
            raise ConfigError(
                "executed.min",
                f"is {floor!r}; § 16 states `1` as the one floor this facet "
                "judges. Zero executed against a non-zero declaration is the "
                "failure, every other number is reported rather than judged, and "
                "a higher floor is the coverage threshold this rule is defined "
                "against. Leave it unset to have the counts reported and nothing "
                "judged.",
            )
        requires = _get(data, "executed.requires")
        if requires is not None:
            if not isinstance(requires, list):
                raise ConfigError(
                    "executed.requires",
                    f"is {requires!r}; § 16 states it as the preconditions the "
                    "cases need — a list, even where there is one. Read as a "
                    "sequence it names one precondition per character, and the "
                    "verdict that misses the floor would print the dependency a "
                    "character at a time.",
                )
            for index, precondition in enumerate(requires):
                if not isinstance(precondition, str) or not precondition.strip():
                    raise ConfigError(
                        f"executed.requires[{index}]",
                        f"is {precondition!r}, which names no precondition "
                        "(§ 16). An entry naming nothing is counted as a named "
                        "dependency and printed as a blank, so the verdict reads "
                        "as having said what the skipped cases wanted.",
                    )
    elif _get(data, "executed.carrier") == "none":
        # ⛔ A stated absence that also states a floor, a command or a
        # precondition is refused with the key named. The shape rules above are
        # gated on the carrier, so without this arm the one value § 16 says a
        # reader "refuses rather than silently accepts" — a coverage threshold —
        # loads clean on any project whose carrier is `none`, and reads to the
        # next person as a floor something judges. Found by review on this
        # change, where the sibling facet one section up has the same hole.
        for key in ("declares", "reports", "min", "requires"):
            if _has(data, f"executed.{key}"):
                raise ConfigError(
                    f"executed.{key}",
                    "is written beside `executed.carrier: none` (§ 16). The "
                    "absence is the statement, so a value here is a rule nothing "
                    "performs: delete the key, or state the carrier it belongs "
                    "to.",
                )

    _validate_test_tiers(data, facts, workflows)

    statuses = _absent_as(_get(data, "statuses"), [])
    if not isinstance(statuses, list):
        raise ConfigError("statuses", "must be a list; `[]` where no status is mapped.")
    _held_to_a_status_list(statuses, "statuses", facts)
    _held_to_statuses_by_type(data, facts)

    # § 32. Read after `statuses` above rather than anywhere in this function,
    # because **one** of the refusals below is about the two keys agreeing: a
    # reverse edge names a role, and a role no status maps is a move this project
    # has nowhere to make. ⚠️ The rest read `reversals` alone and would behave
    # the same placed anywhere -- said plainly, because the position needs one
    # reason and a reason generalised to every branch is the wrong one. ⛔ The
    # agreement is refused at load and not met against an item, which is the
    # whole difference from § 4.2's absent-role case, where a role the
    # configuration does not map is legitimate and reported by the port.
    mapped_roles = {as_text(status.get("role")) for status in as_blocks(statuses)}
    reversals = _absent_as(_get(data, "reversals"), [])
    if not isinstance(reversals, list):
        raise ConfigError(
            "reversals", "must be a list; `[]` where no reverse edge is ruled (§ 32)."
        )
    seen_triggers: dict[str, int] = {}
    for index, entry in enumerate(reversals):
        where = f"reversals[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where, "must be a mapping of trigger, to_role and writer (§ 32)."
            )
        triggers = vocabulary(facts, "reversals.trigger", "a reversal trigger")
        if "trigger" not in entry:
            raise ConfigError(f"{where}.trigger", "required (§ 32).")
        trigger = entry["trigger"]
        if not isinstance(trigger, str) or trigger not in triggers:
            raise ConfigError(
                f"{where}.trigger",
                f"is {entry['trigger']!r}; the surface states "
                f"{' | '.join(triggers)}. The set is closed, by § 32's own "
                "criterion, so a case outside it is a change to the surface "
                "rather than a word in this file.",
            )
        if trigger in seen_triggers:
            raise ConfigError(
                f"{where}.trigger",
                f"is {entry['trigger']!r}, which reversals"
                f"[{seen_triggers[trigger]}] already rules (§ 32). The ask "
                "names a trigger, so two entries leave the move undefined -- for "
                "the reason § 4.2 refuses two status words answering one role.",
            )
        seen_triggers[trigger] = index
        # ⛔ Both vocabularies are § 4.2's own, read at its paths rather than
        # restated under this key: a second alternation would be a second closed
        # set allowed to disagree with the one the statuses above are held to.
        roles = vocabulary(facts, "role", "a reversal target role")
        if "to_role" not in entry:
            raise ConfigError(f"{where}.to_role", "required (§ 32).")
        if entry["to_role"] not in roles:
            raise ConfigError(
                f"{where}.to_role",
                f"is {entry['to_role']!r}; the surface states {' | '.join(roles)}.",
            )
        if entry["to_role"] not in mapped_roles:
            raise ConfigError(
                f"{where}.to_role",
                f"is {entry['to_role']!r}, which no status in `statuses` maps "
                "(§ 32). A reverse edge to a role this project has no status for "
                "is a move with nowhere to land, and it is refused here rather "
                "than met against an item.",
            )
        writers = vocabulary(facts, "writer", "a reversal writer")
        if "writer" not in entry:
            raise ConfigError(f"{where}.writer", "required (§ 32).")
        if entry["writer"] not in writers:
            raise ConfigError(
                f"{where}.writer",
                f"is {entry['writer']!r}; the surface states {' | '.join(writers)}.",
            )

    # § 33. Read here rather than anywhere in this function, for the reason the
    # block above is read after `statuses`: one of its refusals is about two keys
    # agreeing -- a target advances to a role, and a role no status maps is a
    # move with nowhere to land. ⛔ The **writer** is deliberately not read here:
    # § 4.2's guard sits on the ask and names the writer, and `never` is a
    # legitimate configuration in which the move is reported rather than made, so
    # a reader demanding `writer: deploy` would refuse a project that really does
    # deploy the target.
    _validate_deploy(data, facts, mapped_roles)
    # § 34's entries, in the same position and for the same reason § 33's are: the
    # carrier's alternation and the keys beside it are the surface's markers, and
    # what a member of the list has to be is no marker's to reach.
    _validate_release(data, facts)
    # § 37's roots, in the same position and for the same reason: that a root is
    # written absolutely is a rule the surface states in prose, there being no
    # marker for it, and it is the one arm whose permissive reading is money.
    _validate_billing(data)
    _validate_create_fields(data)
    _validate_transition_fields(data)
    _validate_carrier_routes(data, facts)
    _validate_levels(data, facts)
    _validate_relations(data)
    _validate_commitment_writers(data, facts)
    _validate_search(data, facts)
    # § 38's lists, in the same position and for the same reason. ⛔ The two rules
    # no marker reaches are the ones about the row set rather than a row: that
    # every edge names a declared document, and that the derivation record stays
    # acyclic -- each of which a per-row marker could never ask.
    _validate_documents(data, facts)
    # § 39's two glob lists, in the same position and for the same reason. ⛔ The
    # facet's other half — which of § 4.8's groupings the corpus hangs off — is
    # **not** here: it needs that facet's own carried set rather than the raw
    # block, so it runs in `_grouping_facet` where the set exists.
    _validate_spec_corpus(data)
    _validate_built_check(data, facts)
    _validate_fit_check(data)
    _validate_practices(data)
    _validate_product_documents(data)
    _validate_try_it(data, facts)
    _validate_qa_batch(data)
    _validate_loop_settings(data, facts)
    _validate_merge_tiers(data)
    _validate_open_questions(data)
    # § 41's block, and ⛔ **after § 33's rather than beside it**: the names its
    # `identity` is keyed on are a target's own, so this reads a list the arm
    # above has already held to being a list of targets at all.
    _validate_verify(data)

    readiness = _absent_as(_get(data, "readiness"), [])
    if not isinstance(readiness, list):
        raise ConfigError("readiness", "must be a list; `[]` where there is no gate.")
    for index, entry in enumerate(readiness):
        where = f"readiness[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(where, "must be a mapping with a `check`.")
        library = vocabulary(facts, "check", "a readiness check")
        if "check" not in entry:
            raise ConfigError(f"{where}.check", "required (§ 5).")
        if entry["check"] not in library:
            raise ConfigError(
                f"{where}.check",
                f"is {entry['check']!r}; the surface's library is "
                f"{' | '.join(library)}.",
            )
        on_fail = vocabulary(facts, "on_fail", "a readiness failure mode")
        if "on_fail" in entry and entry["on_fail"] not in on_fail:
            raise ConfigError(
                f"{where}.on_fail",
                f"is {entry['on_fail']!r}; the surface allows {' | '.join(on_fail)}.",
            )
        if YIELDS_KEY in entry:
            yields = vocabulary(facts, YIELDS_KEY, "when a readiness label yields")
            if entry[YIELDS_KEY] not in yields:
                raise ConfigError(
                    f"{where}.{YIELDS_KEY}",
                    f"is {entry[YIELDS_KEY]!r}; the surface allows {' | '.join(yields)}.",
                )
            if entry["check"] != MARK_CHECK:
                raise ConfigError(
                    f"{where}.{YIELDS_KEY}",
                    f"is stated on `{entry['check']}`, and only a `{MARK_CHECK}` entry yields "
                    "(§ 5): what yields is a label marking an item somebody would rather take "
                    "than nothing, and no other check reads a mark of that kind.",
                )
        if CLEARS_AT_KEY in entry:
            _held_to_a_blocker_bar(data, entry, where, facts)
    _one_blocker_bar(readiness)

    # § 2. Where this project's jobs run, walked for its refusals alone -- the
    # value is read back through the accessor by whatever needs it. ⛔ Called
    # even though nothing here uses the result: the walk *is* the refusal, and a
    # facet validated only when a consumer happens to ask is a facet an adopter
    # writes wrong and learns about from a generated workflow that never starts.
    host_runner(data)
    host_run_checks_locally(data)
    host_local_environment(data)

    # § 2. What a pull request title opens with, walked here for its refusals
    # alone and for the reason the walk above is: the facet has two readers and
    # neither of them is reached on the run that would have caught a bad value.
    # ⛔ An adopter writing it wrong otherwise learns about it from a generated
    # gate refusing every title the finishing role writes.
    host_pull_request_title(data)
    host_landing_bases(data)
    work_item_classification(data)

    # § 17. The verdicts no host run produces, and the one facet on this surface
    # whose entries carry a command the procedure runs for a verdict. Requiredness
    # is marked on the surface and answers whether the key is written; what each
    # value has to *be* is here, as § 16's is.
    mirrored = _mirrored_commands(data)
    # § 1's roots for this view, for the two things an entry below needs them
    # for: the flag that refuses a command naming no root, and the join that
    # makes `runs` the string a consumer matches a call against. ⚠️ An entry
    # naming a root **this** view does not carry is not refused here -- the list
    # is the project's and a name may be a sibling code root's, which is what
    # `_command_root_facet` resolves against every root at once.
    local_roots = command_roots(data)
    local_runs_nothing = runs_nothing_at_the_code_root(data)
    local_checks = _absent_as(_get(data, "checks_local"), [])
    if not isinstance(local_checks, list):
        raise ConfigError(
            "checks_local",
            f"is {type(local_checks).__name__}, and § 17 states it as the verdicts "
            "no host run produces -- a list of entries, or `[]` where every verdict "
            "is the host's. A shape this reader cannot walk takes every local "
            "command out of the collision refusal below in silence.",
        )
    for index, entry in enumerate(local_checks):
        where = f"checks_local[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating at least the "
                "`command` whose exit status is the verdict and what a pass "
                "`proves` (§ 17).",
            )
        command = entry.get("command")
        # ⛔ One command, and a list refused for the reason § 2 refuses one inside
        # a `mirrors`: a list cannot say which `proves`, which `invalidate` and
        # which precondition belong to which command, and several verdicts are
        # several entries. A list also stringifies into a key no mirrored command
        # can match, which would pass a duplicate of the host's own run.
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 17 states one command per entry, written as a "
                "string and stated whole. Several verdicts are several entries, "
                "and a value of another shape runs as no command while matching "
                "no `host.checks` entry either.",
            )
        proves = entry.get("proves")
        if not isinstance(proves, str) or not proves.strip():
            raise ConfigError(
                f"{where}.proves",
                f"is {proves!r}; § 17 states what a pass establishes beside the "
                "command that produces it. A verdict with no claim beside it is "
                "read as proving whatever the reader needed, which is the failure "
                "the facet exists for arriving one step earlier.",
            )
        if "invalidate" in entry:
            defeat = entry["invalidate"]
            if not isinstance(defeat, str) or not defeat.strip():
                raise ConfigError(
                    f"{where}.invalidate",
                    f"is {defeat!r}; § 17 states it as the command that defeats a "
                    "cached, incremental or stale pass, and absent where nothing "
                    "can go stale. Written blank it reads as that absence while "
                    "looking like a defeat somebody configured, and a pass "
                    "produced without it having run is not proof.",
                )
        requires = entry.get("requires")
        if requires is not None:
            # § 16's list, cited rather than given a second grammar -- so the
            # shape it is held to is the same one, for the same reason: read as a
            # sequence a string names one precondition per character, and the
            # report that blocks the verdict would print the dependency a
            # character at a time.
            if not isinstance(requires, list):
                raise ConfigError(
                    f"{where}.requires",
                    f"is {requires!r}; § 17 reads § 16's list -- the preconditions "
                    "the command does not check itself, written as a list even "
                    "where there is one.",
                )
            for position, precondition in enumerate(requires):
                if not isinstance(precondition, str) or not precondition.strip():
                    raise ConfigError(
                        f"{where}.requires[{position}]",
                        f"is {precondition!r}, which names no precondition (§ 17). "
                        "An entry naming nothing blocks the verdict and names a "
                        "blank, so the report reads as having said what was unmet.",
                    )
        if "counts_when" in entry:
            # The shape only: § 2 states the trigger grammar and deliberately
            # refuses no pattern, a trigger a consumer cannot parse being no
            # answer about the run. ⚠️ Which is safe here and nowhere else -- an
            # unestablished condition is *run it here* under § 17, so a pattern
            # this reader lets through costs a local run rather than a green.
            condition = entry["counts_when"]
            patterns = condition if isinstance(condition, list) else [condition]
            if not patterns or any(
                not isinstance(p, str) or not p.strip() for p in patterns
            ):
                raise ConfigError(
                    f"{where}.counts_when",
                    f"is {condition!r}; § 17 states it in § 2's `triggers` form -- "
                    "one pattern or a list of them, and omitted where the verdict "
                    "counts for every change. Written blank it states a condition "
                    "nothing can read while reading as a condition somebody set.",
                )
            # ⛔ And the same clause refusals the other end of this mapping
            # gets: § 17 states this key in § 2's form, so a shape refused
            # there and accepted here is the second vocabulary that section
            # refuses, arriving as behaviour rather than as text.
            _type_clauses(condition, f"{where}.counts_when")
        # § 1's root this verdict runs in. ⛔ Resolved before the collision
        # below, because the collision is asked about the **pair**: one command
        # name is a verdict in one package root and work in another, so a local
        # check colliding with a mirrored command only collides where both run
        # in the same root. ⚠️ A name no root of this view carries resolves to
        # nothing here and is refused by the project-level facet instead, which
        # is the one read that can see every root.
        #
        # ⛔ And § 1's flag **is** applied here, unlike on § 2's facet one key
        # over: every entry of this list is a command a *role* runs for a
        # verdict, which is the act the flag stops, and nothing the toolkit
        # installs is registered here -- so the refusal that made the facet and
        # the install step mutually exclusive on § 2's side cannot arise.
        stated_root = entry.get(COMMAND_ROOT_REF)
        if not isinstance(stated_root, str) or stated_root in local_roots:
            stops_at_the_code_root(
                local_roots, local_runs_nothing, stated_root,
                f"{where}.{COMMAND_ROOT_REF}",
            )
            command_in(
                local_roots, stated_root, command,
                f"{where}.{COMMAND_ROOT_REF}",
            )
        collision = (
            mirrored.get((stated_root, _normalised_command(command)))
            if stated_root is None or isinstance(stated_root, str)
            else None
        )
        if collision:
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}, which {collision} already mirrors (§ 2). A local "
                "check colliding with a run the host owns asks a shared machine "
                "for an answer it already has; a command no entry mirrors is the "
                "one that must run locally, because nothing else will ever answer "
                "it.",
            )

    # § 20. The sections a body must carry beyond § 6's. Requiredness is the
    # surface's marker and answers whether the key is written; what each entry
    # has to *be* is here, as § 17's is -- and for the same stated reason: a
    # member of a list sits at no path a marker can reach, so every one of its
    # keys is held in prose there and in code here.
    body_sections = _absent_as(_get(data, "body_sections"), [])
    if not isinstance(body_sections, list):
        raise ConfigError(
            "body_sections",
            f"is {type(body_sections).__name__}, and § 20 states it as the sections a "
            "body carries beyond § 6's -- a list of entries, or `[]` where a project "
            "requires none. A shape this reader cannot walk is a gate installed over "
            "sections nobody can read.",
        )
    # ⛔ Read off the surface's own fence rather than listed here, which is the
    # division § 33's target walk already has: a key added to that fence is
    # accepted with no edit in this module, and a literal here would be a second
    # statement of the fence free to disagree with it.
    section_keys = {
        path.split(".", 1)[1]
        for path in facts["declared"]
        if path.startswith("body_sections.")
    }
    if not section_keys:
        raise ConfigError(
            "body_sections",
            "the surface declares no key under this one, so an entry could be held "
            "to nothing. § 20 states the entry's keys in a fence of its own, and a "
            "surface that has lost it is refused rather than read as permitting "
            "anything.",
        )
    places = vocabulary(facts, "body_sections.when", "where a collected step falls")
    answerers = vocabulary(
        facts, "body_sections.answered_by", "who answers a collected step"
    )
    seen_headings: dict[str, int] = {}
    for index, entry in enumerate(body_sections):
        where = f"body_sections[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating the `heading` a body "
                "spells, what `read_by` collects it, the `nothing_needed` answer that "
                "closes it, and where the step falls (§ 20).",
            )
        # ⛔ Refused with its own name, which is § 33's rule for a deploy target's
        # entry one facet over: a key this section does not declare is a fact
        # about the section that nothing reads, written where somebody would
        # expect it to be read.
        for stated_key in entry:
            if stated_key not in section_keys:
                raise ConfigError(
                    f"{where}.{stated_key}",
                    "is a key § 20 does not declare on a body section, so it is a "
                    "fact about the section that nothing reads. The keys it declares "
                    f"are: {', '.join(sorted(section_keys))}.",
                )
        for key, what in (
            ("heading", "the heading text a body spells, in the repository's language"),
            ("read_by", "what collects this section out of the change"),
            ("nothing_needed", "the answer the section carries where nothing is needed"),
        ):
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{where}.{key}",
                    f"is {value!r}; § 20 states it as {what}, written on every entry. "
                    "Written blank it reads as a key somebody set while stating "
                    "nothing, and the gate then holds a body to a heading that is "
                    "not there.",
                )
        # ⛔ Where the step falls and who answers it, each from the surface's own
        # alternation and each required of every entry -- § 33's argument for
        # `not_live`, arriving one facet over: a step whose timing nobody stated
        # is one the collector performs wherever is convenient, and a step nobody
        # classified is one it tries to perform itself, holding no credential
        # for the machine the step is about.
        for key, allowed, what in (
            ("when", places, "where the step falls against the collecting role's own act"),
            (
                "answered_by",
                answerers,
                "whether the collecting role performs the step or asks for it",
            ),
        ):
            if key not in entry:
                raise ConfigError(
                    f"{where}.{key}",
                    f"required (§ 20). It states {what}, and a project that never "
                    "looked and a project that decided read identically without it.",
                )
            if entry[key] not in allowed:
                raise ConfigError(
                    f"{where}.{key}",
                    f"is {entry[key]!r}; the surface states {' | '.join(allowed)} "
                    "(§ 20).",
                )
        # ⛔ The collision § 20 refuses, and it is keyed the way the gate reads a
        # heading: the text alone, cased however a body cases it. Two entries
        # under one heading leave every reader of the facet choosing between two
        # statements of what one section is for -- § 2's own argument for keying
        # `checks` on the workflow name, arriving at the other end of the body.
        folded = as_text(entry["heading"]).strip().casefold()
        if folded in seen_headings:
            raise ConfigError(
                f"{where}.heading",
                f"is {entry['heading']!r}, which body_sections[{seen_headings[folded]}] "
                "already states (§ 20). The section is collected by that text, so a "
                "second entry under it is two statements of what one section is for, "
                "and a gate reading either would be right.",
            )
        seen_headings[folded] = index

    _validate_declared_sections(data, facts)
    _validate_item_audience(data)
    _validate_addendum_heading(data)

    # § 18. The guard on a command the host has already run. Requiredness is the
    # surface's marker and answers whether `never_guard` is written; what these
    # three values have to *be* is here, as § 17's are.
    exempt = _absent_as(_get(data, "already_run.never_guard"), [])
    if not isinstance(exempt, list):
        raise ConfigError(
            "already_run.never_guard",
            f"is {type(exempt).__name__}, and § 18 states it as the commands this guard "
            "never refuses -- a list, or `[]` where none is exempt. A shape this reader "
            "cannot walk takes every exemption out of the guard in silence, and the guard "
            "then refuses a repair rather than a duplicated verdict.",
        )
    for index, entry in enumerate(exempt):
        if not isinstance(entry, str) or not entry.strip():
            raise ConfigError(
                f"already_run.never_guard[{index}]",
                f"is {entry!r}, which names no command (§ 18). An entry naming nothing is "
                "an exemption that matches nothing while reading as one somebody wrote.",
            )
    escape = _get(data, "already_run.escape")
    if escape is not None and (
        not isinstance(escape, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", escape)
    ):
        # ⛔ A name and never a value, which is § 14's rule at the one key on this
        # surface that names a variable outside that section: a configuration
        # carrying the value would be the leak that section exists to prevent,
        # and the value here is the person's own reason rather than a secret.
        raise ConfigError(
            "already_run.escape",
            f"is {escape!r}, which is not a variable name. § 18 states it as the name of "
            "the variable a person sets to why a refusal is stood down, and absent where "
            "there is none -- never the value, and never a phrase.",
        )
    probe = _get(data, "already_run.operational_when")
    if probe is not None and (not isinstance(probe, str) or not probe.strip()):
        raise ConfigError(
            "already_run.operational_when",
            f"is {probe!r}; § 18 states it as one command, stated whole, and absent where "
            "the host's own answer is the only one there is. Written blank it reads as that "
            "absence while looking like a probe somebody configured, and a probe that "
            "answers nothing stands every refusal down.",
        )
    setting = _get(data, "already_run.unguarded_when_set")
    if setting is not None:
        if not isinstance(setting, list) or not setting:
            raise ConfigError(
                "already_run.unguarded_when_set",
                f"is {setting!r}; § 18 states it as a list of variable names, a call "
                "setting any of which is not held to the host's runs, and omitted where "
                "none is. Written as anything else it reads as a list somebody filled in.",
            )
        for index, name in enumerate(setting):
            # ⛔ A name and never a value, as `escape` above: § 14's rule at a key
            # that names a variable, the value being the thing a configuration
            # must not carry.
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                raise ConfigError(
                    f"already_run.unguarded_when_set[{index}]",
                    f"is {name!r}, which is not a variable name (§ 18). The entry names "
                    "the variable a call sets, never what it is set to.",
                )

    # § 13. The same shape as `readiness` at the other end of the item, with one
    # thing that gate has no need of: who answers each check.
    done = _absent_as(_get(data, "done"), [])
    if not isinstance(done, list):
        raise ConfigError(
            "done", "must be a list; `[]` where the merge is the whole of it."
        )
    for index, entry in enumerate(done):
        where = f"done[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(where, "must be a mapping with a `check` and an `answered_by`.")
        library = vocabulary(facts, "done.check", "a done check")
        if "check" not in entry:
            raise ConfigError(f"{where}.check", "required (§ 13).")
        if entry["check"] not in library:
            raise ConfigError(
                f"{where}.check",
                f"is {entry['check']!r}; the surface's library is "
                f"{' | '.join(library)}.",
            )
        answerers = vocabulary(facts, "done.answered_by", "who answers a done check")
        # Stated on every check and never defaulted. A default could only be
        # `procedure`, and the configuration it would silently produce -- a check
        # only a person can answer, answered by reasoning about it -- is the one
        # failure here that reads exactly like success.
        if "answered_by" not in entry:
            raise ConfigError(
                f"{where}.answered_by",
                "required (§ 13): who answers a check is stated per check and "
                "never defaulted, because the default that reads as harmless is "
                "the one that lets a session answer a check it cannot.",
            )
        if entry["answered_by"] not in answerers:
            raise ConfigError(
                f"{where}.answered_by",
                f"is {entry['answered_by']!r}; the surface states "
                f"{' | '.join(answerers)}.",
            )
        if not entry.get("stop"):
            raise ConfigError(
                f"{where}.stop",
                "required (§ 13): a done check that fails is handed to a person "
                "in place of an answer, and one with no message hands over the "
                "failure without what it wants.",
            )
        # Every check § 13 binds to an answerer, in both directions. ⛔ Both
        # directions matter and only one of them is obvious: a machine check
        # handed to a person is the check somebody turns off, and a person's
        # check handed to the procedure is answered by reasoning about it and
        # reported green, which is the failure § 13 exists for.
        # `checklist_ticked` is bound to neither, and § 13 says why.
        #
        # ⚠️ `local` is in that map like any other check now that no entry
        # carries a command: it used to need an arm of its own because the
        # refusal read the `run` beside it, and the rule it states is the same
        # one -- a command is the procedure's to run (§ 17).
        check, answerer = as_text(entry["check"]), as_text(entry["answered_by"])
        if BOUND_ANSWERERS.get(check, answerer) != answerer:
            raise ConfigError(
                f"{where}.answered_by",
                f"is {entry['answered_by']!r} on a check § 13 binds to "
                f"`{BOUND_ANSWERERS[check]}`. A check that names its own "
                "answerer is not a project's to reassign: a machine reading "
                "handed to a person is a check that gets turned off, and a "
                "person's verification handed to the procedure is answered by "
                "reasoning about it. `checklist_ticked` is the one that may go "
                "either way, since reading whether a list is ticked can be a "
                "machine's work.",
            )

    carriers = _absent_as(_get(data, "carriers"), {})
    if not isinstance(carriers, dict):
        raise ConfigError("carriers", "must map each mapped role to its carrier.")
    # Every role's carrier comes from one set, which the surface states once, on
    # the one role its block happens to show.
    allowed = vocabulary(facts, "carriers.day_log", "a role's carrier")
    for role, carrier in carriers.items():
        if carrier not in allowed:
            raise ConfigError(
                f"carriers.{role}",
                f"is {carrier!r}; the surface allows {' | '.join(allowed)}.",
            )

    # § 6. Staging is per role, and which roles commit is read off the surface's
    # own block rather than listed here -- the derivation § 1's per-root blocks
    # already have, for the same reason: a fourth committing role is a fence edit
    # and not an edit to this module.
    committing = sorted({
        path.split(".")[2]
        for path in facts["declared"]
        if path.startswith("commit.staging.")
    })

    # § 23 first, because § 6's per-role requirement reads it: the bookkeeping
    # role's commit is a third of that role, so whether it commits at all is
    # `session.parts`'s answer and not `carriers`'s. ⛔ Read through `_absent_as`,
    # so this shape rule answers what a stated value has to be and never whether
    # the key is written -- requiredness is the surface's marker, and a work tree
    # whose surface predates the key marks nothing.
    parts = _absent_as(_get(data, "session.parts"), [])
    if not isinstance(parts, list):
        raise ConfigError(
            "session.parts",
            f"is {parts!r}; § 23 states the thirds of the bookkeeping role that "
            "run here as a list, or `[]` where the project maps no such role. A "
            "value that is not a list leaves the role running whichever thirds it "
            "reads out of it.",
        )
    if parts:
        thirds = vocabulary_list(
            facts, "session.parts", "a third of the bookkeeping role"
        )
        for part in parts:
            if part not in thirds:
                raise ConfigError(
                    "session.parts",
                    f"names {part!r}; the surface allows {' | '.join(thirds)} (§ 23).",
                )
        repeated = sorted({p for p in as_texts(parts) if parts.count(p) > 1})
        if repeated:
            raise ConfigError(
                "session.parts",
                f"names {', '.join(repeated)} more than once. It is a set: a third "
                "stated twice does not run twice (§ 23).",
            )
    if SESSION_ROLE in carriers and not parts:
        raise ConfigError(
            "session.parts",
            "is empty while `carriers` maps the role, which is a role mapped to "
            "do nothing. An empty list is how a project that maps no bookkeeping "
            "role states it, and the two read identically otherwise (§ 23).",
        )
    if parts and SESSION_ROLE not in carriers:
        raise ConfigError(
            "session.parts",
            f"states {', '.join(map(str, parts))} while `carriers` maps no "
            f"`{SESSION_ROLE}` role, so nothing runs them (§ 7). Map the role or "
            "state `[]`.",
        )

    # ⛔ Read through `_absent_as` for the reason § 23's block above is: an absent
    # block falls to the per-role requirement below, which names the role rather
    # than the block.
    staging = _absent_as(_get(data, "commit.staging"), {})
    if not isinstance(staging, dict):
        raise ConfigError(
            "commit.staging",
            f"is {staging!r}; § 6 states it per role -- one entry per role that "
            "commits, or `{}` where the project maps none of them. A single value "
            "for a project is wrong for one of any two roles that stage "
            "differently.",
        )
    # ⛔ A surface that declares the block with no role under it is refused at the
    # point of use and never on sight. `per_root` already declined the other
    # shape for this reason: a refusal on the whole surface would leave a work
    # tree whose branch predates the fence unable to read its own configuration
    # (§ 1), while a configuration that states no entry has nothing to hold.
    if staging and not committing:
        raise ConfigError(
            "commit.staging",
            f"states {', '.join(sorted(map(str, staging)))} while the surface this "
            "tree is held to declares no role under `commit.staging`, so this "
            "reader cannot tell which roles commit and would hold every entry to "
            "nothing (§ 6).",
        )
    for role in staging:
        # ⛔ Before the sort, which is where a key that is not a string arrives as
        # a traceback naming nothing -- out of the one module whose whole promise
        # is naming the key. An unquoted word that reads as a number or a boolean
        # is the shape it comes in.
        if not isinstance(role, str):
            raise ConfigError(
                "commit.staging",
                f"carries an entry keyed {role!r}, which is not a role's name. "
                f"§ 6 states the roles that commit: {' | '.join(committing)}.",
            )
    # Which roles commit *here*: mapped, and for the bookkeeping role only where
    # the commit third is one it runs. ⛔ The condition is § 6's own statement
    # about that role and is not derivable from `carriers`, which says a role is
    # mapped and nothing about which of its thirds run.
    commits_here = [
        role
        for role in committing
        if role in carriers
        and (role != SESSION_ROLE or COMMIT_THIRD in parts)
    ]
    for role in sorted(staging):
        if role not in committing:
            raise ConfigError(
                f"commit.staging.{role}",
                f"names a role that does not commit. § 6 states the roles that do: "
                f"{' | '.join(committing)}.",
            )
        if role not in carriers:
            raise ConfigError(
                f"commit.staging.{role}",
                "names a role `carriers` does not map, so nothing here ever reads "
                "it (§ 7). Map the role or drop the entry -- an unmapped role and a "
                "misspelled one read alike, and this is where they come apart.",
            )
        if role not in commits_here:
            raise ConfigError(
                f"commit.staging.{role}",
                f"states a staging mode for a commit this project never makes: "
                f"`session.parts` does not run the `{COMMIT_THIRD}` third, so that "
                "role reaches no commit here (§ 23). Drop the entry or run the "
                "third.",
            )
        # ⛔ Only the empty value, because the surface's own alternation on each
        # entry is what holds a *stated* one and the generic enum rule above
        # performs it. What that rule cannot answer is a key written with nothing
        # after it, which it reads as absent and skips -- leaving the one role
        # whose staging nobody chose looking configured.
        if staging[role] is None:
            raise ConfigError(
                f"commit.staging.{role}",
                "is written and empty, so that role's commit runs on the staging "
                "nobody chose. The surface allows "
                f"{' | '.join(vocabulary(facts, f'commit.staging.{role}', 'a staging mode'))} "
                "(§ 6).",
            )
    for role in commits_here:
        if role not in staging:
            raise ConfigError(
                f"commit.staging.{role}",
                "required: the project maps that role and it commits, so this is "
                "the staging nobody chose otherwise (§ 6).",
            )

    # § 25, whose condition is the `parts` list read above. ⛔ The requiredness is
    # a rule rather than a `# required_when` marker: that marker compares one
    # key's value against a literal, and what makes this block needed is a
    # *list's membership*, which no comparison of that shape reaches.
    #
    # ⚠️ **After § 6's block and not before it, which is ordering rather than
    # arrangement.** § 6 refuses a staging entry for a bookkeeping role whose
    # commit third does not run, and the configuration that trips it states a
    # `parts` list with neither the commit third nor the memory one -- so a § 25
    # refusal raised first would answer that configuration with the wrong key,
    # and the older rule would be left asserted by nothing.
    _memory(data, parts)

    # § 9. The streams a day is measured from, and the chat source one of them
    # reads. ⛔ Read through `_absent_as` for the reason § 23's `parts` is: this
    # answers what a stated value has to be and never whether the key is
    # written, which is the surface's marker.
    streams = _absent_as(_get(data, STREAMS_PATH), [])
    if not isinstance(streams, list):
        raise ConfigError(
            STREAMS_PATH,
            f"is {streams!r}; § 9 states the streams a day is unioned from as a "
            "list. A value that is not one leaves the role measuring whichever "
            "streams it reads out of it.",
        )
    if streams:
        # The membership is the surface's own list, read rather than listed --
        # the derivation § 23's thirds already have. ⛔ It is also the only thing
        # refusing a stream the surface has stopped stating: a member is not a
        # key, so no `# retired:` clause can reach one, and a name dropped from
        # the list above would otherwise be ignored rather than refused.
        stated_streams = vocabulary_list(facts, STREAMS_PATH, "a day-log stream")
        for stream in streams:
            if stream not in stated_streams:
                raise ConfigError(
                    STREAMS_PATH,
                    f"names {stream!r}; the surface allows {' | '.join(stated_streams)} "
                    "(§ 9). A stream the surface has stopped stating is refused "
                    "here rather than read as a stream that measures nothing.",
                )
        repeated = sorted({s for s in as_texts(streams) if streams.count(s) > 1})
        if repeated:
            raise ConfigError(
                STREAMS_PATH,
                f"names {', '.join(map(str, repeated))} more than once. It is a "
                "set: a stream stated twice is not measured twice (§ 9).",
            )
    # ⛔ Both directions of the agreement rather than one, the shape § 25's block
    # above has and for the same reason: the two fail opposite ways, and the
    # first of them -- a stream listed whose source says there is none -- reads
    # from the configuration exactly like a stream being measured.
    chat_kind = _get(data, CHAT_KIND_PATH)
    if chat_kind == NO_CHAT and CHAT_STREAM in streams:
        raise ConfigError(
            CHAT_KIND_PATH,
            f"is `{NO_CHAT}` while `{STREAMS_PATH}` names `{CHAT_STREAM}`, which "
            "is a stream with no source to read. State the kind that implements "
            f"it, or drop `{CHAT_STREAM}` from the streams (§ 9).",
        )
    if chat_kind not in (None, NO_CHAT) and CHAT_STREAM not in streams:
        raise ConfigError(
            STREAMS_PATH,
            f"does not name `{CHAT_STREAM}` while `{CHAT_KIND_PATH}` is "
            f"{chat_kind!r}, so the archive that key addresses is opened by "
            f"nothing. Add `{CHAT_STREAM}` to the streams, or state "
            f"`{NO_CHAT}` as the kind (§ 9).",
        )

    # § 8. A width is a count of columns, and absence is the answer "this
    # project does not hard-wrap" rather than a missing setting -- so the key is
    # not required, and a value that is present is held to being a positive
    # whole number. `true` is an int in Python and would otherwise resolve to a
    # width of one column.
    width = _get(data, "language.prose_width")
    if width is not None and (
        isinstance(width, bool) or not isinstance(width, int) or width <= 0
    ):
        raise ConfigError(
            "language.prose_width",
            f"is {width!r}; it takes a positive number of columns, or is absent "
            "where the project does not hard-wrap its files (§ 8).",
        )

    # § 19. Each denied call, held key by key. ⛔ Every refusal here is in the
    # permissive direction, which is the one that matters for this facet: an entry
    # a guard cannot act on is a paid command nothing ever refuses, while every
    # reader goes on reporting the guard as configured. The shape rules are here
    # for the reason § 16's and § 17's are -- requiredness is marked on the
    # surface and answers whether a key is written, and a member of a list sits at
    # no path a marker can reach.
    denied = _absent_as(_get(data, "spend_guard.deny"), [])
    if not isinstance(denied, list):
        raise ConfigError(
            "spend_guard.deny",
            f"is {denied!r}; § 19 states it as the calls that spend -- a list of "
            "entries, or `[]` where no command here spends. A shape this reader "
            "cannot walk is a guard with nothing to match, installed and silent.",
        )
    for index, entry in enumerate(denied):
        where = f"spend_guard.deny[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating at least the "
                "`command` whose invocation spends and the `reason` naming what it "
                "costs (§ 19).",
            )
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 19 states one command per entry, matched "
                "against the command position of each segment of a call. A value "
                "of another shape stands in no command position, so the entry "
                "refuses nothing while reading as a denial somebody configured.",
            )
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                f"{where}.reason",
                f"is {reason!r}; § 18 states it as what the call costs, in the "
                "project's own terms, and it is what a refusal names.",
            )
        if "args_match" in entry:
            pattern = entry["args_match"]
            if not isinstance(pattern, str) or not pattern.strip():
                raise ConfigError(
                    f"{where}.args_match",
                    f"is {pattern!r}; § 18 states it as the pattern the arguments "
                    "carry, and absent where the command alone decides. Written "
                    "blank it matches every call of that command, which is the "
                    "opposite of the narrowing it was written for.",
                )
            try:
                re.compile(pattern)
            except re.error as error:
                raise ConfigError(
                    f"{where}.args_match",
                    f"does not compile as a pattern -- {error}. ⛔ Refused rather "
                    "than left to the guard: a pattern that cannot be compiled "
                    "matches no call, so the paid command reads as denied and is "
                    "never refused (§ 19).",
                ) from None

    # § 19's launchers. ⛔ Permissive again in every refusal: an entry the parse
    # cannot act on leaves the command inside it read by no guard at all.
    launchers = _absent_as(_get(data, "command_position.launchers"), [])
    if not isinstance(launchers, list):
        raise ConfigError(
            "command_position.launchers",
            f"is {launchers!r}; § 19 states it as a list of entries, and absent where "
            "the project lists no launcher.",
        )
    listed: set[str] = set()
    for index, entry in enumerate(launchers):
        where = f"command_position.launchers[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating the `command` and what "
                "it runs (§ 19).",
            )
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 19 states one command per entry, matched against a "
                "command position.",
            )
        if command.strip() in listed:
            raise ConfigError(
                f"{where}.command",
                f"lists {command!r} a second time; § 19 lists one command once, and the "
                "entry after the first is read by nothing.",
            )
        listed.add(command.strip())
        for key in ("string_flags", "valued_flags"):
            if key not in entry:
                continue
            flags = entry[key]
            if not isinstance(flags, list) or not flags:
                raise ConfigError(
                    f"{where}.{key}",
                    f"is {flags!r}; § 19 states it as a list of flags, and absent where "
                    "there is none.",
                )
            for at_flag, flag in enumerate(flags):
                if (
                    not isinstance(flag, str)
                    or not flag.startswith("-")
                    or len(flag.split()) != 1
                    or flag != flag.strip()
                ):
                    raise ConfigError(
                        f"{where}.{key}[{at_flag}]",
                        f"is {flag!r}; § 19 states each as one word written with its "
                        "dashes. Anything else matches no word of any call.",
                    )
        operands = entry.get("operands")
        if "operands" in entry and operands not in ("command", "string"):
            raise ConfigError(
                f"{where}.operands",
                f"is {operands!r}; § 19 states `command` or `string`, and absent where "
                "its plain words are neither.",
            )
        if "string_flags" not in entry and "operands" not in entry:
            raise ConfigError(
                where,
                "states neither `string_flags` nor `operands`, so it launches nothing "
                "and reads no call (§ 19).",
            )

    review = _get(data, "context.review")
    if isinstance(review, dict):
        for key in ("every_days", "every_landings"):
            often = review.get(key)
            if key in review and (isinstance(often, bool) or not isinstance(often, int)
                                  or often <= 0):
                raise ConfigError(
                    f"context.review.{key}",
                    f"is {often!r}; § 61 states it as a positive whole number, and absent where "
                    "the default holds.",
                )
            if key in review and "absent_reason" in review:
                raise ConfigError(
                    "context.review.absent_reason",
                    f"is stated beside `context.review.{key}`; § 61 states it in their place, as "
                    "why this project runs no review. Delete whichever is not meant.",
                )
        declined_review = review.get("absent_reason")
        if "absent_reason" in review and (not isinstance(declined_review, str)
                                          or not declined_review.strip()):
            raise ConfigError(
                "context.review.absent_reason",
                f"is {declined_review!r}; § 61 states it as the sentence saying why this project "
                "runs no review.",
            )

    # § 19's other key. The bar is compared against a figure the harness states in
    # its own units, so what is refused here is a value that cannot be compared to
    # one. ⚠️ The boolean arm runs first, for the reason § 16's floor states: a
    # boolean compares equal to `1` in this language, so `true` would otherwise be
    # read as a bar of one unit.
    bar = _get(data, "spend_guard.resume_bar_usd")
    if isinstance(bar, bool):
        raise ConfigError(
            "spend_guard.resume_bar_usd",
            "is a boolean; § 19 states it as the price a resume is reported above, "
            "which is a number. A boolean compares equal to `1`, so `true` would "
            "be read as that price.",
        )
    if bar is not None and (not isinstance(bar, (int, float)) or bar < 0):
        raise ConfigError(
            "spend_guard.resume_bar_usd",
            f"is {bar!r}; § 19 states it as the price a resume is reported above, "
            "in the figure's own units, and absent where no resume is priced. A "
            "value nothing can compare to a price prices no resume while reading "
            "as a bar somebody set.",
        )

    # § 11's window threshold, a count of tokens. ⚠️ The boolean arm runs first, for the bar's
    # reason above: `true` would otherwise be read as a threshold of one token.
    save_at = _get(data, "context.window.save_at")
    if isinstance(save_at, bool) or (
            save_at is not None and (not isinstance(save_at, int) or save_at <= 0)):
        raise ConfigError(
            "context.window.save_at",
            f"is {save_at!r}; § 11 states it as the window size, in tokens, past which a session "
            "is told to save, and absent where no window is read. A value that is no positive "
            "count reads as a threshold somebody set while nothing could ever cross it.",
        )

    # And its decline, which stands in the threshold's place: both at once state two answers, and
    # a blank reason is an absence nobody decided.
    window = _get(data, "context.window")
    if isinstance(window, dict) and "absent_reason" in window:
        declined = window["absent_reason"]
        if save_at is not None:
            raise ConfigError(
                WINDOW_DECLINED,
                f"is stated beside `{WINDOW_THRESHOLD}`; § 11 states it in the threshold's place, "
                "as why this project reads no window. Delete whichever of the two is not meant.",
            )
        if not isinstance(declined, str) or not declined.strip():
            raise ConfigError(
                WINDOW_DECLINED,
                f"is {declined!r}; § 11 states it as the sentence saying why this project reads "
                "no window. A decline with no reason reads the same as a key nobody answered.",
            )

    # § 11's artifact age, a count of whole minutes. ⚠️ The boolean arm runs first, for the bar's
    # reason above: `true` would otherwise be read as an age of one minute.
    max_age = _get(data, "context.artifacts.max_age_minutes")
    if isinstance(max_age, bool) or (
            max_age is not None and (not isinstance(max_age, int) or max_age <= 0)):
        raise ConfigError(
            "context.artifacts.max_age_minutes",
            f"is {max_age!r}; § 11 states it as the age, in whole minutes, past which a save "
            "artifact no longer covers work no item holds, and absent where no stop is read. A "
            "value that is no positive whole number reads as an age somebody set while no "
            "artifact could ever be inside it.",
        )
    if max_age is not None and _get(data, "context.artifacts.carrier") == "none":
        raise ConfigError(
            "context.artifacts.max_age_minutes",
            f"is {max_age!r} under `context.artifacts.carrier: none`; § 11 reads no stop where "
            "no store is carried, since there is nowhere a save could write, so the age reads as "
            "a check somebody set while none can run.",
        )

    # § 21. The commands that open a session elsewhere, held key by key -- and
    # every refusal here is in the permissive direction, which is the one that
    # matters: an entry a guard cannot act on is a connection nothing ever puts
    # to anybody, while every reader goes on reporting the guard as configured.
    # The shape rules are here for the reason § 19's are: requiredness is marked
    # on the surface and answers whether a key is written, and a member of a list
    # sits at no path a marker can reach.
    tools = _absent_as(_get(data, "live_guard.session_tools"), [])
    if not isinstance(tools, list):
        raise ConfigError(
            "live_guard.session_tools",
            f"is {tools!r}; § 21 states it as the commands that open a session on "
            "another machine -- a list of entries, or `[]` where no command here "
            "does. A shape this reader cannot walk is a guard with nothing to "
            "match, installed and silent.",
        )
    for index, entry in enumerate(tools):
        where = f"live_guard.session_tools[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating at least the "
                "`command` that opens the session (§ 21).",
            )
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 21 states one command per entry, matched "
                "against the command position of each segment of a call. A value "
                "of another shape stands in no command position, so the entry "
                "holds nothing while reading as a guard somebody configured.",
            )
        if "valued_flags" in entry:
            flags = entry["valued_flags"]
            if not isinstance(flags, list):
                raise ConfigError(
                    f"{where}.valued_flags",
                    f"is {flags!r}; § 21 states it as the flags of that command "
                    "whose value is a separate word, as a list, and absent where "
                    "it takes none.",
                )
            for at_flag, flag in enumerate(flags):
                # ⛔ Held to being one dashed word, which is what the reading of a
                # call can act on: a flag written without its dash matches no word
                # of any call, so its value stands where the machine should be and
                # the guard reads a port or a key file as the machine it is about
                # to reach -- the failure § 21 names this key for.
                if (
                    not isinstance(flag, str)
                    or not flag.strip().startswith("-")
                    or len(flag.split()) != 1
                ):
                    raise ConfigError(
                        f"{where}.valued_flags[{at_flag}]",
                        f"is {flag!r}; § 21 states each as a flag of that command, "
                        "which is one word written with its dashes. Anything else "
                        "matches no word of any call, and then the flag's own value "
                        "is read as the machine.",
                    )
    allowlist = _get(data, "live_guard.allowlist")
    if tools and (not isinstance(allowlist, str) or not allowlist.strip()):
        # ⛔ Required where an entry is, and in prose rather than by the
        # conditional marker: that marker compares a key against a stated value,
        # and what makes this key needed is a *list with something in it*. ⚠️ The
        # refusal is about the key and not the file: a path naming no file on the
        # machine in hand is § 21's stricter-rather-than-silent case and is the
        # guard's to answer, while a project with no key at all has nowhere for
        # the names to live and no way to stop being prompted.
        raise ConfigError(
            "live_guard.allowlist",
            f"is {allowlist!r}; § 21 states it wherever `session_tools` carries an "
            "entry -- the file the machines that are not live are named in, outside "
            "every working tree. With no file to read, every name reads as live and "
            "nothing a project does clears the guard.",
        )
    local = _get(data, "live_guard.local_names")
    if local is not None and (
        not isinstance(local, list)
        or any(not isinstance(name, str) or not name.strip() for name in local)
    ):
        raise ConfigError(
            "live_guard.local_names",
            f"is {local!r}; § 21 states it as the names reached without leaving "
            "this machine, each a name, and absent where no name is read as local. "
            "A blank member matches nothing and reads as a name somebody listed.",
        )

    # § 22. The calls whose output nothing bounds, held key by key -- and every
    # refusal here is in the permissive direction, which is the one that matters:
    # an entry a guard cannot act on is a window spent on a dump nothing bounded,
    # while every reader goes on reporting the guard as configured. The shape
    # rules are here for the reason §§ 19 and 21's are: requiredness is marked on
    # the surface and answers whether a key is written, and a member of a list
    # sits at no path a marker can reach.
    unbounded = _absent_as(_get(data, "context_guard.unbounded"), [])
    if not isinstance(unbounded, list):
        raise ConfigError(
            "context_guard.unbounded",
            f"is {unbounded!r}; § 22 states it as the commands whose output "
            "nothing bounds -- a list of entries, or `[]` where no command here "
            "produces one. A shape this reader cannot walk is a guard with "
            "nothing to match, installed and silent.",
        )
    for index, entry in enumerate(unbounded):
        where = f"context_guard.unbounded[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}, and has to be a mapping stating at least the "
                "`command` whose output nothing bounds, the `reason` naming what "
                "it would put in the window, and one of `bound` or `instead` "
                "(§ 22).",
            )
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 22 states one command per entry, matched "
                "against the command position of each segment of a call. A value "
                "of another shape stands in no command position, so the entry "
                "bounds nothing while reading as a guard somebody configured.",
            )
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(
                f"{where}.reason",
                f"is {reason!r}; § 22 states it as what the unbounded call would "
                "put in the window, in the project's own terms, and it is what a "
                "refusal names.",
            )
        # ⛔ Exactly one, by § 22's own rule at those keys: with neither, the
        # entry names a call to hold and no route past it, and the refusal it
        # produces is the one § 7 says somebody edits the guard to get past;
        # with both, a rewrite and a replacement both apply and the guard would
        # have to choose which of the project's two statements to honour.
        # ⚠️ Written with a value, rather than merely present: a key written with
        # nothing after it is one a mapping carries as null, and counting it left
        # the refusal naming two keys at a project that wrote one. Found by
        # review on this change.
        written = [key for key in ("bound", "instead") if entry.get(key) is not None]
        if len(written) != 1:
            raise ConfigError(
                f"{where}.bound",
                "and `instead`: § 22 states exactly one of the two per entry, and "
                f"this one states {written or 'neither'}. A `bound` is a flag added "
                "to the arguments and an `instead` is a form the refusal names, so "
                "an entry with neither refuses a call and offers no route past it, "
                "and an entry with both states two answers to one call.",
            )
        for key in written:
            value = entry[key]
            if not isinstance(value, str) or not value.strip():
                raise ConfigError(
                    f"{where}.{key}",
                    f"is {value!r}; § 22 states `bound` as the flag and value that "
                    "bounds this command's output and `instead` as the bounded "
                    "form to run, each written out. A blank value is a rewrite "
                    "that adds nothing, or a refusal that names nothing to run.",
                )
        if "args_match" in entry:
            pattern = entry["args_match"]
            if not isinstance(pattern, str) or not pattern.strip():
                raise ConfigError(
                    f"{where}.args_match",
                    f"is {pattern!r}; § 22 states it as the pattern the arguments "
                    "carry, and absent where the command alone decides. Written "
                    "blank it matches every call of that command, which is the "
                    "opposite of the narrowing it was written for.",
                )
            try:
                re.compile(pattern)
            except re.error as error:
                raise ConfigError(
                    f"{where}.args_match",
                    f"does not compile as a pattern -- {error}. ⛔ Refused rather "
                    "than left to the guard: a pattern that cannot be compiled "
                    "matches no call, so the command reads as bounded and is "
                    "never held (§ 22).",
                ) from None
    exempt = _absent_as(_get(data, "context_guard.never_bound"), [])
    if not isinstance(exempt, list):
        raise ConfigError(
            "context_guard.never_bound",
            f"is {exempt!r}; § 22 states it as the commands this guard neither "
            "bounds nor replaces a result of -- a list of entries, or `[]` where "
            "none is exempt. A shape this reader cannot walk is an exemption "
            "nothing matches, which is the direction that costs a role the "
            "measurement it forbids truncating.",
        )
    for index, entry in enumerate(exempt):
        where = f"context_guard.never_bound[{index}]"
        if not isinstance(entry, dict):
            raise ConfigError(
                where,
                f"is {entry!r}; § 22 states each exemption as a mapping stating "
                "the `command` it exempts, with `args_match` where the command "
                "alone does not decide -- the same two keys an `unbounded` entry "
                "carries, matched the same way.",
            )
        command = entry.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ConfigError(
                f"{where}.command",
                f"is {command!r}; § 22 states one command per exemption, matched "
                "against the command position of each segment of a call. A value "
                "of another shape stands in no command position, so the exemption "
                "matches nothing while reading as one somebody stated.",
            )
        if "args_match" in entry:
            pattern = entry["args_match"]
            if not isinstance(pattern, str) or not pattern.strip():
                raise ConfigError(
                    f"{where}.args_match",
                    f"is {pattern!r}; § 22 states it as the pattern the arguments "
                    "carry, and absent where the command alone decides. Written "
                    "blank it exempts every call of that command, which for an "
                    "interpreter is a project exempting a language.",
                )
            try:
                re.compile(pattern)
            except re.error as error:
                raise ConfigError(
                    f"{where}.args_match",
                    f"does not compile as a pattern -- {error}. ⛔ Refused rather "
                    "than left to the guard: a pattern that cannot be compiled "
                    "matches no call, so the exemption reads as stated and the "
                    "role it was written for meets the guard anyway (§ 22).",
                ) from None
    limit = _get(data, "context_guard.result_limit_chars")
    if isinstance(limit, bool) or (
        limit is not None and (not isinstance(limit, int) or limit <= 0)
    ):
        # ⛔ A boolean is refused by name for the reason § 19's price key refuses
        # one: `true` compares equal to `1`, so it would be read as a limit of one
        # character and every result replaced.
        raise ConfigError(
            "context_guard.result_limit_chars",
            f"is {limit!r}; § 22 states it as the size a result is replaced above, "
            "in characters, and absent where no result is replaced. A value nothing "
            "can compare to a length replaces nothing while reading as a limit "
            "somebody set.",
        )
    sidecar = _get(data, "context_guard.sidecar_dir")
    if limit is not None and (not isinstance(sidecar, str) or not sidecar.strip()):
        # ⛔ Required where the limit is, and in prose on the surface rather than by
        # the conditional marker: that marker compares a key against a stated
        # value, and what makes this key needed is *a number being stated at all*.
        # ⚠️ The refusal is about the key and not the directory: a path that cannot
        # be written is the guard's to answer, and § 22 has it leave the result
        # whole, while a project with no key at all has nowhere for the full text
        # to go and would lose every result the arm replaced.
        raise ConfigError(
            "context_guard.sidecar_dir",
            f"is {sidecar!r}; § 22 states it wherever `result_limit_chars` is -- "
            "the directory a replaced result's full text is written to, outside "
            "every working tree. With nowhere to write it, a replacement is a "
            "result the window has lost and nothing can recover.",
        )

    # § 30 against § 23, and ⛔ **after every rule above that reads one facet,
    # rather than beside § 30's own**: a rule reading two facets each of which
    # has rules of its own answers about a configuration that may be malformed in
    # either, so it has to be refused on *that* key first. ⚠️ Which is the
    # placement rule for every cross-facet rule here and not a claim to a
    # position: the block below it reads two facets too, and each of them states
    # the constraint rather than claiming to be the last or the only one.
    # Measured by review on this change -- placed beside § 30's block it reported
    # itself instead of three of this file's own plants, two about
    # `session.parts` and one about `commit.staging`.
    #
    # ⚠️ The direction is `queue_position`'s and not § 4.7's: the pair is refused,
    # while a commit third with no exempt class is the ordinary configuration and
    # no finding. Found by review, which loaded the pair and got an `exempt`
    # verdict for a change no role could then commit.
    if _get(data, EXEMPT_CLASSES_PATH) and not _contains(
        _absent_as(_get(data, "session.parts"), []), COMMIT_THIRD
    ):
        raise ConfigError(
            EXEMPT_CLASSES_PATH,
            f"states a class while `session.parts` runs no `{COMMIT_THIRD}` third. "
            "§ 30 makes that third the one role an exempt change runs at all, so "
            "this pair exempts a change from every role in the loop and leaves "
            "nothing to commit it. Run the third, or state no class.",
        )

    # §§ 15 and 16's stated absences against § 2's list, and ⛔ **placed under the
    # same constraint the rule above states**: it reads a facet and `host.checks`,
    # each of which has rules of its own, so a configuration malformed in either
    # is refused on *that* key first. The walk is `mirrored_runs`' rather than a
    # second reading of the facet, two walks of one list being two readings
    # allowed to disagree about what the project wrote.
    #
    # ⚠️ The rule is about what the entry's **command** answers about and never
    # about the entry: the comparison a facet states has no subject under its own
    # absence, so a run of it exits neither green nor red and the entry is a red
    # check by construction -- while the same script under `--self-test` holds
    # the shipped carrier against its own planted violations and answers about
    # the carrier instead. § 15 states the split and § 16 cites it.
    #
    # ⛔ The flag is read off the **call that names the carrier** and never off
    # the string, which is what `_segments` and `_asserts_itself` exist for:
    # measured by review, `--self-testing` as a substring and `--self-test` in a
    # different command of a chain each exempted an entry running the plain
    # carrier, and `--self` -- which the carriers accept -- was refused.
    for facet, script in sorted(ABSENT_FACET_CARRIERS.items()):
        if _get(data, f"{facet}.carrier") != "none":
            continue
        for record in mirrored_runs(data):
            # ⚠️ Both spellings, because § 1's `invoke` form makes the command as
            # written and the command as it runs two different strings: held on
            # one of them, a root whose form wraps the script exempts it.
            # ⛔ And the two are read **together** rather than one refusing on its
            # own -- measured by review, a root whose `invoke` supplies the flag
            # was refused on the command as written while the command that ran
            # asserted the carrier, which is the permitted pairing.
            calls = [
                call
                for spelling in (as_text(record["normalised"]), as_text(record["runs_normalised"]))
                for call in _carrier_calls(spelling, script)
            ]
            if not calls:
                continue
            if any(_asserts_itself(word) for call in calls for word in call):
                continue
            raise ConfigError(
                "host.checks",
                f"states {record['mirrored_by']} mirroring "
                f"{record['normalised']!r} while `{facet}.carrier` is `none`. That "
                f"command answers about this project's own subject for a facet "
                f"stating it has none, so it reports no subject and exits neither "
                f"green nor red -- a red check by construction (§ 15). Delete the "
                f"entry, state the facet it holds, or mirror the same script under "
                f"`{ASSERTS_ITSELF}`, which answers about the carrier rather than "
                f"about this tree and is permitted beside the absence.",
            )

    _validate_performance(data, facts)

    # § 54, and ⛔ **last**: whether the facet must be stated turns on every
    # command the configuration carries, so each of those is held to its own
    # shape first, and a project with a malformed entry hears about that entry
    # rather than about a key it will have to state anyway.
    _validate_type_check(data)


def surface_for(skills_root: str = ".") -> str:
    """The surface a project's configuration is held to (§ 1).

    The installed plugin's copy, except where the skills root carries a copy of
    its own -- a project that *ships* this surface rather than only consuming it.
    Then that one is read, because the configuration and the surface are two
    halves of one statement and the half under work is the one in the tree.

    ⛔ The case this exists for is a work tree, and it is a correctness
    requirement rather than a convenience. A harness serves the plugin from one
    installed path, which is a checkout of the integration branch; a role runs in
    a tree whose branch is somewhere else. Holding that tree's configuration to
    the installed branch's surface refuses it for every key the branch has not
    caught up to yet, and what it costs is not a message: a key newly marked
    `# required` makes the configuration unreadable in every tree cut before it,
    and the guards that read a configuration to decide what to hold then hold
    every command to nothing, in a project that has configured them.

    ⚠️ It is the *surface* that moves and never the configuration. A project's
    facts are read where `load` finds them and nowhere else: a tree carries the
    configuration under work, so reading some other tree's would discard the
    statement the branch is making -- the mirror of the failure above, and the
    reason the skills root is still the only place a configuration is looked for.

    ⛔ An adopter is the same failure with nothing to fall back to, and reading
    this test as an exemption for one misses that. A project that consumes the
    plugin carries no surface, so there is nothing for this to find and the
    installed copy is read -- at whatever commit that checkout stands on.
    Carrying no surface is therefore the exposure and not the exemption: marking
    one key required makes an adopter's configuration unreadable the instant the
    commit lands, with no install step run and no session restarted, and the
    guards then hold every command there to nothing. ⚠️ What a change marking a
    key required owes those configurations is stated by § 1's *The surface is
    resolved beside the configuration*, since no check in this repository can
    reach a file in another one. The two answers coincide for the shipping
    project's own primary checkout, that root and the installed path being the
    same directory.
    """
    own = os.path.join(skills_root or ".", PLUGIN_IN_REPO, "config", "schema.md")
    return own if os.path.isfile(own) else SURFACE


def configured(skills_root: str = ".") -> bool:
    """Whether this project states a configuration at all.

    The question a hook carrier asks before it acts: a hook is addressed by an
    event rather than by an invocation, so it fires in every project the install
    reaches, including the ones that have never adopted this toolkit.

    ⛔ **It answers nothing about whether that configuration loads.** A file that
    is there and does not resolve is the project's own statement, badly written,
    and a carrier reading values out of one reports that rather than going quiet
    -- which is why this is a question of its own and not `load`'s boolean form.

    ⛔ The same path `load` resolves, and no walk up the tree: where a project's
    configuration lives is one statement, and a carrier searching upwards would
    act on a parent project's facts in a directory that states none. ⚠️ A hook
    asks `hook_root` first, which is the one bounded exception and lives there
    rather than here, so a role asking this question is never answered upwards.
    """
    return os.path.isfile(os.path.join(skills_root or ".", CONFIG_PATH))


PROJECT_DIR_VARIABLE = "CLAUDE_PROJECT_DIR"
"""The harness's statement of the directory a session was opened on (§ 7)."""


def hook_root(cwd: str | None, project_dir: str | None = None) -> str:
    """The directory a hook resolves the configuration under, for one event.

    The rule is § 7's, at *A hook in a project that states no configuration*,
    and is not restated here beyond what the code needs to be read: the
    directory the event names where it states a configuration; else, where that
    directory lies at or under the session's project directory, the nearest
    directory between the two that states one; else the event's directory
    unchanged, so the caller finds none and is silent.

    ⛔ **The project directory is the harness's statement, never derived.** It
    is the variable the harness hands every hook and holds fixed for the
    session, while the event's `cwd` follows every `cd` the session's shell
    makes, so a guard reading `cwd` alone holds a merge typed after
    `cd <subdirectory>` to nothing. `project_dir` is the parameter a suite
    states it through; omitted, the variable is read.

    ⛔ **Never above it.** The walk ends at the project directory inclusive, so
    no event is answered with the facts of a project the session was not opened
    on, and a directory outside the project directory is answered exactly as it
    was before this existed. ⚠️ Nearest rather than the project directory
    itself, because a work tree under the managed root sits inside it and states
    its own configuration: a subdirectory of that tree is the tree's, not the
    checkout's.
    """
    here = cwd or "."
    if configured(here):
        return here
    stated = os.environ.get(PROJECT_DIR_VARIABLE) if project_dir is None else project_dir
    if not stated:
        return here
    try:
        top, at = os.path.realpath(stated), os.path.realpath(here)
        if os.path.commonpath([top, at]) != top:
            return here
    except (OSError, ValueError):
        return here
    while at != top:
        parent = os.path.dirname(at)
        if parent == at:
            return here
        at = parent
        if configured(at):
            return at
    return here


STOP_LIMIT = 400
"""How much of a refusal the answer a guard sends carries (§ 19)."""

REFUSAL_PREFACE = "What the reader stopped on first:"
"""How a guard introduces `refusal_text` in the answer it sends (§ 19)."""

INERT_CITATION = "schema § 19 → How often a configuration that does not resolve is reported"
"""The subsection `inert_report` cites, and the one that states its cadence."""


def why_refused(skills_root: str = ".") -> str:
    """The reader's own first stop on this project's configuration, or nothing.

    What a carrier that cannot read a configuration tells whoever is reading.
    The guard holds the call to nothing either way, and the difference between
    a message that is noise and one somebody can act on is whether it names the
    key: the guard has just asked this reader, which knows, and the answer was
    thrown away. The measurement is § 1's, at *The surface is resolved beside
    the configuration*, and is not restated here.

    ⛔ **The first stop, and not a diagnosis.** `validate` walks in its own
    order, so a configuration with more than one fault answers with whichever
    the walk reached first: a stub stating `roots` as a list answers about a
    required key nobody wrote. A caller may present this as the reader's stop
    and never as *the* repair.

    ⚠️ The empty string means there is nothing to report -- the configuration
    resolves, or the project states none at all. ⛔ The second of those is asked
    here rather than inferred from a non-empty answer: a root that never adopted
    the toolkit refuses with a *not found* of its own, and a caller phrasing
    that as a fault would report one against a project that configured nothing.
    """
    return read_or_why(skills_root)[1]


def read_or_why(skills_root: str = ".") -> tuple[Config | None, str]:
    """The configuration, or the reader's first stop on it -- one load either way.

    ⛔ What a guard calls, and the reason it is a pair rather than two
    questions: a caller that asked `load` and then asked `why_refused` would
    resolve the whole surface twice. Measured on this repository's own surface,
    four hundred kilobytes of it, at tens of milliseconds a load -- in each of
    the hook processes one command starts. The arm that needs the answer is the
    arm that already holds the exception.
    """
    root = skills_root or "."
    if not configured(root):
        return None, ""
    try:
        return load(root, check_paths=False), ""
    except ConfigError as error:
        return None, refusal_text(error)
    except Exception as error:  # noqa: BLE001 -- any failure is the answer here
        return None, refusal_text(error)


def refusal_text(error: BaseException) -> str:
    """One refusal, as the answer a guard sends may carry it.

    ⛔ Cut, and the bound is what a first pass got wrong by measuring too
    narrowly. A `ConfigError` is authored prose and the YAML parser truncates
    its own snippet -- but dozens of this reader's refusals interpolate the
    project's stated value verbatim, so one mistyped long scalar answers with
    that scalar, measured at fifty thousand characters. ⚠️ Which is not a
    message at any cadence, so the cut stands on that scalar alone and not on
    how often the answer carrying it is sent -- which `inert_report` below makes
    once a session. ⚠️ The key is at the head of every stop, so a cut takes the
    explanation and never the name.

    ⛔ One implementation, because the four guards that send such a message
    would otherwise each carry the cut and the class prefix, and four copies of
    a rule disagree the first time one of them is reworded.
    """
    flat = " ".join(str(error).split())
    said = flat if isinstance(error, ConfigError) else f"{error.__class__.__name__}: {flat}"
    return said if len(said) <= STOP_LIMIT else said[:STOP_LIMIT].rstrip() + " […]"


def session_store(what: str) -> str:
    """Where this machine keeps one kind of per-session state, by name.

    ⛔ Derived, never configured, and derived in one place: § 22's re-read ledger
    and § 19's one-answer-per-session claim are two names under one store, and a
    second copy of *where this machine keeps per-session state* drifts the first
    time either moves.

    ⚠️ Under the harness's own store for this plugin where it hands one over, and
    a temp directory otherwise -- which does not survive a reboot, and for state
    scoped to a session that is the wanted behaviour rather than a cost, a
    session not surviving one either.
    """
    import tempfile  # noqa: PLC0415 -- deliberately not at module load, per `_yaml`

    stated = os.environ.get("CLAUDE_PLUGIN_DATA")
    if isinstance(stated, str) and stated.strip():
        return os.path.join(stated.strip(), what)
    return os.path.join(tempfile.gettempdir(), f"mjolnir-{what}-{os.getuid()}")


def said_once(session: str, fact: str) -> bool:
    """Whether to say `fact` to this session -- true exactly once per pair (§ 19).

    ⛔ **A claim taken by creating a file that must not already exist**, never a
    read followed by a write: the guards on one event run concurrently, each in
    a process of its own, so a reader-then-writer has all of them find nothing
    and each decide it is first. That is the four messages this exists to
    replace, arriving on the first call rather than on every one.

    ⚠️ **Keyed on the fact and not on the session alone.** A key written and the
    reader then stopping on the *next* one is news, so what is said once is each
    stop rather than the first stop only.

    ⛔ **Both ways of not knowing answer yes.** An event naming no session has
    nothing to key a claim on, and a store this cannot write to has nowhere to
    keep one; saying it twice is the direction this facet fails in everywhere
    else, and silence is the one answer a guard may not produce.

    ⛔ **Which is why the store is created in a step of its own**, rather than
    in the same arm as the claim: *the file is already there* is the one
    `OSError` that means *said*, and `makedirs` raises exactly it where the
    store's own path is taken by a file — so one arm over both calls read a
    store nobody can create as a fact already stated, and silenced the session
    for good. ⚠️ Found by review on this change, reproduced with a file written
    at the store's path.

    ⚠️ **Nothing prunes it, which is a property of what it holds** rather than an
    omission: one empty file per session that had an unresolvable configuration,
    against the re-read ledger's one per file a session reads.
    """
    if not session.strip():
        return True
    import hashlib  # noqa: PLC0415 -- deliberately not at module load, per `_yaml`

    where = session_store("said")
    keyed = hashlib.sha256(f"{session.strip()}\x00{fact}".encode("utf-8")).hexdigest()[:24]
    try:
        os.makedirs(where, exist_ok=True)
    except OSError:
        return True
    try:
        claim = os.open(
            os.path.join(where, f"{keyed}.said"),
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
    except FileExistsError:
        return False
    except OSError:
        return True
    os.close(claim)
    return True


def said_while(session: str, fact: str, holds: bool) -> bool:
    """Whether to say `fact` to this session: once each time it comes to hold (§ 11).

    ⛔ **Once per condition, never once per session**, which is what separates this from
    `said_once`: a condition that holds, stops holding and holds again is news the second time.
    So the claim is a marker created exclusively while `holds`, and a call where it does not hold
    removes it -- the next time it holds is told again.

    ⛔ **Every way of not knowing answers yes where it holds**, for `said_once`'s reason: an event
    naming no session, a store that cannot be created or written. Where it does not hold the
    answer is always no, whether or not the marker could be removed.

    ⚠️ Nothing prunes it: one empty file per session per condition holding.
    """
    if not session.strip():
        return holds
    import hashlib  # noqa: PLC0415 -- deliberately not at module load, per `_yaml`

    where = session_store("said-while")
    keyed = hashlib.sha256(f"{session.strip()}\x00{fact}".encode("utf-8")).hexdigest()[:24]
    path = os.path.join(where, f"{keyed}.holds")
    if not holds:
        try:
            os.unlink(path)
        except OSError:
            pass
        return False
    try:
        os.makedirs(where, exist_ok=True)
    except OSError:
        return True
    try:
        claim = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    except OSError:
        return True
    os.close(claim)
    return True


def said_anew(session: str, about: str, fact: str) -> bool:
    """Whether to say `fact` to this session: true unless it was last said `about` (§ 18).

    ⛔ **What was said last, and never everything said so far**, which is what
    separates this from `said_once`: an answer that changes and then changes
    back is news both times, so one remembered value per subject is the whole
    state and a set of them would swallow the return.

    ⚠️ **Keyed on the session and the subject together**, so two sessions, or
    one session asking about two subjects, do not silence each other's first
    answer.

    ⛔ **Every way of not knowing answers yes**, for `said_once`'s reason: an
    event naming no session, a store that cannot be created, read or written.
    Saying it twice is noise, and silence is the one answer a guard may not
    produce. ⚠️ Two calls of one session answered at the same instant may both
    read nothing and both speak, which is that same direction.

    ⚠️ Nothing prunes it: one short file per session per subject, rewritten in
    place where the answer changes.
    """
    if not session.strip():
        return True
    import hashlib  # noqa: PLC0415 -- deliberately not at module load, per `_yaml`

    where = session_store("said-last")
    keyed = hashlib.sha256(f"{session.strip()}\x00{about}".encode("utf-8")).hexdigest()[:24]
    stated = hashlib.sha256(fact.encode("utf-8")).hexdigest()
    path = os.path.join(where, f"{keyed}.last")
    try:
        os.makedirs(where, exist_ok=True)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as handle:
                if handle.read() == stated:
                    return False
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(stated)
    except OSError:
        return True
    return True


def inert_report(session: str, stop: str) -> Block:
    """The one answer a session gets where its configuration does not resolve.

    ⛔ **One sentence for every guard that reads the configuration**, which is
    `refusal_text`'s reason one level up: the four composed their own, each
    carrying a prefix and a citation of its own and one of them carrying no
    citation at all, and four near-identical sentences for one fact also leave
    whoever reads them to work out that they add up to all of them.
    ⛔ **It names that set and does not list it** -- a list written here is a
    list the next guard is missing from, with nothing to report the omission.

    ⛔ **And one answer per session rather than per call** (§ 19). `stop` is the
    tail the caller's own reader composed, the preface and the reader's first
    refusal, so the message is the whole of what is said once and the claim is
    keyed on all of it.

    ⚠️ The empty answer means *already said* and never *nothing to say*: the
    guard returning it lets the call through exactly as the speaking arm does.
    """
    said = (
        "The project's configuration could not be read, so every guard that reads it is "
        "inert but for the refusal of a merge: each other call here is held to nothing and "
        "proceeds unguarded. Said once for this "
        f"session rather than on every call. ({INERT_CITATION}){stop}"
    )
    return {"systemMessage": said} if said_once(session, said) else {}


def load(skills_root: str = ".", *, check_paths: bool = True) -> Config:
    """Resolve a project's configuration relative to its skills root.

    `check_paths` tests that the configured `code` root exists. A role leaves it
    on: a fresh clone of an outer repository does not contain the inner one, and
    proceeding from there addresses the wrong repository having done something
    plausible first. The examples are shapes rather than projects, so
    `_config_suite.py` turns it off for them.
    """
    surface = surface_for(skills_root)
    with open_surface(surface) as handle:
        facts = surface_facts(handle.read())

    path = os.path.join(skills_root, CONFIG_PATH)
    if not os.path.exists(path):
        raise ConfigError(
            CONFIG_PATH,
            f"not found under the skills root {os.path.abspath(skills_root)!r}. "
            "A project states its facts there, relative to the skills root, and "
            "the path is not configurable.",
        )
    with open(path, encoding="utf-8") as handle:
        data = _load_yaml(handle.read(), CONFIG_PATH)
    if not isinstance(data, dict):
        raise ConfigError(CONFIG_PATH, "is empty or is not a block of keys.")

    return _resolve(
        data, skills_root, facts, check_paths, os.path.abspath(path), surface
    )


def load_text(text: str, skills_root: str, *, check_paths: bool = False,
              private_layer: Block | None = None) -> Config:
    """Resolve a configuration already in hand. Used to load the examples.

    `private_layer` is § 28's file handed in rather than read, which is what a
    writer reading back an edit it has not written yet needs.
    """
    surface = surface_for(skills_root)
    with open_surface(surface) as handle:
        facts = surface_facts(handle.read())
    data = _load_yaml(text, CONFIG_PATH)
    if not isinstance(data, dict):
        raise ConfigError(CONFIG_PATH, "is empty or is not a block of keys.")
    return _resolve(data, skills_root, facts, check_paths, None, surface,
                    private_layer=private_layer)


def _resolve(
    data: Block,
    skills_root: str,
    facts: Facts,
    check_paths: bool,
    source: str | None = None,
    surface: str | None = None,
    *,
    private_layer: Block | None = None,
) -> Config:
    # § 28's named blocks, before anything else reads the configuration: every
    # rule below then holds a block exactly as it holds one the tracked file
    # states, which is what one resolver means.
    data, blocks = _with_private_blocks(data, skills_root, facts, private_layer)
    roots, collection = _code_roots(data, facts)

    # ⛔ One view per root, each resolved and validated as a configuration of one
    # repository -- so every rule below is enforced per root without being
    # written twice, and the two forms § 1 states differ in `_code_roots` alone.
    # ⚠️ The single form's view shares this dict rather than copying it: a
    # project with one code repository is then not merely validated the same way
    # but reading the same object, which is what makes *unchanged* a property
    # rather than a claim.
    views: dict[str, Config] = {}
    # ⛔ Complete before the first view is validated, rather than accumulated as
    # the loop runs. It is what decides whether a refusal names the entry a
    # person would write the key in, and a set still filling up would answer
    # that differently for the first root than for the last -- the first one's
    # missing slug reported at the project's path and the second one's at its
    # own, for one defect written twice.
    overridden: set[str] = {"roots.code"} if collection else set()
    # The block names each entry states, kept beside `overridden` and ⛔ not
    # folded into it: this set is read only to place a refusal **on a block**,
    # while `overridden` decides which project-level reads are refused. Folded,
    # an entry stating `host:` would make every `host.kind` read a stop, which
    # is the one answer § 1 says a project with two roots does still have.
    stated_blocks: dict[str, set[str]] = {key: set() for key in roots}
    if collection:
        for key in roots:
            for name in facts.get("per_root") or ():
                entry = _get(data, f"roots.code.{key}.{name}")
                if _contains(_get(data, f"roots.code.{key}") or {}, name):
                    stated_blocks[key].add(name)
                # ⚠️ A block that is one value rather than a mapping crosses at
                # its own path: there are no keys under it to name, so the thing
                # a project-level read of it would have to answer for is the
                # block. Iterating it instead raised for `True` and read a
                # string one character at a time, which is the same defect
                # `_merged` above carries the other half of.
                if isinstance(entry, dict):
                    overridden.update(f"{name}.{stated}" for stated in entry)
                elif entry is not None:
                    overridden.add(name)

    # ⛔ Read off the data as stated, before the first view is filled: the views share every
    # block no root narrows, so the first one's defaults would read as stated to the rest.
    project_defaulted = frozenset(path for path in facts["defaults"] if not _has(data, path))

    for key, root in roots.items():
        if collection:
            view = dict(data)
            view["roots"] = {**as_block(data.get("roots")), "code": root["path"]}
            for name, block in root.items():
                if name != "path":
                    view[name] = block
        else:
            view = data
        defaulted = frozenset(
            path for path in project_defaulted
            if path.partition(".")[0] not in stated_blocks[key] or not _has(view, path))
        for path, value in facts["defaults"].items():
            _set_default(view, path, value)
        try:
            # ⛔ The workflow names are computed from the whole configuration
            # and handed in, rather than read out of the view: § 31's facet is
            # the project's and `host` is a root's, so a view-local reading
            # would refuse a suite naming a sibling root's workflow.
            validate(view, facts, _workflows_anywhere(data, facts))
            unread = _resolve_unread(view, facts)
        except ConfigError as error:
            if not collection:
                raise
            # The key a view refuses on is that root's, so the refusal names
            # where a person would write it rather than a path the file does not
            # carry. ⚠️ A key no root states for itself keeps its own path: the
            # project's own block is where it is written and where it is missing
            # from, so rewriting that one would send a reader to an entry that
            # was never its home.
            at = error.key
            if at == "roots.code":
                at = f"roots.code.{key}.path"
            elif any(
                at == stated or at.startswith(f"{stated}.") for stated in overridden
            ) or at in stated_blocks[key]:
                # ⚠️ The second arm is the block itself, which the first cannot
                # reach: an entry stating a block with nothing readable in it
                # contributes no child path to `overridden`, so a refusal on the
                # block kept the project's path and sent a reader to a key their
                # entry is where it is written. Measured on a command-root block
                # written blank.
                at = f"roots.code.{key}.{at}"
            raise ConfigError(at, str(error).partition(": ")[2]) from None
        views[key] = Config(
            view, skills_root, facts, source, surface, root_key=key
        )
        views[key].unread = unread
        views[key].defaulted = defaulted
        # A view is the whole of its own answer, so it reports itself as the one
        # root there is. ⛔ Without this a root resolved by name reports no root
        # at all, which is the one output § 1 forbids: a role names the
        # repository its configuration addresses before it acts.
        views[key].views = {key: views[key]}

    # § 4.7, after every view and before the paths are tested: the rules turn on
    # how many roots there are, which no view can see.
    _code_root_facet(data, roots)
    # § 1's command roots, beside it and for the same reason: the name rule
    # compares what two code roots declare, and § 17's list is the project's.
    _command_root_facet(data, roots)
    # § 33's own reference into those roots, after it rather than inside it: the
    # requiredness turns on the root count like § 4.7's above, and every
    # reference it resolves is against the one root an entry names rather than
    # against the union the facet before it reads § 17's list through.
    _deploy_root_facet(data, roots)
    _performance_root_facet(data, roots)
    # § 4.8, beside it and for the mirror of its reason: the rules turn on which
    # of the facet's two forms is written, whose keys sit one level deeper than
    # any absolute path in `validate` reaches.
    groupings = _grouping_facet(data, facts)

    config = Config(
        data, skills_root, facts, source, surface, views=views, overridden=overridden
    )
    # ⚠️ The single form's view is this same dict, already resolved, so the
    # record is carried over from the views rather than read again off a value
    # that is now the default; the collection form's dict is still as stated.
    config.unread = {
        path: value for each in views.values() for path, value in each.unread.items()
    }
    config.unread.update(_resolve_unread(data, facts))
    config.defaulted = project_defaulted
    config.groupings = groupings
    config.private_blocks = blocks
    for each in views.values():
        each.groupings = groupings
        each.private_blocks = blocks
    # § 54's condition, its tree half: Python the project's own hooks and skills
    # run is counted as a command calling Python, read under the skills root
    # where the harness keeps both. ⛔ Only on a load that reads the tree: the
    # examples are shapes, and a configuration in hand describes no tree.
    if check_paths and _get(data, TYPE_CHECK_KEY) is None:
        in_tree = tree_python(skills_root)
        if in_tree:
            raise ConfigError(
                TYPE_CHECK_KEY,
                "is not stated, and the project's own hooks or skills run Python "
                f"({in_tree[0]}). State the checker that code is held to, "
                f"`{TYPE_CHECK_CARRIER}: {TYPE_CHECK_CHECKER}` with an entry under "
                f"`{TYPE_CHECK_CHECKERS}`, or the opt-out, `{TYPE_CHECK_CARRIER}: none` "
                "with an `absent_reason`. Leaving the key unwritten is not the "
                "opt-out (§ 54).",
            )
    for key, each in views.items():
        if check_paths and not os.path.isdir(each.code_root):
            raise ConfigError(
                "roots.code" if not collection else f"roots.code.{key}.path",
                f"names {each.code_root!r}, which does not exist. A skill stops "
                "here rather than proceeding -- a fresh clone of an outer "
                "repository does not contain the inner one.",
            )
        # § 1's command roots, held to the same test and only where a root is
        # stated as a directory. ⛔ A root reached through an `invoke` form alone
        # is **unestablished** rather than missing: it can be a path inside a
        # running container, which no test here can reach and which it would be
        # wrong to call absent.
        if not check_paths:
            continue
        for name, root in command_roots(each.data).items():
            stated = root.get("path")
            if stated is None:
                continue
            at = os.path.normpath(os.path.join(each.code_root, str(stated)))
            if not os.path.isdir(at):
                raise ConfigError(
                    f"{COMMAND_ROOTS}.{name}.path"
                    if not collection
                    else f"roots.code.{key}.{COMMAND_ROOTS}.{name}.path",
                    f"names {at!r}, which does not exist. § 1 holds a command "
                    "root stated as a path to existing exactly as the code root "
                    "above is held: a role stops and names the root rather than "
                    "running the command at the code root, where the project may "
                    "have said no command is valid at all.",
                )
    return config


# --- § 40's directories that outlive a checkout ------------------------------
#
# ⛔ § 40's list, held once here: the key, the carrier that decides whether anything reads it, and
# the words under which it is read.
OUTLIVING_DIRECTORIES = (
    ("ordering.record.dir", "ordering.record.carrier", ("document", "grouping")),
    ("memory.store", "memory.carrier", ("path",)),
    ("day_log.destination.out_dir", "day_log.destination.kind", ("file",)),
)

# What each offered directory ends in, so that two stores never share one.
OFFERED_LEAF = {
    "ordering.record.dir": "ordering",
    "memory.store": "memory",
    "day_log.destination.out_dir": "day-log",
}

# The harness's own names: what relocates its configuration directory, that directory's name under
# a home, and the per-project store inside it. A convention of the harness, and no path on
# anybody's machine.
HARNESS_CONFIG_DIR = "CLAUDE_CONFIG_DIR"
HARNESS_DIR = ".claude"
HARNESS_STORE = "projects"

# A folder named for an absolute path, whose separators the harness writes as `-`: a leading `-`,
# or a drive letter and two.
_ENCODED_CHECKOUT = re.compile(r"^(-|[A-Za-z]--)")

# A shell variable as `expandvars` leaves it when the environment does not set it.
_UNEXPANDED = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?")

ARTIFACTS_DIR = "context.artifacts.dir"


if TYPE_CHECKING:
    from typing import Protocol

    class _Stores(Protocol):
        """What `run_record_store` reads off any configuration: one key, and its code root.

        ⚠️ `skills_root` and `views` are read where the object carries them, so a carrier's
        stand-in stating neither still resolves against its one code root.
        """

        @property
        def code_root(self) -> str: ...

        def get(self, path: str, default: Value = None) -> Value: ...


def artifact_store(configuration: _Stores) -> str | None:
    """The store `context.artifacts.dir` names, expanded and absolute, or None where none is stated.

    ⛔ **The one expansion of the key** (§ 11): `run_record_store` reads it for a run's records and
    `save_store` for the artifacts a save writes, which answers a default where this answers None. `~` and shell variables are expanded, a
    variable the environment does not set is refused rather than left as a directory named for it,
    and a relative value is relative to the skills root (§ 1), never to wherever the process
    stands. Whether a run record may be written there is `run_record_store`'s question, not this.
    """
    stated = configuration.get(ARTIFACTS_DIR)
    if stated is None or (isinstance(stated, str) and not stated.strip()):
        return None
    if not isinstance(stated, str):
        raise ConfigError(
            ARTIFACTS_DIR,
            f"is {stated!r}, which is not a directory. § 11 states this key as the store's "
            "address, and an address is written as a string.",
        )
    expanded = os.path.expanduser(os.path.expandvars(stated.strip()))
    unexpanded: list[str] = _UNEXPANDED.findall(expanded)
    if unexpanded:
        raise ConfigError(
            ARTIFACTS_DIR,
            f"is {stated!r} and names {', '.join(sorted(set(unexpanded)))}, which the "
            "environment this role runs in does not set. The role's own command expands a "
            "variable (§ 11), so an unset one is a store with no address -- never a directory "
            "of that name.",
        )
    if not os.path.isabs(expanded):
        skills_root: object = getattr(configuration, "skills_root", None)
        base = skills_root if isinstance(skills_root, str) and skills_root else configuration.code_root
        expanded = os.path.join(os.path.abspath(base), expanded)
    return os.path.normpath(os.path.abspath(expanded))


def run_record_store(configuration: _Stores) -> str:
    """The directory a carrier writes a run's own records into, expanded and checked (§ 11).

    ⛔ **The one resolution of `context.artifacts.dir` for a record a command writes**, shared by
    the deploy run and the live data step. ⛔ Not for a record a merge, a review or a later leg is
    held to -- a ledger, a bundle, research, a critic's record and the rest `_record_store.HELD`
    names: those are the clone's, kept by `_record_store.record_store`, which reads this directory
    only to move what an earlier version left here (§ 11). The reader stores the value as written
    and the role's own command expands it (§ 11), so each carrier expanding it for itself is what
    let one of them expand `$VAR` and not `~` and write its records under a literal `./~` inside
    the code root.

    - Absent ⇒ the system temporary directory, which is where these records went before.
    - `~` and shell variables are expanded; a variable the environment does not set is refused
      rather than left as a directory named for it.
    - Relative is relative to the skills root (§ 1), never to wherever the process stands.
    - ⛔ A directory inside any code root this configuration names, the real path compared on both
      sides as § 26's file destination does for the day log, is **not written into**: the records
      go to the system temporary directory instead, the same answer an absent store gets. A run
      record is process state rather than a plan, so inside a repository it dirties the tree the
      target's own `clean` condition reads and is a `git add -A` away from a commit. ⚠️ Not a
      refusal, because § 11 makes a committed in-tree store legal for the plans it holds, and a
      project in that shape would otherwise have no way to run a background deploy or a live data
      step at all. The fallback is a function of the configuration alone, so every session and
      every tree of the project resolves the same directory.
    """
    resolved = artifact_store(configuration)
    if resolved is None:
        return tempfile.gettempdir()
    stated_views: object = getattr(configuration, "views", None)
    views: dict[object, object] = stated_views if isinstance(stated_views, dict) else {}
    roots: list[str] = []
    for view in views.values():
        root: object = getattr(view, "code_root")
        if isinstance(root, str):
            roots.append(root)
    roots = roots or [configuration.code_root]
    real = os.path.realpath(resolved)
    for root in (os.path.realpath(root) for root in roots):
        if real == root or real.startswith(root + os.sep):
            return tempfile.gettempdir()
    return resolved


# Where save artifacts go when `context.artifacts.dir` states none: under the clone's common git
# directory, beside `mjolnir/records` and `mjolnir/plans` (§ 11).
SAVE_STORE_DEFAULT = os.path.join("mjolnir", "artifacts")


def common_directory(root: str, timeout: float | None = None) -> str | None:
    """The clone's common git directory, absolute and real, or None where `root` is in no repository.

    ⛔ `--git-common-dir`, never `--git-path`: in a linked tree the latter resolves under that
    tree's own administrative directory, which is removed with the tree. Every tree of one clone
    answers the same directory. `timeout` bounds the git call for a hook that has a budget, and a
    call that runs past it answers None.
    """
    import subprocess  # noqa: PLC0415 -- read only where no store is stated

    try:
        read = subprocess.run(
            ["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, check=False, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = read.stdout.splitlines()
    if read.returncode != 0 or len(lines) != 1 or not lines[0].strip():
        return None
    return os.path.realpath(lines[0].strip())


def save_store(configuration: _Stores) -> str | None:
    """The directory save artifacts are written into and read from, absolute (§ 11).

    ⛔ **The one resolution of the save store**, read by `save_owed.py`, by `compaction.py` and,
    through `--facets context`'s `artifact_store`, by the roles that write or read a save — none
    of which expands `context.artifacts.dir` on its own.

    - Not `carrier: file` ⇒ None: no store is carried.
    - A stated `dir` ⇒ `artifact_store`'s expansion of it, unchanged: § 11 makes the store the
      project's configuration, so a stated value is never overridden.
    - Absent ⇒ `SAVE_STORE_DEFAULT` under the common git directory of the skills root, or of the
      code root where the skills root is in no repository, which survives a reboot, names no
      environment variable and is the same from every tree of the clone. Neither in a
      repository is a `ConfigError` naming both: `to_dict` reports it as a null
      `artifact_store.path` with an `unavailable` entry, and setup asks for the directory.

    ⚠️ Not `run_record_store`: a run's process records keep their own resolution, which still
    answers the system temporary directory where `dir` is absent.
    """
    if configuration.get("context.artifacts.carrier") != "file":
        return None
    stated = artifact_store(configuration)
    if stated is not None:
        return stated
    skills_root: object = getattr(configuration, "skills_root", None)
    bases = [base for base in (skills_root, configuration.code_root)
             if isinstance(base, str) and base]
    for base in bases:
        common = common_directory(base)
        if common is not None:
            return os.path.join(common, SAVE_STORE_DEFAULT)
    raise ConfigError(
        ARTIFACTS_DIR,
        f"is not stated, and neither the skills root nor the code root ({bases!r}) is in a git "
        "repository, so the default store under the clone's common git directory has no "
        "address. State the directory (§ 11).",
    )


def derived_by_the_harness(stated: str) -> bool:
    """Whether a stated directory is inside the harness's per-project store (§ 40).

    ⛔ **Recognised and never composed.** Two readings: the form, which holds for another account's
    home as well as this one's, and the harness's own root where the shell states a relocated one.
    Both are asked of the path as written and of what it resolves to, a link being one more way
    to arrive there.
    """
    expanded = os.path.expanduser(os.path.expandvars(stated.strip()))
    relocated = (os.environ.get(HARNESS_CONFIG_DIR) or "").strip()
    stores = []
    if relocated:
        store = os.path.join(os.path.expanduser(relocated), HARNESS_STORE)
        stores = [os.path.normpath(store), os.path.realpath(store)]
    for path in (os.path.normpath(expanded), os.path.realpath(expanded)):
        parts = path.replace(os.sep, "/").split("/")
        for at in range(len(parts) - 2):
            if (parts[at:at + 2] == [HARNESS_DIR, HARNESS_STORE]
                    and _ENCODED_CHECKOUT.match(parts[at + 2])):
                return True
        if any(path.startswith(store + os.sep) for store in stores):
            return True
    return False


def offered_directory(key: str, repo: str | None) -> str:
    """A directory for one of § 40's keys that names no account and no checkout.

    ⚠️ `~` is expanded by whatever reads the key, so the text written is the same on every machine.
    """
    named = str(repo or "").strip().strip("/") or "<the project's name>"
    return "/".join(("~", ".local", "state", "mjolnir", named, OFFERED_LEAF[key]))


def facts_for(path: str) -> list[str]:
    with open_surface(SURFACE) as handle:
        return surface_facts(handle.read())["enums"].get(path, [])


"""How a plant breaks a valid example: handed the parsed document, it returns the broken one."""


"""(label, the key the refusal must name, the keyword overrides that break a fixture)."""


# --- entry point -----------------------------------------------------------


def _parse_readings(pairs: list[str]) -> dict[str, str]:
    """`NAME=OUTCOME` pairs, as `--reading` hands them, into one mapping.

    ⛔ A pair with no `=`, an empty name, or one name handed twice is refused:
    two outcomes for one check leave which of them governs undefined.
    """
    readings: dict[str, str] = {}
    for pair in pairs:
        name, sep, outcome = pair.rpartition("=")
        name = name.strip()
        if not sep or not name:
            raise ConfigError(
                f"deploy.{ADVANCE_REQUIRES}",
                f"was handed {pair!r} as a reading; the form is NAME=OUTCOME (§ 33).",
            )
        if name in readings:
            raise ConfigError(
                f"deploy.{ADVANCE_REQUIRES}",
                f"was handed {name!r} twice; one check has one outcome (§ 33).",
            )
        readings[name] = outcome.strip()
    return readings


def _parse_steps(pairs: list[str]) -> dict[str, str]:
    """`NAME=OUTCOME` pairs, as `--step` hands them, into one mapping.

    ⛔ The same refusals as `_parse_readings`, said about a step: two outcomes for
    one step leave where the sequence stopped undefined.
    """
    outcomes: dict[str, str] = {}
    for pair in pairs:
        name, sep, outcome = pair.rpartition("=")
        name = name.strip()
        if not sep or not name:
            raise ConfigError(
                f"deploy.{AFTER_VERIFIED}",
                f"was handed {pair!r} as a step's outcome; the form is NAME=OUTCOME (§ 33).",
            )
        if name in outcomes:
            raise ConfigError(
                f"deploy.{AFTER_VERIFIED}",
                f"was handed {name!r} twice; one step has one outcome (§ 33).",
            )
        outcomes[name] = outcome.strip()
    return outcomes


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    no_check_paths: bool
    root: str | None
    root_for: list[str] | None
    facets: list[str] | None
    person_for: str | None
    route_for: list[str] | None
    classification_for: list[str] | None
    open_questions: bool
    commitment: bool
    grouping_default: bool
    grouping: str | None
    from_value: str | None
    given: str | None
    exempt_for: list[str] | None
    commit_rule_for: list[str] | None
    on_branch: str | None
    ahead: list[str] | None
    of_kind: str | None
    command: str | None
    command_root: str | None
    deploy_target: str | None
    choose: list[str] | None
    grouping_value: str | None
    tier: str | None
    against_target: str | None
    advance_for: str | None
    reading: list[str]
    after_verified_for: str | None
    deployed_commit: str | None
    step: list[str]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Read a project's configuration, once, for every role.",
    )
    parser.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to. Defaults to the "
        "working directory, which § 1 states is the skills root; pass it to "
        "address a project the role is not standing in",
    )
    parser.add_argument(
        "--no-check-paths",
        action="store_true",
        help="resolve without testing that the configured code root exists",
    )
    named = parser.add_mutually_exclusive_group()
    named.add_argument(
        "--root",
        help="the named code root to resolve, where § 1's collection carries "
        "several. Omitted, the whole configuration is reported and a fact "
        "stated per root is reported per root",
    )
    named.add_argument(
        "--root-for",
        nargs="+",
        metavar="VALUE",
        help="what the item carries on § 4.7's carrier -- every label on it, the "
        "named field's value, or its title -- resolved to the one root it "
        "names. A root named by none of them, or by two, is a stop",
    )
    parser.add_argument(
        FACETS_ARGUMENT,
        nargs="+",
        metavar="FACET",
        help="the facets a role reads, by their top-level key (§ 7). Prints the "
        "identity fields, those facets resolved, the `unavailable` entries about "
        f"them, and every other facet under `{NOT_REQUESTED}`. The configuration "
        "is still resolved and validated whole. A name the surface declares as no "
        "facet is a stop. Omitted, the whole configuration is printed, which is a "
        "person's view and never a role's opening",
    )
    parser.add_argument(
        "--person-for",
        metavar="ROLE",
        help="the role whose holder to look up in § 27's map, printed with the "
        "pointer and the key it was read through. Every failure is a stop: a "
        "project with no map, an unreadable pointer and a role the map does not "
        "name are each reported, and none of them answers with whoever is "
        "running this",
    )
    parser.add_argument(
        "--route-for",
        nargs="+",
        metavar="VALUE",
        help="every label the item carries and its type, held against § 7's "
        "routes. Prints the carrier the work is handed to and what routed it, or "
        "that no route matches. Two routes naming different carriers, and a "
        "carrier that is not where its kind puts it, are each a stop",
    )
    parser.add_argument(
        "--classification-for",
        nargs="*",
        metavar="LABEL",
        help="every label one item carries, held against § 4.9's closed set: "
        "holds, refused with each problem named, none where the project states "
        "no set, or unstated where it writes no facet",
    )
    parser.add_argument(
        "--open-questions",
        action="store_true",
        help="§ 5's open questions: whether the filing role asks or files an item "
        "marked, and under `file_marked` the label it sets -- the one "
        "`label_absent` entry's -- with where the questions are written",
    )
    parser.add_argument(
        "--commitment",
        action="store_true",
        help="§ 4.2's commitment: each carried value the gate commits an item "
        "with, its writer and where that writer came from, and the move into the "
        "`ready` status with its own writer. The gating role writes what reads "
        "`procedure` and reports every other writer by name",
    )
    parser.add_argument(
        "--grouping-default",
        action="store_true",
        help="the grouping one item goes into under § 4.8: the value given, else "
        "the project's stated map from `--from-value`, else `ask`. Prints which "
        "of the three it was and the rule where a map answered",
    )
    parser.add_argument(
        "--grouping",
        metavar="NAME",
        help="which grouping `--grouping-default` asks about, where the project "
        "carries several",
    )
    parser.add_argument(
        "--from-value",
        metavar="VALUE",
        help="the item's value of the facet the grouping's default is mapped from, "
        "as handed or as already on the item -- never derived (§ 4.6)",
    )
    parser.add_argument(
        "--given",
        metavar="VALUE",
        help="the grouping given on the request, which wins over the map",
    )
    parser.add_argument(
        "--exempt-for",
        nargs="+",
        metavar="PATH",
        help="the change's own files, repository-relative, held against § 30's "
        "classes. Prints the verdict, every class that matched, the branch an "
        "exempt change is committed to and the paths that fell outside every "
        "class. ⛔ No count of anything is read: a change wholly inside a class "
        "is exempt at one line and at two hundred files alike",
    )
    parser.add_argument(
        "--commit-rule-for",
        nargs="+",
        metavar="PATH",
        help="a commit's staged paths, repository-relative, held against § 6's "
        "`commit.branch_rules` for the branch `--on-branch` names. Prints the "
        "verdict, the paths to commit and every path the branch does not admit",
    )
    parser.add_argument(
        "--on-branch",
        metavar="BRANCH",
        help="the branch the commit lands on, for `--commit-rule-for`",
    )
    parser.add_argument(
        "--ahead",
        nargs="*",
        metavar="PATH",
        help="every path the branch's unpushed commits already carry, for "
        "`--commit-rule-for` on a branch whose rule keeps commits local; given "
        "with no path where nothing is unpushed",
    )
    parser.add_argument(
        "--of-kind",
        metavar="KIND",
        help="what the change is, for a § 30 class that states `kinds`. Omitted, "
        "a class that states them is left unanswered rather than defaulted either "
        "way, and `loop_exempt.borderline` says who answers it",
    )
    parser.add_argument(
        "--command",
        metavar="COMMAND",
        help="a command to resolve against § 1's command roots. Prints what to "
        "run, the directory to run it in, and whether that directory is there -- "
        "⛔ a root reached through an `invoke` form alone is reported "
        "unestablished rather than absent, and a role that cannot reach it names "
        "the root rather than running at the code root",
    )
    parser.add_argument(
        "--command-root",
        metavar="NAME",
        help="which of § 1's command roots `--command` runs in. Omitted, the "
        "command runs at the code root -- and a code root stating "
        f"`{CODE_ROOT_RUNS_NOTHING}: true` makes that omission a stop rather "
        "than an answer",
    )
    parser.add_argument(
        "--deploy-target",
        metavar="TARGET",
        help="one of § 33's deploy targets, resolved as a run would invoke it: the "
        "command and where it runs, or the workflow, the ref and every input, with "
        "each choice, the value taken and any warning declared for it",
    )
    parser.add_argument(
        "--choose",
        action="append",
        metavar="NAME=VALUE",
        help="a value for one of that target's choices, repeated per choice and per "
        "value where a choice may take several. One the target does not allow is a "
        "stop. A choice left out takes its default",
    )
    parser.add_argument(
        "--grouping-value",
        metavar="VALUE",
        help="the grouping's own value the go names, for `--deploy-target` and "
        "`--after-verified-for`: placed wherever a command of the target states "
        "{deploy:grouping}. A target scoped to no grouping, or a value that is not "
        "one plain word, is a stop",
    )
    parser.add_argument(
        "--tier",
        metavar="TIER",
        help="the § 31 tier to report: every suite classified under it, what each "
        "needs, who stands its dependency up, whether it starts itself, the "
        "criterion its cases are chosen by and whether anything holds that "
        "criterion, the targets it is refused on, and where its verdict comes "
        "from. ⛔ A suite stating no source is reported as **no answer** and "
        "never as green, and a tier the project does not state is reported as a "
        "tier with nothing to lack rather than as one that passed",
    )
    parser.add_argument(
        "--against-target",
        metavar="TARGET",
        help="one of § 33's deploy targets, by the name that facet keys it on: "
        "every suite `--tier` reports comes back with whether this target "
        "refuses it, which is the reading the reviewing role performs its § 31 "
        "refusal on. ⛔ A name no `deploy` entry states is a stop and never an "
        "answer of not-refused",
    )
    parser.add_argument(
        "--advance-for",
        metavar="TARGET",
        help="one of § 33's deploy targets: whether the outcomes handed by "
        "`--reading` hold the advance of its batch. Prints every check, its "
        "outcome, whether the target requires it, and which hold. ⛔ A required "
        "check handed no outcome is `unread` and holds, never passed",
    )
    parser.add_argument(
        "--reading",
        action="append",
        default=list[str](),
        metavar="NAME=OUTCOME",
        help="one check's outcome for `--advance-for`, repeated per check: the "
        "name is the tier's or the reading's, and the outcome one of "
        f"{' | '.join(ADVANCE_OUTCOMES)}",
    )
    parser.add_argument(
        "--after-verified-for",
        metavar="TARGET",
        help="one of § 33's deploy targets: the steps it runs once its "
        "verification is clean, in order and resolved -- each command with the "
        "commit and the choices placed, where it runs, and who performs it. "
        "Clean is `--advance-for`'s verdict over the same `--reading` outcomes, "
        "and a verification holding the advance runs no step. With `--step`, "
        "where the sequence stopped and what the deploy left standing",
    )
    parser.add_argument(
        "--deployed-commit",
        metavar="SHA",
        help="the commit the deploy serves, for `--after-verified-for`",
    )
    parser.add_argument(
        "--step",
        action="append",
        default=list[str](),
        metavar="NAME=OUTCOME",
        help="one performed step's outcome for `--after-verified-for`, repeated "
        f"per step: one of {' | '.join(STEP_OUTCOMES)}",
    )
    args = parser.parse_args(argv, namespace=_Arguments())

    try:
        config = load(args.skills_root, check_paths=not args.no_check_paths)
        if args.root:
            config = config.root(args.root)
        elif args.root_for:
            config = config.root_for(args.root_for)
        # ⛔ After the root narrowing and not instead of it: § 27's map is the
        # project's rather than a root's, so either form resolves it, and a role
        # that has narrowed to a root still asks the same question.
        answer = config.person_for(args.person_for) if args.person_for else None
        # ⛔ After the root narrowing for § 27's reason: § 7's routes are the
        # project's rather than a root's.
        if args.route_for:
            answer = config.route_for(args.route_for)
        if args.classification_for is not None:
            answer = config.classification_for(args.classification_for)
        # The project's, for § 27's reason above: statuses and the work-item
        # facets are not stated per root.
        if args.commitment:
            answer = config.commitment()
        # The project's, for § 27's reason above: the gate is not stated per root.
        if args.open_questions:
            answer = config.open_questions()
        if args.grouping_default:
            answer = config.grouping_default(
                args.grouping, from_value=args.from_value, given=args.given
            )
        elif args.grouping or args.from_value or args.given:
            raise ConfigError(
                f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
                "cannot be asked about with no `--grouping-default`: `--grouping`, "
                "`--from-value` and `--given` are that question's inputs (§ 4.8).",
            )
        # ⛔ After the root narrowing for § 27's reason one argument up: § 31's
        # facet is the project's rather than a root's, so either form resolves
        # it and a role that has narrowed to a root asks the same question.
        if args.tier:
            answer = config.tier(args.tier, args.against_target)
        elif args.against_target:
            raise ConfigError(
                "test_tiers.tiers.refused_on",
                "cannot be asked about a target with no tier named: § 31 states "
                "the refusal per suite, so a target alone asks which of nothing "
                "is refused. Pass `--tier` with it, or read the targets this "
                "project states out of the report this run prints without either.",
            )
        # ⛔ After the root narrowing for § 27's reason, and ⚠️ **the kind is
        # read whether or not it was given**: a run that passed paths and no
        # kind is asking the question § 30's third verdict answers, so dropping
        # the argument would turn an unanswered class into a silent *not
        # exempt* -- the safe-looking reading that drops the exemption a project
        # configured.
        # ⛔ After the root narrowing, and that is the facet's own rule rather
        # than this parser's order: § 1's command roots belong to one code root,
        # so a project with several resolves the code root first and a read made
        # at the project level is refused by `get` rather than answered from the
        # first of them.
        if args.command:
            answer = config.command(args.command, args.command_root)
        elif args.command_root:
            raise ConfigError(
                COMMAND_ROOT_REF,
                "names a root with no command to run in it: § 1 states the root "
                "a *command* runs in, so a name alone asks nothing. Pass "
                "`--command` with it, or read the roots this project declares "
                "out of the report this run prints without either.",
            )
        if args.after_verified_for:
            if args.advance_for or args.deploy_target:
                raise ConfigError(
                    f"deploy.{AFTER_VERIFIED}",
                    "is asked about on its own: `--after-verified-for` reads the "
                    "advance verdict and resolves the target itself (§ 33).",
                )
            answer = config.after_verified(
                args.after_verified_for,
                _parse_readings(args.reading),
                args.choose,
                args.deployed_commit,
                _parse_steps(args.step) if args.step else None,
                args.grouping_value,
            )
        elif args.step or args.deployed_commit:
            raise ConfigError(
                f"deploy.{AFTER_VERIFIED}",
                "cannot be asked about with no target named: § 33 states the steps "
                "after a verification per target. Pass `--after-verified-for`.",
            )
        elif args.advance_for:
            answer = config.advance(args.advance_for, _parse_readings(args.reading))
        elif args.reading:
            raise ConfigError(
                f"deploy.{ADVANCE_REQUIRES}",
                "cannot be asked about an outcome with no target named: § 33 "
                "states which checks an advance rests on per target, so a reading "
                "alone holds nothing. Pass `--advance-for` with it.",
            )
        if args.deploy_target and not args.after_verified_for:
            # ⛔ The repository is the entry's own fact, so a root handed over
            # beside the target is a second answer to it.
            if args.root or args.root_for:
                raise ConfigError(
                    f"deploy.{DEPLOY_CODE_ROOT}",
                    "is the target's own statement of its repository (§ 33), so a "
                    "root is not passed beside `--deploy-target`.",
                )
            if args.command:
                raise ConfigError(
                    "deploy.command",
                    "is the target's own statement of what it runs (§ 33), so a "
                    "command is not passed beside `--deploy-target`.",
                )
            answer = config.deploy_target(
                args.deploy_target, args.choose, args.grouping_value
            )
            # ⛔ This answer is what the go shows and what is run, so a command
            # left unfilled is a stop here rather than a command handed on (§ 33).
            if answer["grouping_unhanded"]:
                raise ConfigError(
                    f"deploy[{args.deploy_target}].command",
                    f"places {{deploy:{BATCH_GROUPING}}} and no grouping value was "
                    "handed over (§ 33). Pass `--grouping-value` with the value the go "
                    "names.",
                )
        elif args.choose and not args.after_verified_for:
            raise ConfigError(
                "deploy.choices",
                "cannot be chosen with no target named: § 33 states a choice per "
                "target. Pass `--deploy-target` with it.",
            )
        elif args.grouping_value is not None and not args.after_verified_for:
            raise ConfigError(
                "deploy.grouping",
                "was handed a value with no target named: § 33 places a grouping "
                "value per target. Pass `--deploy-target` with it.",
            )
        if args.commit_rule_for:
            if args.on_branch is None:
                raise ConfigError(
                    BRANCH_RULES_PATH,
                    "cannot be asked about a commit with no branch: a rule is chosen "
                    "by the branch the commit lands on. Pass `--on-branch`.",
                )
            answer = config.commit_rule_for(
                args.commit_rule_for, args.on_branch, args.ahead
            )
        elif args.on_branch is not None or args.ahead is not None:
            raise ConfigError(
                BRANCH_RULES_PATH,
                "cannot be asked about a branch or unpushed paths with no staged "
                "path. Pass "
                "`--commit-rule-for` with the commit's paths.",
            )
        if args.exempt_for:
            answer = config.exempt_for(args.exempt_for, args.of_kind)
        elif args.of_kind:
            raise ConfigError(
                EXEMPT_CLASSES_PATH,
                "cannot be asked about a kind with no changed path: § 30 holds a "
                "class's `paths` against every file a change touches, so `--of-kind` "
                "alone would answer about a change this run cannot see. Pass "
                "`--exempt-for` with the change's files.",
            )
        # ⛔ After every question and after the root narrowing: a scope narrows the
        # report a role opens on, so beside a question it would narrow nothing and
        # is refused rather than silently dropped (§ 7).
        if args.facets is not None:
            if answer is not None:
                raise ConfigError(
                    FACETS_ARGUMENT,
                    "narrows the report a role opens on, and a question prints its "
                    "own answer instead. Ask the question without it (§ 7).",
                )
            answer = config.scoped(args.facets)
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    if answer is not None:
        print(json.dumps(answer, indent=2, ensure_ascii=False, sort_keys=False))
        return 0
    print(json.dumps(config.to_dict(), indent=2, ensure_ascii=False, sort_keys=False))
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
