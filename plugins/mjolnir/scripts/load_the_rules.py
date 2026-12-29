#!/usr/bin/env python3
"""Put the rules nothing mechanical reads into the session, before anything is written.

Some of the surface's rules are held by being known rather than by a check --
`schema.md § 8 -> The reply to the person running a role` states that of the
register, `§ 8 -> Where the item stands, said before anything else` of the lines
a reply opens with, `§ 8 -> What a reply says below the opening, and where the
rest goes` of the parts that follow them, `§ 11 -> A citation of this surface is read through its
reader` of how a citation is followed, `§ 11 -> Reads that do not depend on each other go in one
request` of how calls are issued, `§ 59 -> A preference the person states up front, and where it
goes` of where a preference a person states is kept, and `§ 10 -> What a session standing in a
tree can run` of the shell a pinned session runs commands in. A rule enforced by being known has
to actually be known, so this is what makes it so: a hook that reads each
subsection's own table out of the surface and hands it to the session as
context, on the event that opens a session and again on the one that puts a
session into a tree. While a session holds an item, the names of the lines a
reply opens with are also said again before it replies, on the event a prompt or
a background task's notification fires and after a compaction.

⛔ **No table is copied here, and neither are its column headings.** A second
statement of a rule in this file would be the defect the repository exists to
delete, and it would drift the first time somebody edited a row. What is written
here is where to find each table, one sentence of framing per rule, and how to
render it.

⚠️ **Why these events and not the one that holds the reply afterwards.** Three
channels measured, each with a random token no session could otherwise know. A
`Stop` answer's `systemMessage` never enters the writer's request, so a register
reported after the fact changed no text at all (2026-10-20). A `SessionStart`
answer's `additionalContext` is named back exactly by the session it opens
(2026-10-20). A `PostToolUse` answer's `additionalContext`, matched on the tool
that enters a tree, is named back by the session that just entered one
(2026-10-24). A `UserPromptSubmit` answer's `additionalContext`, and that of a
`SessionStart` a compaction fires, inside a turn or between two, are named back by
the reply that follows (2026-12-29). The channel that reaches the writer before the
writing is the only one that can carry a rule, and these are it.

⛔ **A rule scoped to the tree is handed again at the moment the session enters
one, and the claim that said it could not be is the defect this corrects.** *A
session that enters a tree fires no event this hook can answer* was asserted
rather than measured, and it is false: entering is a **tool call**, so
`PostToolUse` matching it fires then, and the payload carries the tree in `cwd`
and in `tool_response.worktreePath`. ⚠️ **`WorktreeCreate` is not the carrier**,
measured the same day: that event fires, but `additionalContext` is not a valid
shape in its output and the invalid answer **failed the worktree creation
outright**, leaving the session in the checkout -- a hook that loads a rule must
not be able to stop the work -- and its payload predates the tree in any case.
`CwdChanged` did not fire on entering one at all.

⚠️ **What the correction is worth, read out of this project's own session store.**
Twenty-five sessions were handed the tree rule before this change and **not one
of them was standing in a tree when it arrived**; nineteen of the twenty-four
that were not the probe session the table was measured in still had a call
refused as unverifiable in their tree, 52 refusals in all, each session's first
one 134 to 1,030 transcript entries after the rule and after the session had
entered a tree.

⛔ **One call does not hand over every rule: the session-opening event registers this script once
per scope.** The harness carries one hook's context whole up to `DELIVERED_WHOLE` characters and
past it saves the text to a file and shows the session a preview of about 2,000, so what a call
prints is not what a session reads. The limit is each registration's own and not the event's, so
the answer to a scope that outgrows it is another registration, never a shorter rule.

⚠️ **Every rule still reaches every session of a project that states a
configuration, including the ones the tree rule is not live for yet.** What the
standing decides is the sentence the table arrives under and never whether it
arrives: a session launched already in a tree is told the rule is live there, a
session in none is told what makes it live, and a tree this file cannot
recognise -- a project whose trees are not git worktrees at all -- falls to the
second of those rather than to silence.

⛔ **Fails open, and silently.** A session is not the place to report that a
document could not be parsed: the cost of saying nothing is a session that
writes to its own judgement, which is what every session before this one did,
while the cost of failing loudly is a hook that interrupts a person's work over
a file they may be mid-edit on. ⚠️ What covers the silence is the gate: this
script's own run asserts every table is found and every row of each reaches the
context.

⛔ **And where the project states no configuration, the one message the surface
permits an unconfigured project is written here** -- `schema.md § 7 -> A hook in
a project that states no configuration`, which states that the invitation is the
whole of what such a project gets and that every other carrier is silent in it.
This is the carrier for that message because it answers the event the exception
is scoped to, and for no other reason: the rules below are not loaded there, a
project that configures nothing having adopted no procedure to be held to.

Usage:
    load_the_rules.py              read a hook payload on stdin, answer on stdout with every
                                   rule its event carries
    load_the_rules.py --scope <always|stated|tree>
                                   the same, with that scope's rules alone; the invitation to
                                   an unconfigured project is the `always` call's
    load_the_rules.py --remind     read a hook payload on stdin, answer with the names of the
                                   lines a reply opens with where the session holds an item;
                                   silent, and exit 0, on anything it cannot read
    load_the_rules.py --self-test  assert each table is read out of the surface, that
                                   every row reaches the context, that the tree rule
                                   arrives live where the session is standing in a tree
                                   and pending where it is not, that an unconfigured
                                   project is invited and handed no rule, that the
                                   carrier registers this script on both the event that
                                   opens a session, once per scope, and the one that enters
                                   a tree, and that each registration's context is one the
                                   harness delivers whole; and that the reminder reaches
                                   each moment, says nothing where none is due, copies no
                                   line and blocks nothing
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import IO, TYPE_CHECKING, Callable, Optional, Protocol

if TYPE_CHECKING:
    from _values import Block, Value


class Reader(Protocol):
    """What this script asks of the configuration reader beside it.

    ⚠️ A protocol the reader's module satisfies, rather than the module's own
    type, because the module is imported only where it can be found at all.
    """

    CONFIG_PATH: str
    EXAMPLES: str

    def configured(self, skills_root: str = ".") -> bool: ...

    def hook_root(self, cwd: str | None, project_dir: str | None = None) -> str: ...

    SKILL_FILE: str

    def role_text(self, directory: str) -> str: ...

    def probe_follows_a_move(
        self, text: str, phrase: str, probe: Callable[[str], bool]
    ) -> tuple[bool, bool]: ...

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "rule"

# --- where the rules live --------------------------------------------------

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))

# The subsections whose tables this reads, by the anchors the code host would
# give their headings. Grammar: a heading may be reworded without touching this
# script only if its anchor survives, which is the bargain every citation of the
# surface already makes.
#
# ⛔ `lead` and the codas are the only prose here, and each says what the table
# cannot say about itself -- that it is procedure, which of its rows is held by
# something other than the reader, and whether it is live where the session is
# standing right now. None of them restates a row.
#
# `scope` is where the rule is live, and it decides both which event hands the
# rule over and which coda it arrives under:
#
#   ALWAYS  live from the moment the session opens; one coda, `live`
#   STATED  live like ALWAYS, in a registration of its own, since one call carrying both
#           would pass what the harness delivers whole
#   TREE    live only while the session stands in its own tree; `live` names the
#           tree it is standing in, `pending` says what would make it live
ALWAYS = "always"
STATED = "stated"
TREE = "tree"
SCOPES = (ALWAYS, STATED, TREE)
SCOPE_FLAG = "--scope"

# The longest context of one hook the harness puts into the window whole. Measured on
# 2026-12-22 on Claude Code 2.1.355: 10,000 characters arrived whole and 10,001 arrived as a
# saved-output notice, counted in characters and not bytes, and two registrations of 6,000 on
# one event both arrived. ⛔ It asserts delivery and is no size budget: a registration past it
# is split into two, and no rule is shortened to fit.
DELIVERED_WHOLE = 10_000

# What every role's own file cites rather than restates: the lines a reply opens
# with, the parts that follow them, and what a pass does where it needs a go or
# meets a held resource. ⛔ The first two are also rules handed to the session
# below, so each anchor is written once.
POSITION_ANCHOR = "where-the-item-stands-said-before-anything-else"
PARTS_ANCHOR = "what-a-reply-says-below-the-opening-and-where-the-rest-goes"
ASKS_AND_WAITS_ANCHOR = "a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out"

# The register table's row for text a session writes between tool calls (#784). It is
# a row like any other, so the loop over every row already carries it; it is named so
# the self-test can say that this rule, and not merely a row count, reaches a session.
REGISTER_ANCHOR = "the-reply-to-the-person-running-a-role"
REGISTER_CITATION = "schema § 8 → The reply to the person running a role"
BEFORE_THE_REPLY = "Before the reply"

# How independent reads are issued (#861), named so the self-test can say that this rule, and
# not merely a row count, reaches the call that opens a session.
TOGETHER_ANCHOR = "reads-that-do-not-depend-on-each-other-go-in-one-request"

RULES: list[dict[str, str]] = [
    {
        "anchor": REGISTER_ANCHOR,
        "citation": REGISTER_CITATION,
        "scope": ALWAYS,
        "lead": (
            "The register every reply you write in this session is held to ({citation}); its "
            "last row alone is about text written before the reply. It is procedure: nothing "
            "configures it and no check reads it — it holds because you have read it."
        ),
        "live": (
            "One property is also held by a check, being an act rather than prose: a reply "
            "naming work the turn does not do is handed back for the work — under the item "
            "held, by reopening the one that landed, or as a new item only where the session "
            "has had none — or the one question that blocks it, never for a rewrite."
        ),
    },
    {
        "anchor": POSITION_ANCHOR,
        "citation": "schema § 8 → Where the item stands, said before anything else",
        "scope": ALWAYS,
        "lead": (
            "The position statement every reply a role writes opens with ({citation}): the "
            "lines of the table below, in its order, each written as the line's name, a colon "
            "and its content. It is procedure, and it is this table's to state — no role's own "
            "file carries the lines. ⛔ Two replies open without it: the restoring role's, where "
            "the session holds no item (schema § 24 → What a person needs to choose the work, "
            "and where the rest is kept), and the answer to a side question. {side_question}"
        ),
        "live": (
            "After the lines a reply states the item's goal in a sentence or two, the outcome, "
            "then what the person must decide. Where `Current step`'s brackets name the person "
            "or a resource another tree holds, read schema § The loop → A go is asked for in "
            "the pass, and a wait is waited out, before the first reply."
        ),
    },
    {
        "anchor": PARTS_ANCHOR,
        "citation": "schema § 8 → What a reply says below the opening, and where the rest goes",
        "scope": ALWAYS,
        "lead": (
            "The parts a reply is made of below its opening, and the form of each ({citation}). "
            "It is procedure, and it is this table's to state — no role's own file carries the "
            "forms. A role writes the parts its pass has and no others."
        ),
        "live": (
            "What separates the notes from the record, and the record's three places, are in "
            "the same subsection: read them before the first reply. ⛔ The restoring role's "
            "record is in none of the three: its carrier writes a file (schema § 24 → What a "
            "person needs to choose the work, and where the rest is kept)."
        ),
    },
    {
        "anchor": "a-citation-of-this-surface-is-read-through-its-reader",
        "citation": "schema § 11 → A citation of this surface is read through its reader",
        "scope": ALWAYS,
        "lead": (
            "How every citation of the surface a role's file or a document carries is read in "
            "this session ({citation}). It is procedure, and the surface is the one file a "
            "role never opens whole."
        ),
        "live": (
            "The table is the rule and nothing else. `surface.py` sits beside the `config.py` "
            "whose absolute path every role's file names, and it takes the skills root as "
            "`--root`. The whole command here is `{surface_command}`; once the session enters a "
            "tree, `--root` is that tree."
        ),
    },
    {
        "anchor": TOGETHER_ANCHOR,
        "citation": "schema § 11 → Reads that do not depend on each other go in one request",
        "scope": ALWAYS,
        "lead": (
            "How the calls of this session are issued ({citation}). It is procedure: every "
            "request carries the whole window again, so reads issued one at a time pay for it "
            "once each."
        ),
        "live": (
            "It holds for every read of the session, whichever role is running and where none "
            "is. A role's own file names the calls its steps issue together."
        ),
    },
    {
        "anchor": "a-preference-the-person-states-up-front-and-where-it-goes",
        "citation": "schema § 59 → A preference the person states up front, and where it goes",
        "scope": STATED,
        "lead": (
            "Where a preference the person states on how things are built is kept, whichever "
            "role is running and where none is ({citation}). It is procedure, and it holds "
            "because you have read it."
        ),
        "live": (
            "Before writing one, read that subsection: `{surface_command}` with the citation "
            "`schema/65-s59-the-practices-a-projects-software-is.md"
            "#a-preference-the-person-states-up-front-and-where-it-goes`."
        ),
    },
    {
        "anchor": "what-a-session-standing-in-a-tree-can-run",
        "citation": "schema § 10 → What a session standing in a tree can run",
        "scope": TREE,
        "lead": (
            "What a shell command may be once this session is standing in its own tree "
            "({citation}). It is procedure: the pinning is the harness's and no project "
            "configures it, and the table is what was measured rather than a grammar the "
            "harness publishes."
        ),
        "live": (
            "⛔ This rule is live for this session right now: it is standing in {tree}, so "
            "every shell call written from here is held to the table above until the session "
            "leaves. A call refused under it is split at the construct the row names, never "
            "retried in another shape."
        ),
        "pending": (
            "This rule is live only while the session is standing in its own tree, and this "
            "session is not standing in one yet. It becomes live the moment the session enters "
            "a tree, and it is handed to you again at that moment, naming the tree — so read "
            "it then rather than carrying it from here."
        ),
    },
]

CITATION_PATTERN = "{citation}"
TREE_PATTERN = "{tree}"
SIDE_QUESTION_PATTERN = "{side_question}"
# The command that reads a citation, whole: a session told only where the script sits composes the
# path itself, or opens the part by hand (issue 863).
SURFACE_COMMAND_PATTERN = "{surface_command}"
SURFACE_READER = Path(__file__).resolve().parent / "surface.py"

# The carrier that calls this script, and the events it registers for. ⛔
# Held rather than assumed: a carrier naming a script that is not this one, an
# event that opens no session, or an entry whose matcher is not the tool that
# enters a tree, leaves the gate green and a rule unloaded in every session --
# which is indistinguishable from it not existing.
#
# ⚠️ `PostToolUse` is matched on a **tool name**, and the matcher is as
# load-bearing as the event: this same script under the `Bash` matcher beside it
# would fire on every shell call in the session and would still satisfy a check
# that only asked whether the event names this script.
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
OPENS_A_SESSION = "SessionStart"
ENTERS_A_TREE = "PostToolUse"
ENTERING_TOOL = "EnterWorktree"
CARRIER_EVENTS: dict[str, Optional[str]] = {OPENS_A_SESSION: None, ENTERS_A_TREE: ENTERING_TOOL}

REMIND_FLAG = "--remind"
TAKES_A_PROMPT = "UserPromptSubmit"
AFTER_A_COMPACTION = "compact"
REMINDER_EVENTS: dict[str, Optional[str]] = {
    TAKES_A_PROMPT: None, OPENS_A_SESSION: AFTER_A_COMPACTION}
POSITION_PART = SURFACE.parent / "schema" / "11-s8-language-register-audience--per-artifact.md"
SIDE_QUESTION = "side question"
SIDE_QUESTION_DEFINED = re.compile(rf"\*\*(A {SIDE_QUESTION} is [^*]+)\*\*")

# The anchor of the subsection that states both of this script's answers -- the
# invitation and the silence around it. Grammar, as above: a reword is free, a
# reanchoring is not.
UNCONFIGURED_ANCHOR = "a-hook-in-a-project-that-states-no-configuration"

CITED_BY_EVERY_ROLE = (POSITION_ANCHOR, PARTS_ANCHOR, ASKS_AND_WAITS_ANCHOR)
ROLES = Path(__file__).resolve().parent.parent / "skills"


def uncited(role_text: str) -> list[str]:
    """The anchors a role's file is held to cite and does not, in their stated order."""
    return [anchor for anchor in CITED_BY_EVERY_ROLE if f"#{anchor})" not in role_text]


FENCE = re.compile(r"^\s{0,3}(?P<marker>`{3,}|~{3,})")
HEADING = re.compile(r"^\s*#{1,6}\s+")
TABLE_ROW = re.compile(r"^\s*\|")


# --- reading the surface ---------------------------------------------------


def anchor_of(heading_line: str) -> str:
    """The anchor the code host would give this heading."""
    title = re.sub(r"^\s*#{1,6}\s+", "", heading_line).strip().lower().replace("`", "")
    return re.sub(r"[^\w\s-]", "", title).replace(" ", "-")


def read_table(text: str, anchor: str) -> tuple[list[str], list[list[str]]]:
    """One subsection's table out of the surface, as (heading cells, rows).

    ⛔ **The heading row is read rather than carried.** A column name written
    into this file would be a second statement of the surface's own wording, and
    the rule this script exists to serve is that there is only ever one.

    Found by the anchor of the subsection it sits in rather than by its heading
    text or its position, for the reason the gate's own rulings table is found by
    a column header: a renumbering must not be a change this script has to be
    edited for. Reading stops at the next heading of any level, so a table added
    below the subsection is not parsed as a continuation of this one.
    """
    found, fenced = False, False
    header: list[str] = []
    rows: list[list[str]] = []
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        if HEADING.match(line):
            if found:
                break
            found = anchor_of(line) == anchor
            continue
        if not found or not TABLE_ROW.match(line):
            continue
        # ⚠️ Two, not three. The one table this read when it served a single
        # rule had three columns, and a count written against it would make a
        # two-column rule silently absent rather than refused -- which is the
        # failure this script's whole docstring is about.
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        head = re.sub(r"[*`]", "", cells[0])
        if not head or set(head) <= set("-: "):
            continue
        if not header:
            header = cells
            continue
        rows.append(cells)
    return (header, rows) if header and rows else ([], [])


def surface_command(root: str) -> str:
    """The command that prints the unit a citation names, for the root a session opened on."""
    return f'python3 "{SURFACE_READER}" "<the citation>" --root "{Path(root).resolve()}"'


def coda_of(rule: dict[str, str], tree: str | None, root: str = ".") -> str:
    """The sentence this rule arrives under, given where the session is standing.

    ⛔ **A rule with no `pending` text is live wherever the session is**, and
    asking for one would be asking a scope-less rule where it does not apply.
    ⚠️ The tree is substituted rather than described: a session told the rule is
    live *somewhere* has to work out whether that somewhere is here.
    """
    if rule["scope"] == TREE and tree is None:
        return rule["pending"]
    return (rule["live"].replace(TREE_PATTERN, f"`{tree}`" if tree else "this tree")
            .replace(SURFACE_COMMAND_PATTERN, surface_command(root)))


def rendered(rule: dict[str, str], header: list[str], rows: list[list[str]], tree: str | None,
             root: str = ".") -> str:
    """The context one rule is handed to the session as.

    ⚠️ The rows as the surface words them, and one sentence of framing. A
    paraphrase here would be a second statement of the rule with nothing holding
    it to the first, which is the whole reason each table is read rather than
    written.

    ⛔ **A table rather than a list of sentences, because the cells have to be
    delimited.** Measured on the first live run of this hook: rendered as
    `- Property — required. Not: forbidden`, a session read the last row's
    *forbidden* cell as running into the paragraph that followed it and quoted
    the splice back as the rule. A row's cells and a note about the table are
    different things, and prose alone did not keep them apart.
    """
    lines = [
        rule["lead"].replace(CITATION_PATTERN, rule["citation"]),
        "",
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
    ]
    for cells in rows:
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", coda_of(rule, tree, root)]
    return "\n".join(lines)


def text_before_the_reply(text: str) -> str | None:
    """The `Required` cell of the register table's row for mid-pass text, or None."""
    for cells in read_table(text, REGISTER_ANCHOR)[1]:
        if cells[0] == BEFORE_THE_REPLY and len(cells) > 1:
            return cells[1]
    return None


def reaches_under_its_citation(loaded: str, rule_text: str) -> bool:
    """Whether a context carries the rule, after the § 8 citation it is read under."""
    at = loaded.find(REGISTER_CITATION)
    if at == -1:
        return False
    # The rule's own block only: blocks are joined by a rule line, so a row
    # rendered under a later rule's citation is not under this one.
    end = loaded.find("\n---\n", at)
    return rule_text in loaded[at:end if end != -1 else len(loaded)]


def context(text: str, tree: str | None = None, scopes: tuple[str, ...] = SCOPES,
            root: str = ".") -> str:
    """The rules that could be read, in the order they are stated above.

    ⚠️ `scopes` is which rules this call carries and not a filter on what is
    live: the event that opens a session carries every rule, one scope to a
    registration so that each arrives whole, and the event that
    enters a tree carries the tree-scoped ones alone -- re-handing the register there
    would re-send a rule the session already has, once per tree it enters.
    """
    blocks: list[str] = []
    for rule in RULES:
        if rule["scope"] not in scopes:
            continue
        header, rows = read_table(text, rule["anchor"])
        if rows:
            blocks.append(rendered(rule, header, rows, tree, root)
                          .replace(SIDE_QUESTION_PATTERN, side_question(text)))
    return "\n\n---\n\n".join(blocks)


def tree_standing_in(where: str) -> str | None:
    """The linked worktree this directory sits in, or None for anywhere else.

    ⛔ **Read off the repository rather than off the path**, there being no name
    a tree is required to have: `branch_model.tree_dir` is one project's answer
    and the harness's own default is another, so a test against either would be
    a project's value in shared code and wrong for every other arrangement.

    What is structural is git's own: a **linked worktree's `.git` is a file**
    holding `gitdir: <common>/worktrees/<name>`, where the main checkout's is a
    directory. ⚠️ **The `worktrees` segment is what separates it from a
    submodule**, whose `.git` is a file too and whose gitdir sits under
    `modules/` -- without it, every submodule checkout reads as a tree.

    ⚠️ **A tree this cannot recognise answers None**, which is the pending coda
    rather than silence: a project whose trees are not git worktrees at all (the
    harness delegates those to a hook) is told what makes the rule live instead
    of being told it is live in a tree this cannot name.
    """
    try:
        here = Path(where).resolve()
    except (OSError, ValueError):
        return None
    for directory in [here, *here.parents]:
        pointer = directory / ".git"
        if pointer.is_dir():
            return None
        if not pointer.is_file():
            continue
        try:
            text = pointer.read_text(encoding="utf-8")
        except OSError:
            return None
        if "gitdir:" not in text:
            return None
        target = text.split("gitdir:", 1)[1].strip()
        return str(directory) if "/worktrees/" in target else None
    return None


def shared_reader() -> Reader | None:
    """The configuration reader beside this script, or None where it is gone.

    ⛔ Whether a project states a configuration is asked through it rather than
    by testing a path here: where that file lives is one statement, and the
    invitation below has to name the same path the reader resolves or it invites
    somebody to write a file nothing will read.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config  # noqa: PLC0415 -- the path is set one line up
        return config
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return None


def invitation(reader: Reader) -> str:
    """The one message a project that states no configuration is given.

    ⛔ Every path in it comes from the reader or from this file's own location,
    so there is nothing here to go stale: the file to write is the path the
    reader resolves, and the keys are in the document it validates against.

    ⚠️ It goes to the person and never into the session's context. The channel
    that reaches a person is `systemMessage`, which the harness's own
    documentation of this event names for exactly this purpose, while
    `additionalContext` would hand the invitation to a session that cannot act
    on it and would then carry it into every reply it writes.
    """
    return (
        "mjolnir is installed and this project states no configuration, so nothing of it is "
        f"running here and nothing of it will interrupt you. To adopt it, write "
        f"`{reader.CONFIG_PATH}` under this directory: every key, its default and whether it "
        f"is required are stated in {SURFACE}, with an example configuration per shape in "
        f"{reader.EXAMPLES}."
    )


def entering_a_tree(payload: Block) -> str | None:
    """The tree this payload says the session has just entered, or None.

    ⛔ **The tool is checked and not only the event.** `PostToolUse` fires after
    every tool, so an arm keyed on the event alone would hand the rule over
    after every file read in the session.

    ⚠️ **The path comes from the tool's own answer rather than from the
    filesystem test above**, the harness having just reported where it put the
    session: the test is for the event that opens a session, where nothing
    reports it. `cwd` is the fallback, measured to be the tree on this event.
    """
    if payload.get("tool_name") != ENTERING_TOOL:
        return None
    response = payload.get("tool_response")
    path = response.get("worktreePath") if isinstance(response, dict) else None
    return str(path or payload.get("cwd") or "") or None


def answer(payload: Block, scopes: tuple[str, ...] = SCOPES) -> Block:
    """The answer to one payload, which event it is being asked about included.

    ⚠️ `scopes` narrows what the session-opening event is answered with. An
    event registered once per scope calls this once for each, and the
    invitation belongs to one of those calls, so a person is told once.

    ⚠️ **An event this script is not registered for is answered with silence**,
    and a payload naming none at all is read as the session-opening one -- which
    is what every payload this answered before the second event existed was.
    """
    event = str(payload.get("hook_event_name") or OPENS_A_SESSION)
    if event not in CARRIER_EVENTS:
        return {}
    reader = shared_reader()
    if reader is None:
        # ⛔ Silent, per the module docstring: an install whose own reader is
        # unreachable cannot tell whether this project adopted anything, and
        # neither of the two answers below is safe to give without knowing.
        return {}
    where = str(payload.get("cwd") or ".")
    root = reader.hook_root(where)
    if not reader.configured(root):
        # ⛔ The invitation belongs to the event the exception is scoped to and
        # to no other: a project that states no configuration is told once when
        # a session opens, not again every time one enters a tree.
        invites = event == OPENS_A_SESSION and ALWAYS in scopes
        return {"systemMessage": invitation(reader)} if invites else {}
    if event == ENTERS_A_TREE:
        tree = entering_a_tree(payload)
        if tree is None:
            return {}
        loaded = context(_surface_text(), tree, scopes=(TREE,))
    else:
        loaded = context(_surface_text(), tree_standing_in(where), scopes, root)
    if not loaded:
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": event,
            "additionalContext": loaded,
        }
    }


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The carrier registers this script on both of the events it answers.

    ⛔ The same shape the sibling hook's check has, and for the same reason: a
    carrier that stopped naming this script would leave the rules unloaded
    with nothing saying so, and a session running to its own judgement looks
    exactly like a session that read them and ignored them.

    ⛔ **Per event, and on the tool-matched one per matcher too.** The entries
    under an event are searched for the one whose matcher is the tool that
    enters a tree, and that entry is the one required to call this script: a
    check that asked whether the event's entries mention this script anywhere
    would pass a carrier that had moved it under the `Bash` matcher beside it,
    where it would fire on every shell call instead of on entering a tree.
    """
    name = Path(__file__).name
    try:
        carrier = _parsed(text)
    except json.JSONDecodeError as error:
        return [f"the carrier is not valid JSON ({error.msg})"]
    problems: list[str] = []
    for event, matcher in CARRIER_EVENTS.items():
        stated = _hooks_of(carrier).get(event)
        if not stated:
            problems.append(f"the carrier registers no handler for `{event}`")
            continue
        handlers: Value = stated
        if matcher is not None:
            handlers = [h for h in _blocks(stated) if h.get("matcher") == matcher]
            if not handlers:
                problems.append(
                    f"no `{event}` entry is matched on `{matcher}` — the rule would be handed "
                    "over on whatever that event's entries do match, rather than on a session "
                    "entering a tree"
                )
                continue
        called = json.dumps(handlers)
        if name not in called:
            problems.append(
                f"no `{event}` handler calls `{name}`" if matcher is None
                else f"the `{event}` entry matched on `{matcher}` does not call `{name}`"
            )
        if "${CLAUDE_PLUGIN_ROOT}" not in called:
            problems.append(
                f"a `{event}` handler names this script by a path the plugin root does not "
                "expand — the handler must address it through `${CLAUDE_PLUGIN_ROOT}`"
            )
    calls = opening_calls(carrier)
    if calls and sorted(calls) != sorted((scope,) for scope in SCOPES):
        problems.append(
            f"`{OPENS_A_SESSION}` hands over {[' + '.join(c) for c in calls]}, not each of "
            f"{list(SCOPES)} once in a registration of its own — a scope left out reaches no "
            "session, and two in one call are cut to a preview"
        )
    return problems


def scopes_in(args: list[str]) -> tuple[str, ...] | None:
    """The scopes a command line asks for: all of them with none named, None where it is wrong."""
    if not args:
        return SCOPES
    if len(args) == 2 and args[0] == SCOPE_FLAG and args[1] in SCOPES:
        return (args[1],)
    return None


def opening_calls(carrier: Value) -> list[tuple[str, ...]]:
    """What each registration of this script on the session-opening event hands over."""
    name = Path(__file__).name
    calls: list[tuple[str, ...]] = []
    for entry in _blocks(_hooks_of(carrier).get(OPENS_A_SESSION)):
        for handler in _blocks(entry.get("hooks")):
            args = handler.get("args")
            words = [str(word) for word in args] if isinstance(args, list) else []
            at = next((i for i, word in enumerate(words) if word.endswith(name)), None)
            if at is not None and words[at + 1:] != [REMIND_FLAG]:
                calls.append(scopes_in(words[at + 1:]) or ())
    return calls


def cut_short(text: str, calls: list[tuple[str, ...]], tree: str | None) -> list[str]:
    """The registrations whose context the harness would replace with a preview."""
    sizes = [(scopes, len(context(text, tree, scopes, tree or "."))) for scopes in calls]
    return [f"`{' + '.join(scopes)}` is {size} characters, past the {DELIVERED_WHOLE} one hook's "
            "context is delivered whole at — register another call, and shorten no rule"
            for scopes, size in sizes if size > DELIVERED_WHOLE]


def _parsed(text: str) -> Value:
    """A JSON text as the reader's own `Value`. A text that is not JSON raises."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _values import as_value

    loaded: object = json.loads(text)
    return as_value(loaded)


def _blocks(value: Value) -> list[Block]:
    """The mappings in a list, in order; anything else reads as none."""
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _hooks_of(carrier: Value) -> Block:
    """The carrier's `hooks` mapping, or an empty one where it states none."""
    hooks = carrier.get("hooks") if isinstance(carrier, dict) else None
    return hooks if isinstance(hooks, dict) else {}


def hook(stream: IO[str], out: IO[str] | None = None,
         scopes: tuple[str, ...] = SCOPES) -> int:
    """Answer one payload. ⛔ Fails open and says nothing, per the module docstring."""
    out = out if out is not None else sys.stdout
    try:
        payload = _parsed(stream.read())
        answered = answer(payload if isinstance(payload, dict) else {}, scopes)
    except Exception:  # noqa: BLE001 — a session must not be interrupted by this
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


def line_names(text: str) -> list[str]:
    return [cells[0].strip("`* ") for cells in read_table(text, POSITION_ANCHOR)[1]]


def side_question(text: str) -> str:
    found = SIDE_QUESTION_DEFINED.search(text)
    defined: str = found.group(1) if found else ""
    return " ".join(defined.split())


def reminder(names: list[str], defined: str) -> str:
    citation = next(rule["citation"] for rule in RULES if rule["anchor"] == POSITION_ANCHOR)
    return (
        "This session holds an item, so the reply that ends this turn opens with the position "
        f"statement ({citation}): " + ", ".join(f"`{name}`" for name in names) + ", in this "
        "order, each on a line of its own as its name, a colon and its content. What each line "
        "carries, and which is left out when, is in the table this session was handed when it "
        f"started or was compacted. ⛔ The answer to a {SIDE_QUESTION} is exempt. {defined}"
    )


def reminded(payload: Block, part: Path = POSITION_PART) -> Block:
    event = str(payload.get("hook_event_name") or "")
    if event not in REMINDER_EVENTS or payload.get("agent_id"):
        return {}
    source = REMINDER_EVENTS[event]
    if source is not None and payload.get("source") != source:
        return {}
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import holder  # noqa: PLC0415
    import run_log  # noqa: PLC0415

    where = str(payload.get("cwd") or ".")
    if not run_log._configured(where, os.environ.get("CLAUDE_PROJECT_DIR"), True):  # noqa: SLF001
        return {}
    session = str(payload.get("session_id") or "")
    if not any(stood.held for stood in holder.standing(session, [where])):
        return {}
    text = part.read_text(encoding="utf-8")
    names, defined = line_names(text), side_question(text)
    if not names or not defined:
        return {}
    return {"hookSpecificOutput": {"hookEventName": event,
                                   "additionalContext": reminder(names, defined)}}


def remind(stream: IO[str], out: IO[str] | None = None, part: Path = POSITION_PART) -> int:
    try:
        payload = _parsed(stream.read())
        answered = reminded(payload if isinstance(payload, dict) else {}, part)
        if answered:
            print(json.dumps(answered), file=out if out is not None else sys.stdout)
    except Exception:  # noqa: BLE001
        pass
    return 0


# --- the plants ------------------------------------------------------------
#
# ⛔ A plant may not name the content it plants into: a plant spelling out a row
# of a table would be a no-op the first time somebody reworded that row, and a
# no-op plant prints STAYED GREEN while asserting nothing.


def _plant_reworded_heading(text: str, anchor: str, rows: list[list[str]]) -> str:
    """Reword whichever heading carries this anchor, whatever its words are."""
    line = next(l for l in text.splitlines()
                if HEADING.match(l) and anchor_of(l) == anchor)
    return text.replace(line, "### A heading this script cannot find")


def _plant_no_rows_left(text: str, anchor: str, rows: list[list[str]]) -> str:
    """Drop every row of *that* table, leaving the heading row standing.

    ⚠️ Every row and not one of them: dropping a single row leaves a table that
    still parses, so the plant has to reach the condition the assertion is about
    — no row at all. Measured, as a plant that did not.
    """
    firsts = {re.sub(r"[*`]", "", cells[0]) for cells in rows}
    return "\n".join(
        line for line in text.splitlines()
        if not (TABLE_ROW.match(line)
                and re.sub(r"[*`]", "", line.strip().strip("|").split("|")[0].strip())
                in firsts))


def _plant_no_heading_row(text: str, anchor: str, rows: list[list[str]]) -> str:
    """Drop the table's heading row.

    ⛔ Not one of the plants above, because the consequence is not that nothing
    parses: the next row is read as the heading instead, which is exactly what
    makes it the plant that asserts the column names come from the document. A
    script carrying its own column names would render them over this unchanged.
    """
    header, _ = read_table(text, anchor)
    line = next(l for l in text.splitlines()
                if TABLE_ROW.match(l)
                and [c.strip() for c in l.strip().strip("|").split("|")] == header)
    return "\n".join(l for l in text.splitlines() if l != line)


SURFACE_PLANTS: list[tuple[str, Callable[[str, str, list[list[str]]], str]]] = [
    ("a subsection whose heading no longer slugs to the anchor", _plant_reworded_heading),
    ("a table under the anchor with no rows left", _plant_no_rows_left),
]


def _carrier_without_the_call(event: str, matcher: str | None) -> Callable[[str], str]:
    """Drop this script from one event's entries, leaving the other event's alone.

    ⛔ **Planted on the parsed carrier rather than on its text**, which is what
    makes it per-event at all: every textual plant that reaches the call reaches
    both registrations at once, and a suite built out of those would pass a
    carrier that had lost either one of them.
    """
    def plant(text: str) -> str:
        carrier = _parsed(text)
        for entry in _blocks(_hooks_of(carrier).get(event)):
            if matcher is not None and entry.get("matcher") != matcher:
                continue
            held = entry.get("hooks")
            entry["hooks"] = [handler for handler in (held if isinstance(held, list) else [])
                              if Path(__file__).name not in json.dumps(handler)]
        return json.dumps(carrier, indent=2)
    return plant


def _carrier_with_the_entering_matcher_reworded(text: str) -> str:
    """Rename the matcher of the entry that answers a session entering a tree.

    ⛔ The plant for the half a matcher-blind check cannot see: the event still
    names this script, and the rule would be handed over on whatever tool the
    reworded matcher happens to catch.
    """
    carrier = _parsed(text)
    for entry in _blocks(_hooks_of(carrier).get(ENTERS_A_TREE)):
        if entry.get("matcher") == ENTERING_TOOL:
            entry["matcher"] = "SomeToolThatIsNotTheOneThatEntersATree"
    return json.dumps(carrier, indent=2)


def _carrier_renaming(event: str) -> Callable[[str], str]:
    """Respell one event's name in the carrier's text, so nothing registers it."""
    return lambda text: text.replace(f'"{event}"', '"Notification"')


def _carrier_with_opening_args(change: Callable[[list[Value]], list[Value]]) -> Callable[[str], str]:
    """Rewrite the arguments after this script's name on the session-opening registrations."""
    def plant(text: str) -> str:
        carrier = _parsed(text)
        for entry in _blocks(_hooks_of(carrier).get(OPENS_A_SESSION)):
            for handler in _blocks(entry.get("hooks")):
                args = handler.get("args")
                if isinstance(args, list) and str(args[0]).endswith(Path(__file__).name):
                    handler["args"] = [args[0], *change(args[1:])]
        return json.dumps(carrier, indent=2)
    return plant


def _printed_by(argv: list[str], payload: Block) -> str:
    """What this script prints for one command line with this payload on its standard input."""
    out, standing = io.StringIO(), sys.stdin
    sys.stdin = io.StringIO(json.dumps(payload))
    try:
        with contextlib.redirect_stdout(out):
            main(argv)
    finally:
        sys.stdin = standing
    return out.getvalue() or "{}"


def _carrier_without_the_scope(scope: str) -> Callable[[str], str]:
    """Drop the one registration that hands this scope over when a session opens."""
    def plant(text: str) -> str:
        carrier = _parsed(text)
        for entry in _blocks(_hooks_of(carrier).get(OPENS_A_SESSION)):
            held = entry.get("hooks")
            entry["hooks"] = [handler for handler in (held if isinstance(held, list) else [])
                              if not (Path(__file__).name in json.dumps(handler)
                                      and f'"{scope}"' in json.dumps(handler))]
        return json.dumps(carrier, indent=2)
    return plant


CARRIER_PLANTS: list[tuple[str, Callable[[str], str]]] = [
    *[(f"a carrier handing no session the `{scope}` rules", _carrier_without_the_scope(scope))
      for scope in SCOPES],
    ("a carrier handing over every rule in one call, twice",
     _carrier_with_opening_args(lambda args: [])),
    ("a carrier naming a scope there is none of",
     _carrier_with_opening_args(lambda args: [SCOPE_FLAG, "sometimes"])),
    ("a carrier that is not valid JSON", lambda text: text.rstrip()[:-1]),
    *[(f"a carrier registering no handler for `{event}`", _carrier_renaming(event))
      for event in CARRIER_EVENTS],
    *[(f"a carrier whose `{event}` registration of this script is gone",
       _carrier_without_the_call(event, matcher))
      for event, matcher in CARRIER_EVENTS.items()],
    ("a carrier whose entry for entering a tree is matched on another tool",
     _carrier_with_the_entering_matcher_reworded),
    ("a carrier calling a script that is not this one",
     lambda text: text.replace("load_the_rules.py", "load_something_else.py")),
    ("a carrier whose expansion of the plugin root is mistyped",
     lambda text: text.replace("CLAUDE_PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOTS")),
]


Remind = Callable[[IO[str], IO[str], Path], int]

HOLDS = "00000000-0000-4000-8000-000000000998"
MOMENTS: list[tuple[str, Block]] = [
    ("a typed message", {"hook_event_name": TAKES_A_PROMPT, "prompt": "go on"}),
    ("a background task's end", {"hook_event_name": TAKES_A_PROMPT,
                                 "prompt": "<task-notification>done</task-notification>"}),
    ("a compaction", {"hook_event_name": OPENS_A_SESSION, "source": AFTER_A_COMPACTION}),
]


def _planted_clone(under: Path, configured: bool = True, held: bool = True) -> Path:
    import holder  # noqa: PLC0415

    clone, tree = under / "clone", under / "trees" / "7-probe"
    kept = clone / ".git" / "worktrees" / "7-probe"
    kept.mkdir(parents=True)
    tree.mkdir(parents=True)
    (clone / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (kept / "HEAD").write_text("ref: refs/heads/feature/7-probe\n", encoding="utf-8")
    (kept / "commondir").write_text("../..\n", encoding="utf-8")
    (kept / "gitdir").write_text(f"{tree / '.git'}\n", encoding="utf-8")
    (tree / ".git").write_text(f"gitdir: {kept}\n", encoding="utf-8")
    if configured:
        (clone / ".claude").mkdir()
        (clone / ".claude" / "mjolnir.yaml").write_text("roots:\n  code: .\n", encoding="utf-8")
    if held:
        holder.record(tree, HOLDS)
    return clone


def _said(arm: Remind, payload: Value, part: Path = POSITION_PART) -> tuple[int, str]:
    out = io.StringIO()
    stream = io.StringIO(payload if isinstance(payload, str) else json.dumps(payload))
    try:
        status = arm(stream, out, part)
    except Exception as error:  # noqa: BLE001
        return 1, type(error).__name__
    return status, out.getvalue()


def _reminded_text(printed: str) -> str:
    loaded = _parsed(printed or "{}")
    answered = loaded.get("hookSpecificOutput") if isinstance(loaded, dict) else None
    return str(answered.get("additionalContext") or "") if isinstance(answered, dict) else ""


def _in(clone: Path, payload: Block) -> Block:
    return {"session_id": HOLDS, "cwd": str(clone), **payload}


def moments_missed(arm: Remind, carrier: str) -> list[str]:
    missed: list[str] = []
    with tempfile.TemporaryDirectory() as under:
        clone = _planted_clone(Path(under))
        for label, payload in MOMENTS:
            status, printed = _said(arm, _in(clone, payload))
            if status or not _reminded_text(printed):
                missed.append(f"no reminder on {label}")
    hooks = _hooks_of(_parsed(carrier))
    for event, matcher in REMINDER_EVENTS.items():
        words = [handler.get("args") for entry in _blocks(hooks.get(event))
                 if entry.get("matcher") == matcher for handler in _blocks(entry.get("hooks"))]
        wanted: Value = ["${CLAUDE_PLUGIN_ROOT}/scripts/" + Path(__file__).name, REMIND_FLAG]
        if words.count(wanted) != 1:
            missed.append(f"`{event}` registers the reminder {words.count(wanted)} time(s)")
    return missed


def reminders_not_due(arm: Remind) -> list[str]:
    import holder  # noqa: PLC0415

    typed = MOMENTS[0][1]
    wrong: list[str] = []
    with tempfile.TemporaryDirectory() as under:
        top = Path(under)
        held = _planted_clone(top / "held")
        cases: list[tuple[str, Block]] = [
            ("no claim", _in(_planted_clone(top / "none", held=False), typed)),
            ("another session's claim", {**_in(held, typed), "session_id": HOLDS[:-1] + "9"}),
            ("no configuration", _in(_planted_clone(top / "bare", configured=False), typed)),
            ("a subagent", {**_in(held, typed), "agent_id": "a1"}),
            ("a start that is no compaction",
             _in(held, {"hook_event_name": OPENS_A_SESSION, "source": "startup"})),
            ("an event it is not registered on", _in(held, {"hook_event_name": "Stop"})),
        ]
        given = _planted_clone(top / "given")
        kept = holder.record_path(top / "given" / "trees" / "7-probe") or top
        record = holder.read_record(kept) or {}
        record["handed_over"] = record.get("taken")
        kept.write_text(json.dumps(record), "utf-8")
        cases.append(("a claim handed over", _in(given, typed)))
        landed = _planted_clone(top / "landed")
        shutil.rmtree(landed / ".git" / "worktrees" / "7-probe")
        shutil.rmtree(top / "landed" / "trees")
        cases.append(("a landed claim", _in(landed, typed)))
        for label, payload in cases:
            status, printed = _said(arm, payload)
            if status or printed:
                wrong.append(f"a reminder with {label}")
    return wrong


def lines_copied(arm: Remind) -> list[str]:
    text = POSITION_PART.read_text(encoding="utf-8")
    names = line_names(text)
    fresh = [f"Renamed {at}" for at in range(len(names))]
    for old, new in zip(names, fresh):
        text = text.replace(f"\n| `{old}` |", f"\n| `{new}` |")
    defined, redefined = side_question(text), f"A {SIDE_QUESTION} is defined anew."
    text = SIDE_QUESTION_DEFINED.sub(f"**{redefined}**", text)
    with tempfile.TemporaryDirectory() as under:
        part = Path(under) / "part.md"
        part.write_text(text, encoding="utf-8")
        said = _reminded_text(_said(arm, _in(_planted_clone(Path(under)), MOMENTS[0][1]), part)[1])
    wrong = [f"`{name}` is not read from the table" for name in names if f"`{name}`" in said]
    at = [said.find(f"`{name}`") for name in fresh]
    if not names or -1 in at or at != sorted(at):
        wrong.append("the names of the table are not said in its order")
    for where, one in (("the reminder", said), ("the start", context(text, scopes=(ALWAYS,)))):
        if not defined or redefined not in one or defined in one:
            wrong.append(f"{where} does not take what a side question is from the subsection")
    return wrong


def failures_that_block(arm: Remind, command_line: Callable[[list[str]], int]) -> list[str]:
    wrong: list[str] = []
    typed = MOMENTS[0][1]
    with tempfile.TemporaryDirectory() as under:
        top = Path(under)
        clone, damaged = _planted_clone(top / "held"), _planted_clone(top / "damaged")
        for path in (damaged / ".git").rglob("*.json"):
            path.write_text("{ torn", encoding="utf-8")
        empty = top / "empty.md"
        empty.write_text(_plant_no_rows_left(
            POSITION_PART.read_text(encoding="utf-8"), POSITION_ANCHOR,
            read_table(POSITION_PART.read_text(encoding="utf-8"), POSITION_ANCHOR)[1]), "utf-8")
        undefined = top / "undefined.md"
        undefined.write_text(SIDE_QUESTION_DEFINED.sub(
            "", POSITION_PART.read_text(encoding="utf-8")), "utf-8")
        cases: list[tuple[str, Value, Path]] = [
            ("a missing schema file", _in(clone, typed), top / "gone.md"),
            ("a table with no rows", _in(clone, typed), empty),
            ("no words on what a side question is", _in(clone, typed), undefined),
            ("a payload that does not parse", "not json at all", POSITION_PART),
            ("a payload that is no mapping", [], POSITION_PART),
            ("a damaged claim record", _in(damaged, typed), POSITION_PART),
        ]
        for label, payload, part in cases:
            status, printed = _said(arm, payload, part)
            if status or printed:
                wrong.append(f"{label} ends with {status} and {printed[:40]!r}")
    with contextlib.redirect_stdout(io.StringIO()) as out:
        status = command_line([REMIND_FLAG, "--unknown"])
    if status or out.getvalue():
        wrong.append(f"an unknown argument ends with {status}")
    return wrong


def _always(stream: IO[str], out: IO[str], part: Path) -> int:
    text = POSITION_PART.read_text(encoding="utf-8")
    said: Block = {"hookSpecificOutput": {"additionalContext": reminder(
        line_names(text), side_question(text))}}
    print(json.dumps(said), file=out)
    return 0


def _silent_on(event: str) -> Remind:
    def arm(stream: IO[str], out: IO[str], part: Path) -> int:
        given = stream.read()
        return 0 if f'"{event}"' in given else remind(io.StringIO(given), out, part)
    return arm


def _silent_on_a_notification(stream: IO[str], out: IO[str], part: Path) -> int:
    given = stream.read()
    return 0 if "<task-notification>" in given else remind(io.StringIO(given), out, part)


def _lets_the_error_out(stream: IO[str], out: IO[str], part: Path) -> int:
    payload = _parsed(stream.read())
    print(json.dumps(reminded(payload if isinstance(payload, dict) else {}, part)), file=out)
    return 0


def _exits_two(stream: IO[str], out: IO[str], part: Path) -> int:
    heard = io.StringIO()
    remind(stream, heard, part)
    out.write(heard.getvalue())
    return 0 if heard.getvalue() else 2


def _answers_block(stream: IO[str], out: IO[str], part: Path) -> int:
    heard = io.StringIO()
    remind(stream, heard, part)
    blocked: Block = {"decision": "block"}
    out.write(heard.getvalue() or json.dumps(blocked))
    return 0


def _carrier_reminding(event: str, change: Callable[[Block], None]) -> Callable[[str], str]:
    def plant(text: str) -> str:
        carrier = _parsed(text)
        for entry in _blocks(_hooks_of(carrier).get(event)):
            if f'"{REMIND_FLAG}"' in json.dumps(entry):
                change(entry)
        return json.dumps(carrier, indent=2)
    return plant


def _drop_the_reminder(entry: Block) -> None:
    held = entry.get("hooks")
    entry["hooks"] = [handler for handler in (held if isinstance(held, list) else [])
                      if f'"{REMIND_FLAG}"' not in json.dumps(handler)]


def _match_a_startup(entry: Block) -> None:
    entry["matcher"] = "startup"


def reminder_cases() -> int:
    import config  # noqa: PLC0415
    import run_log  # noqa: PLC0415

    failures = 0

    def check(label: str, held: bool, why: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}                   {label}"
              + ("" if held else f": {why}"))
        failures += not held

    carrier = CARRIER.read_text(encoding="utf-8")
    print("\nAsserting the names of the lines are said again before a reply, in each moment:")
    missed = moments_missed(remind, carrier)
    check("a typed message, a background task's end and a compaction", not missed, missed)
    for label, arm in (("an arm silent on a prompt", _silent_on(TAKES_A_PROMPT)),
                       ("an arm silent on a background task's end", _silent_on_a_notification),
                       ("an arm silent after a compaction", _silent_on(OPENS_A_SESSION))):
        check(f"{label} reddens", bool(moments_missed(arm, carrier)))
    plants = [(f"a carrier whose `{event}` reminder is gone",
               _carrier_reminding(event, _drop_the_reminder)) for event in REMINDER_EVENTS]
    plants.append(("a carrier reminding at a startup and not after a compaction",
                   _carrier_reminding(OPENS_A_SESSION, _match_a_startup)))
    for label, plant in plants:
        planted = plant(carrier)
        check(f"{label} reddens",
              _parsed(planted) != _parsed(carrier) and bool(moments_missed(remind, planted)))

    print("\nAsserting no reminder where none is due:")
    wrong = reminders_not_due(remind)
    check("no item held, no configuration, a subagent and any other event", not wrong, wrong)
    check("an arm that never asks what is held reddens", bool(reminders_not_due(_always)))

    print("\nAsserting the names come from the table and are copied nowhere:")
    wrong = lines_copied(remind)
    check("a renamed line and a reworded side question are said in their new words", not wrong,
          wrong)
    check("an arm with names of its own reddens", bool(lines_copied(_always)))

    print("\nAsserting a failure of the reminder blocks nothing:")
    wrong = failures_that_block(remind, main)
    check("each ends with exit 0 and nothing printed", not wrong, wrong)
    for label, arm in (("an arm that lets the error out", _lets_the_error_out),
                       ("an arm that exits 2", _exits_two),
                       ("an arm that answers `block`", _answers_block)):
        check(f"{label} reddens", bool(failures_that_block(arm, main)))
    check("a command line that exits 2 reddens",
          bool(failures_that_block(remind, lambda argv: 2)))

    print("\nAsserting what the reminder rests on:")
    check("the part it reads holds the subsection",
          bool(line_names(POSITION_PART.read_text(encoding="utf-8"))))
    lead = next(rule["lead"] for rule in RULES if rule["anchor"] == POSITION_ANCHOR)
    part = POSITION_PART.read_text(encoding="utf-8")
    section = part[part.index("### Where the item stands"):part.index("### What a reply says")]
    check("the subsection and the text a session opens with both exempt a side question",
          all(f"to a {SIDE_QUESTION}" in one and "open without it" in one
              for one in (lead, section)))
    with tempfile.TemporaryDirectory() as under:
        top = Path(under)
        places = [_planted_clone(top / "held"), _planted_clone(top / "bare", configured=False)]
        (places[0] / "deep").mkdir()
        places.append(places[0] / "deep")
        read = [run_log._configured(str(one), None, True) for one in places]  # noqa: SLF001
        check("it finds a configuration where the reader does",
              read[:2] == [config.configured(config.hook_root(str(one))) for one in places[:2]]
              == [True, False], read)
        ran = subprocess.run(
            [sys.executable, "-X", "importtime", __file__, REMIND_FLAG],
            input=json.dumps(_in(places[0], MOMENTS[0][1])), capture_output=True, text=True,
            check=False, env={**os.environ, run_log.SUITE: "1"})
        loaded = {line.rsplit("|", 1)[-1].strip() for line in ran.stderr.splitlines()}
        check("run as the hook runs it, it answers and loads no configuration reader",
              bool(_reminded_text(ran.stdout)) and ran.returncode == 0
              and "holder" in loaded and not loaded & {"config", "yaml"}, ran.stderr[-200:])
    return failures


def self_test() -> int:
    failures = 0
    text = _surface_text()
    loaded = context(text)

    for rule in RULES:
        anchor = rule["anchor"]
        header, rows = read_table(text, anchor)
        print(f"Asserting `{anchor}` is read out of the surface:")
        if not rows:
            print("  FAIL                   no row found; this rule would be absent")
            return 1
        print(f"  ok                     {len(rows)} row(s) under {len(header)} column(s)")

        # ⛔ Every row reaches the context, asserted row by row rather than by a
        # count: a renderer that dropped the last row would pass a count written
        # against itself.
        print("\nAsserting every row the surface carries reaches the session:")
        for cells in rows:
            first = cells[0]
            if first in loaded and cells[1][:40] in loaded:
                print(f"  ok                     {first[:72]}")
            else:
                print(f"  FAIL                   {first[:72]}: the row did not reach the context")
                failures += 1

        print("\nAsserting the column names are the surface's and not a copy:")
        # ⛔ The assertion is that they *move with the document*: with the
        # heading row gone, the next row is read as the heading. A script
        # carrying its own column names would answer the same either way.
        without = read_table(_plant_no_heading_row(text, anchor, rows), anchor)[0]
        if all(cell in loaded for cell in header) and without == rows[0]:
            print(f"  ok                     {' · '.join(header)}")
        else:
            print(f"  FAIL                   {header} does not come from the table's own "
                  f"heading row (without it: {without})")
            failures += 1

        print("\nAsserting the citation reaches the session with it:")
        if rule["citation"] in loaded:
            print(f"  ok                     {rule['citation']}")
        else:
            print(f"  FAIL                   {rule['citation']} is absent from the context")
            failures += 1

        print("\nAsserting a surface it cannot read loads nothing rather than guessing:")
        for label, plant in SURFACE_PLANTS:
            planted = plant(text, anchor, rows)
            if planted == text:
                print(f"  FAIL                   {label}: the plant was a no-op")
                failures += 1
                continue
            if not read_table(planted, anchor)[1]:
                print(f"  ok                     {label}")
            else:
                print(f"  FAIL                   {label}: still parsed a table")
                failures += 1
        print()

    # ⛔ The next rule's table is not this one's shape, and the reader must not
    # be written against the shapes that happen to be here now. Asserted over a
    # fabricated document rather than the surface, so the assertion does not
    # depend on which shapes the surface's own tables have.
    print("Asserting the reader is not written against three columns:")
    fabricated = ("### A rule with two columns\n\n| What | Instead |\n|---|---|\n"
                  "| a thing | another thing |\n")
    header, rows = read_table(fabricated, "a-rule-with-two-columns")
    if header == ["What", "Instead"] and rows == [["a thing", "another thing"]]:
        print("  ok                     a two-column table is read, heading row and all")
    else:
        print(f"  FAIL                   a two-column table read as {header} / {rows}")
        failures += 1
    single = "### A rule with one column\n\n| What |\n|---|\n| a thing |\n"
    if not read_table(single, "a-rule-with-one-column")[1]:
        print("  ok                     and a single-cell line is not a row of anything")
    else:
        print("  FAIL                   a single-cell line was read as a row")
        failures += 1
    print()

    # ⛔ One rule unreadable must not take the others down with it: the rules are
    # independent, and a session handed one of them is strictly better off than
    # a session handed none.
    print("Asserting one unreadable rule still leaves the others loaded:")
    for rule in RULES:
        others = [r["citation"] for r in RULES if r is not rule]
        planted = _plant_reworded_heading(text, rule["anchor"],
                                          read_table(text, rule["anchor"])[1])
        partial = context(planted)
        if rule["citation"] not in partial and all(c in partial for c in others):
            print(f"  ok                     without `{rule['anchor']}`")
        else:
            print(f"  FAIL                   dropping `{rule['anchor']}` did not leave "
                  f"{len(others)} rule(s) standing")
            failures += 1

    print("\nAsserting the surface still states what an unconfigured project gets:")
    anchors = {anchor_of(line) for line in text.splitlines() if HEADING.match(line)}
    if UNCONFIGURED_ANCHOR in anchors:
        print(f"  ok                     {UNCONFIGURED_ANCHOR}")
    else:
        print(f"  FAIL                   {UNCONFIGURED_ANCHOR} is not a heading of the surface, "
              "so the invitation below is this file's rule rather than the surface's")
        failures += 1
    reworded = _plant_reworded_heading(text, UNCONFIGURED_ANCHOR, [])
    if UNCONFIGURED_ANCHOR not in {anchor_of(line) for line in reworded.splitlines()
                                   if HEADING.match(line)}:
        print("  ok                     and reddens when that subsection is reanchored")
    else:
        print("  FAIL                   a reanchored subsection stayed green")
        failures += 1

    # ⛔ A rule stated once is a rule every role cites, and a role's file that
    # stopped citing it reads exactly like one that never had to: the reply it
    # shapes opens however that role's author last thought it should.
    print("\nAsserting every role's own file cites what its reply opens with and waits on:")
    if ASKS_AND_WAITS_ANCHOR in anchors:
        print(f"  ok                     {ASKS_AND_WAITS_ANCHOR} is a heading of the surface")
    else:
        print(f"  FAIL                   {ASKS_AND_WAITS_ANCHOR} is not a heading of the surface")
        failures += 1
    # ⛔ A role's text is its skill file and its references, read by the one reader that says so.
    role_reader = shared_reader()
    if role_reader is None:
        print("  FAIL                   the reader beside this script could not be imported, "
              "so no role's text can be read")
        return 1
    role_files = sorted(ROLES.glob(f"*/{role_reader.SKILL_FILE}"))
    role_texts = [role_reader.role_text(str(path.parent)) for path in role_files]
    if not role_files:
        print(f"  FAIL                   no role's file was found under {ROLES}")
        failures += 1
    for role_file, role_text in zip(role_files, role_texts):
        missing = uncited(role_text)
        if not missing:
            print(f"  ok                     {role_file.parent.name}")
        else:
            print(f"  FAIL                   {role_file.parent.name} does not cite "
                  f"{', '.join(missing)}")
            failures += 1
    for cited_anchor in CITED_BY_EVERY_ROLE:
        cited_lines = [line for line in role_texts[0].splitlines()
                       if f"#{cited_anchor})" in line] if role_texts else []
        stripped = "\n".join(
            line for line in role_texts[0].splitlines()
            if f"#{cited_anchor})" not in line) if role_texts else ""
        if role_files and uncited(stripped) == [cited_anchor]:
            print(f"  ok                     and a file without `{cited_anchor}` reddens")
        else:
            print(f"  FAIL                   a file without `{cited_anchor}` stayed green")
            failures += 1
        citing = "\n".join(cited_lines)
        held, reddened = role_reader.probe_follows_a_move(
            stripped + "\n" + citing, citing, lambda text: not uncited(text)
        ) if cited_lines else (False, False)
        if held and reddened:
            print(f"  ok                     and `{cited_anchor}` cited from a reference holds, "
                  "and cited from neither file reddens")
        else:
            print(f"  FAIL                   `{cited_anchor}` moved into a reference: "
                  f"held {held}, reddened when deleted {reddened}")
            failures += 1

    # ⛔ The two answers this hook has, each asserted against the other: an
    # invitation where nothing is stated, every rule where something is. A suite
    # holding one of them would pass a carrier that gave the same answer to both.
    # ⚠️ The planted project's file is written at the path the reader resolves
    # rather than at a literal, so a move of that path reddens here.
    print("\nAsserting a project that states no configuration is invited and handed no rule:")
    reader = shared_reader()
    if reader is None:
        print("  FAIL                   the reader beside this script could not be imported, "
              "so neither answer below can be asserted")
        return 1
    from _values import as_block
    with tempfile.TemporaryDirectory() as directory:
        bare = Path(directory) / "states-nothing"
        bare.mkdir()
        answered = answer({"cwd": str(bare)})
        message = str(answered.get("systemMessage", ""))
        if "hookSpecificOutput" not in answered:
            print("  ok                     no rule is handed to a session it holds nothing in")
        else:
            print(f"  FAIL                   context reached an unconfigured project: "
                  f"{str(answered)[:80]!r}")
            failures += 1
        if reader.CONFIG_PATH in message and str(SURFACE) in message:
            print("  ok                     and the invitation names the file to write and "
                  "where the keys are")
        else:
            print(f"  FAIL                   the invitation named neither: {message[:120]!r}")
            failures += 1

        adopted = Path(directory) / "states-one"
        stated = adopted / reader.CONFIG_PATH
        stated.parent.mkdir(parents=True, exist_ok=True)
        stated.write_text('roots:\n  code: "."\n', encoding="utf-8")
        answered = answer({"cwd": str(adopted)})
        reached = str(as_block(answered.get("hookSpecificOutput")).get("additionalContext", ""))
        if loaded and reached == context(text, root=str(adopted)):
            print("  ok                     and a project that states one is handed every rule")
        else:
            print(f"  FAIL                   a configured project was handed {reached[:80]!r}")
            failures += 1
        # ⛔ Read back out of the answer: the path has to exist and the root has to be the one the
        # payload resolves to, and neither is asserted by comparing two renderings of one function.
        given = re.search(r'`python3 "([^"]+)" "<the citation>" --root "([^"]+)"`', reached)
        script, for_root = (str(given[1]), str(given[2])) if given else ("", "")
        if Path(script).is_file() and for_root == str(adopted.resolve()):
            print("  ok                     and the surface's reader is given as a whole command")
        else:
            print(f"  FAIL                   the reader's command is not whole: "
                  f"{script!r}, {for_root!r}")
            failures += 1
        if "systemMessage" not in answered:
            print("  ok                     with nothing said to the person who configured it")
        else:
            print(f"  FAIL                   a configured project was invited to configure "
                  f"itself: {str(answered.get('systemMessage'))[:80]!r}")
            failures += 1

        # ⛔ A tree is fabricated rather than cut, because what the reading is
        # about is the pointer and not git: a linked worktree's `.git` is a file
        # naming a `worktrees` segment, and a suite that shelled out to `git`
        # would assert that git works rather than that this reads it.
        tree = Path(directory) / "trees" / "an-item"
        inside = tree / "plugins"
        inside.mkdir(parents=True)
        (tree / ".git").write_text(
            f"gitdir: {directory}/.git/worktrees/an-item\n", encoding="utf-8")
        stated_there = tree / reader.CONFIG_PATH
        stated_there.parent.mkdir(parents=True, exist_ok=True)
        stated_there.write_text('roots:\n  code: "."\n', encoding="utf-8")

        checkout = Path(directory) / "a-checkout"
        (checkout / ".git").mkdir(parents=True)
        submodule = Path(directory) / "a-submodule"
        submodule.mkdir()
        (submodule / ".git").write_text(
            f"gitdir: {directory}/.git/modules/a-submodule\n", encoding="utf-8")

        print("\nAsserting where the session is standing is read off the repository:")
        for label, where, expected in [
            ("a tree, by its own pointer", tree, str(tree.resolve())),
            ("a directory inside one, by the pointer above it", inside, str(tree.resolve())),
            ("the main checkout, whose pointer is a directory", checkout, None),
            ("a submodule, whose pointer names no tree", submodule, None),
            ("a directory under no repository at all", Path(directory), None),
        ]:
            got = tree_standing_in(str(where))
            if got == expected:
                print(f"  ok                     {label}")
            else:
                print(f"  FAIL                   {label}: read as {got!r}, not {expected!r}")
                failures += 1

        # ⛔ The tree rule arrives either way and the sentence differs, which is
        # the whole of this change: a session told the table holds nothing is a
        # session that has been handed a rule and told to put it down.
        print("\nAsserting the tree rule arrives live in a tree and pending outside one:")
        scoped = next(r for r in RULES if r["scope"] == TREE)
        pending = str(as_block(answer({"cwd": str(adopted)}).get("hookSpecificOutput"))
                      .get("additionalContext", ""))
        standing = str(as_block(answer({"cwd": str(tree)}).get("hookSpecificOutput"))
                       .get("additionalContext", ""))
        # ⛔ The live sentence is compared against the one this rule renders for
        # that tree, not against a fragment of it: an assertion that the pending
        # text is merely absent would pass a coda that had become empty.
        for label, reached, wanted, unwanted in [
            ("outside a tree, the pending sentence", pending, scoped["pending"], None),
            ("in a tree, the live sentence, whole",
             standing, coda_of(scoped, str(tree.resolve())), scoped["pending"]),
            ("in a tree, the tree named in it", standing, str(tree.resolve()), None),
        ]:
            if (wanted is None or wanted in reached) and (unwanted is None
                                                          or unwanted not in reached):
                print(f"  ok                     {label}")
            else:
                print(f"  FAIL                   {label}: not what reached the session")
                failures += 1
        if scoped["citation"] in pending and scoped["citation"] in standing:
            print("  ok                     and the rule itself arrives in both")
        else:
            print("  FAIL                   the rule did not arrive in both standings")
            failures += 1

        # ⛔ The event that enters a tree, which is what this script was missing:
        # its own arm, its own shape of payload, and the three payloads on that
        # event it must answer with silence.
        print(f"\nAsserting a session entering a tree is handed the rule, on `{ENTERS_A_TREE}`:")
        entered = answer({
            "hook_event_name": ENTERS_A_TREE,
            "tool_name": ENTERING_TOOL,
            "tool_input": {"name": "an-item"},
            "tool_response": {"worktreePath": str(tree), "worktreeBranch": "feature/an-item"},
            "cwd": str(tree),
        })
        reached = str(as_block(entered.get("hookSpecificOutput")).get("additionalContext", ""))
        if as_block(entered.get("hookSpecificOutput")).get("hookEventName") == ENTERS_A_TREE:
            print(f"  ok                     answered as `{ENTERS_A_TREE}`")
        else:
            print(f"  FAIL                   answered as "
                  f"{as_block(entered.get('hookSpecificOutput')).get('hookEventName')!r}")
            failures += 1
        if scoped["citation"] in reached and str(tree) in reached:
            print("  ok                     the rule, live, naming the tree the tool reported")
        else:
            print(f"  FAIL                   {reached[:90]!r} is not the rule, live, in that tree")
            failures += 1
        others = [r["citation"] for r in RULES if r["scope"] != TREE]
        if others and not any(c in reached for c in others):
            print(f"  ok                     and nothing already-live is re-sent with it "
                  f"({len(others)} rule(s) held back)")
        elif not others:
            print("  ok                     and no already-live rule exists to be re-sent")
        else:
            print("  FAIL                   a rule the session already had was re-sent")
            failures += 1

        print("\nAsserting the arm that enters a tree answers nothing to anything else:")
        cases: list[tuple[str, Block]] = [
            ("the same event after another tool",
             {"hook_event_name": ENTERS_A_TREE, "tool_name": "Bash", "cwd": str(tree)}),
            ("the same event where the project states no configuration",
             {"hook_event_name": ENTERS_A_TREE, "tool_name": ENTERING_TOOL,
              "tool_response": {"worktreePath": str(bare)}, "cwd": str(bare)}),
            ("an event this script is not registered for",
             {"hook_event_name": "Notification", "cwd": str(adopted)}),
        ]
        for label, payload in cases:
            silent = answer(payload)
            if not silent:
                print(f"  ok                     {label}")
            else:
                print(f"  FAIL                   {label}: answered {str(silent)[:80]!r}")
                failures += 1

        # ⚠️ Every payload this answered before the second event existed named no
        # event at all in this suite, and that reading is kept deliberately.
        print("\nAsserting a payload naming no event is read as the one that opens a session:")
        if str(as_block(answer({"cwd": str(adopted)}).get("hookSpecificOutput"))
               .get("additionalContext", "")) == pending:
            print("  ok                     the same answer, every rule in it")
        else:
            print("  FAIL                   a payload naming no event answered otherwise")
            failures += 1

        # The calls as the carrier makes them, from the command line to what is printed: a scope
        # dropped on the way hands over every rule in each call, past what the harness delivers.
        print("\nAsserting each registered call prints its own scope's rules and no other:")
        for scope in SCOPES:
            opened: Block = {"hook_event_name": OPENS_A_SESSION, "cwd": str(adopted)}
            printed = as_block(_parsed(_printed_by([SCOPE_FLAG, scope], opened)))
            handed = as_block(printed.get("hookSpecificOutput")).get("additionalContext")
            if handed == context(text, None, (scope,), str(adopted)) and handed != pending:
                print(f"  ok                     {SCOPE_FLAG} {scope}")
            else:
                print(f"  FAIL                   {SCOPE_FLAG} {scope} printed {str(handed)[:80]!r}")
                failures += 1

    print("\nAsserting the rule for text written before the reply reaches the session:")
    rule_text = text_before_the_reply(text)
    without_row = "\n".join(line for line in text.splitlines()
                            if not line.startswith(f"| {BEFORE_THE_REPLY} |"))
    if rule_text is None:
        print(f"  FAIL                   the register table carries no `{BEFORE_THE_REPLY}` row")
        failures += 1
    elif not reaches_under_its_citation(loaded, rule_text):
        print("  FAIL                   the row is absent from the context, or above its citation")
        failures += 1
    elif without_row == text or reaches_under_its_citation(context(without_row), rule_text):
        print("  FAIL                   a context with the row removed still read as carrying it")
        failures += 1
    else:
        print(f"  ok                     `{BEFORE_THE_REPLY}` under {REGISTER_CITATION}; "
              "red with the row removed")

    print("\nAsserting the rule for independent reads reaches the call that opens a session:")
    opening = context(text, None, (ALWAYS,))
    together = next(rule for rule in RULES if rule["anchor"] == TOGETHER_ANCHOR)
    header, rows = read_table(text, TOGETHER_ANCHOR)
    whole = rendered(together, header, rows, None)
    without_table = _plant_no_rows_left(text, TOGETHER_ANCHOR, rows)
    if not rows or whole not in opening:
        print("  FAIL                   the rule is absent from the `always` call, or not whole")
        failures += 1
    elif without_table == text or together["citation"] in context(without_table, None, (ALWAYS,)):
        print("  FAIL                   a surface without its table still read as carrying it")
        failures += 1
    else:
        print(f"  ok                     {len(rows)} row(s) under {together['citation']}; "
              "red with the table removed")

    print("\nAsserting the scopes share the rules out with none twice and none left:")
    blocks = [block for scope in SCOPES for block in context(text, None, (scope,)).split("\n\n---\n\n")]
    if sorted(blocks) == sorted(loaded.split("\n\n---\n\n")) and len(blocks) == len(RULES):
        print(f"  ok                     {len(blocks)} rule(s) over {len(SCOPES)} call(s)")
    else:
        print(f"  FAIL                   {len(blocks)} rule(s) over the scopes, not {len(RULES)}")
        failures += 1
    with tempfile.TemporaryDirectory() as directory:
        invited = [scope for scope in SCOPES if answer({"cwd": directory}, (scope,))]
    if invited == [ALWAYS]:
        print("  ok                     and an unconfigured project is invited by one of them")
    else:
        print(f"  FAIL                   an unconfigured project is answered by {invited}")
        failures += 1

    # ⛔ What the script prints is not what a session reads: past the limit the harness hands
    # over a preview, and a suite asserting the printed text alone stays green over it.
    print("\nAsserting every registered call is one the harness delivers whole:")
    calls = opening_calls(_parsed(CARRIER.read_text(encoding="utf-8")))
    deep = "/" + "a-long-directory-name/" * 12
    cut = cut_short(text, calls, deep)
    if calls and not cut:
        sizes = ", ".join(f"{' + '.join(c)} {len(context(text, deep, c, deep))}" for c in calls)
        print(f"  ok                     {sizes} of {DELIVERED_WHOLE} characters")
    else:
        for problem in cut or ["no registration of this script was found"]:
            print(f"  FAIL                   {problem}")
        failures += 1
    grown = text.replace(rows[0][1], rows[0][1] + " and more" * DELIVERED_WHOLE) if rows else text
    if grown != text and cut_short(grown, [(ALWAYS,)], None):
        print("  ok                     and a rule grown past the limit reddens")
    else:
        print("  FAIL                   a rule grown past the limit stayed green")
        failures += 1

    print("\nAsserting the command line names one scope, or none for every rule:")
    command_lines: list[tuple[list[str], tuple[str, ...] | None]] = [
        ([], SCOPES), ([SCOPE_FLAG, TREE], (TREE,)), ([SCOPE_FLAG], None),
        ([SCOPE_FLAG, "sometimes"], None), (["--unknown"], None)]
    for words, asked in command_lines:
        if scopes_in(words) == asked:
            print(f"  ok                     {' '.join(words) or 'no argument'}")
        else:
            print(f"  FAIL                   {words} read as {scopes_in(words)}")
            failures += 1

    print("\nAsserting the hook fails open and interrupts nothing:")
    out = io.StringIO()
    if hook(io.StringIO("not json at all"), out) == 0 and not out.getvalue():
        print("  ok                     a payload it cannot read is answered with silence")
    else:
        print(f"  FAIL                   a broken payload answered {out.getvalue()[:80]!r}")
        failures += 1

    print("\nAsserting the carrier still calls this script on both events it answers:")
    carrier = CARRIER.read_text(encoding="utf-8")
    problems = check_the_carrier_still_calls_this(carrier)
    if not problems:
        print("  ok                     the carrier as it stands registers this script")
    else:
        for problem in problems:
            print(f"  FAIL                   {problem}")
            failures += 1
    for label, carrier_plant in CARRIER_PLANTS:
        planted = carrier_plant(carrier)
        if planted == carrier:
            print(f"  FAIL                   {label}: the plant was a no-op")
            failures += 1
        elif check_the_carrier_still_calls_this(planted):
            print(f"  ok                     {label}")
        else:
            print(f"  FAIL                   {label}: stayed green")
            failures += 1

    failures += reminder_cases()

    print()
    if failures:
        print(f"{failures} assertion(s) failed.")
        return 1
    tree_scoped = [r for r in RULES if r["scope"] == TREE]
    print(
        f"{len(RULES)} rule(s) are read from the surface and handed to every session of a "
        f"project that states a configuration: {len(loaded)} characters of context over "
        f"{len(calls)} call(s). "
        f"{len(tree_scoped)} of them is live only in a tree, and is handed over again — live, naming "
        f"the tree — when the session enters one. A project that states none is invited to write "
        "one and handed nothing. Nothing here judges what a session then does."
    )
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv[:1] == [REMIND_FLAG]:
        return remind(sys.stdin) if len(argv) == 1 else 0
    scopes = scopes_in(argv)
    if scopes is None:
        print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
        return 2
    return hook(sys.stdin, scopes=scopes)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
