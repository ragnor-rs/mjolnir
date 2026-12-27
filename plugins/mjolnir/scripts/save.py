#!/usr/bin/env python3
"""The bookkeeping role's derivations: which thirds run, the artifact's form, and the store.

`session.parts` (§ 23), the save artifact and § 25's memory store are one role's
facts with more than one reader -- the role writes and a later pass reads -- so
the derivation lives here rather than in the role's own text. ⛔ **That is § 10's
rule for a branch name, one role over**: a form copied into a role's text is a
form allowed to disagree with the thing that holds a written artifact to it, and
the direction nothing reports is the reader accepting an artifact that is missing
what a resume needs.

⛔ **It states no rule of its own.** Which thirds there are, the order they run
in, when a save is owed and what the artifact is for are `../config/schema.md`
§ 23's; where the memory store is, which working directory may write it and what
an entry has to carry are § 25's. Both are read through the shared reader. What
this module owns is what none of its readers should perform twice:

  * **The thirds this project runs**, in the procedure's order rather than the
    order a configuration happens to list them in, each with what it reads and
    whether that mechanism is there at all.
  * **The form** of a save artifact: the fields a resuming pass needs, and the
    boundary vocabulary.
  * **The reading back** of a written artifact against that form -- which is both
    how the writing role checks what it wrote and how a resuming pass reads it,
    the same answer serving both because they are the same question asked from
    two sides.
  * **The memory store's location and the write decision** (§ 25): the path a
    project pinned or the answer that there is none to compose, and whether the
    working directory the session is standing in may write it -- *write*,
    *refuse*, or an answer nobody could establish, which is three values and
    never two.
  * **The memory entry's form, and its admission**: a fact carries where it came
    from and what it rests on, held at write time, because a store already
    carrying an unprovenanced fact cannot be read back into one that does not.
  * **The reading of one entry out of a store whose admission never ran** (§ 25):
    what the entry states, what it *reads as* where it states nothing, and which
    of three standings the fact is reported under -- current, **stale**, or
    unchecked.
  * **The locked append to the index**, which is the one file two sessions
    contend on.

⛔ **The fields are keys and never headings, and the prose under them is the
project's own.** § 8 fixes the language an artifact is written in per project, so
a form demanding English headings would be this module shipping one project's
vocabulary to every project -- the thing the surface refuses twice over. A key is
not prose: the value beside it is, in whatever language the project states.

⚠️ **What the round trip proves and what it does not.** `_save_suite.py` writes a
form, reads it back and asserts every field is recovered, which is the decidable
end of *resumable from the artifact alone*. What it cannot establish is whether
the prose a role wrote into those fields is enough for a person or a later
session to continue -- that is the *quoting* kind of check, green on prose
reworded into its opposite. ⛔ **So the residue is stated rather than implied**:
this holds that the form carries every field a resume asks for and that a written
artifact answers all of them, and the sufficiency of what is written in them is
read rather than enforced.

Usage:
    save.py [--skills-root DIR]        the thirds this project runs, in order --
                                       and, where the memory third is one of
                                       them, § 25's store and the write decision
    save.py form                       the fields a save artifact carries
    save.py check --file PATH          hold a written artifact to the form, and
                                       report what a resuming pass reads out of it
    save.py entry                      the fields a memory entry carries (§ 25)
    save.py recall --file PATH [--premise holds|broken|unchecked]
                                       read one written entry -- in the entry form
                                       or in the shape a store whose admission
                                       never ran holds -- and report what it
                                       states, what it reads as, and the standing
                                       the reader's own answer about its premise
                                       puts it under
    save.py memory [--skills-root DIR] [--standing-in DIR]
                                       where the store is, whether that directory
                                       may write it, and what the carrier leaves
                                       open
    save.py remember [--skills-root DIR] [--standing-in DIR]
                     --entry PATH --name FILE --line TEXT
                                       admit one entry, place it in the store
                                       under that name, and append its index line
                                       under a lock

Exit status, and ⛔ **four values rather than two**: 0 the artifact or entry
holds, the write happened, or the report was produced, 1 it does not hold or the
write was refused, 2 something that had to be read could not be -- the
configuration, the artifact's own file, or the entry's -- and 3 there is nothing
to answer about, this project mapping no bookkeeping role or stating no
configuration at all. ⚠️ **2 and 1 are apart on purpose**: an artifact whose file
could not be opened has not failed the form, and a role told it failed would
rewrite a file that is already right. ⚠️ The last is § 11's rule at a command
line: *no answer* collapsed into 0 reads as an artifact that passed, and into 1
as a role whose every save is wrong.

⚠️ **`memory` is the one subcommand whose non-zero status is not a fault.** A
refusal to write from a tree is that command working, so it exits 0 and says so;
the 1 is reserved for the decision nobody could establish, which is § 11's rule
again one command over.

⚠️ **`recall`'s 1 covers two unlike things, and `standing` is which.** An entry
that fails the form is a file to rewrite; a fact whose premise the reader reports
broken is a **stale** fact to re-measure or delete, and that one comes back with
`holds` **true** and no problems at all -- the entry being fine and the fact not.
⛔ So the 1 there reads *not a fact to use as current* rather than *it does not
hold*, and it is a 1 rather than a 0 because a stale fact sharing a current one's
status is the restatement § 25's standing rule exists against, read off the
status alone.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import re
import sys
from collections.abc import Iterator, Sequence
from typing import Callable, Optional, Protocol, TypedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402 -- the one reader, not a second parser
from _values import Block, Value


class Third(TypedDict):
    """One third this project runs, as `thirds` hands it back."""

    part: str
    reads: str
    available: bool
    placed: bool


class Field(TypedDict):
    """One field of a form, and what it carries."""

    field: str
    carries: str


class Form(TypedDict):
    """The save artifact's form, as `form` hands it back."""

    fields: list[Field]
    boundary: list[str]
    occasions: dict[str, str]
    optional: list[Field]
    writer: list[str]
    shape: str


class EntryForm(TypedDict):
    """The memory entry's form, as `entry_form` hands it back."""

    fields: list[Field]
    provenance: list[str]
    shape: str
    admission: str


class Recalled(TypedDict):
    """What `recalled` hands back about one entry."""

    shape: str
    holds: bool
    problems: list[str]
    read: Optional[Block]
    unstated: Optional[list[str]]
    reads_as: Optional[str]
    standing: Optional[str]
    report: list[str]


class Memory(TypedDict, total=False):
    """What `memory` hands back; which keys are present depends on the carrier."""

    carried: bool
    carrier: Value
    write_from: Value
    standing_in: str
    in_a_tree: Optional[bool]
    main_checkout: Optional[str]
    may_write: Optional[bool]
    store: Optional[str]
    index: Optional[str]
    unclosed: list[str]
    report: list[str]
    form: EntryForm


class Remembered(TypedDict, total=False):
    """What `remember` hands back; a write carries more keys than a refusal."""

    wrote: bool
    problems: list[str]
    where: Memory
    store: str
    index: str
    fact: str
    read: Optional[Block]
    unclosed: list[str]


class _Reads(Protocol):
    """What `thirds` and `memory` read of a configuration."""

    skills_root: str

    def get(self, path: str, default: Value = None) -> Value: ...

    def harness_derived_directories(self) -> dict[str, str]: ...


Closed = dict[str, tuple[list[str], str]]

# --- the thirds ------------------------------------------------------------
#
# ⛔ The order is procedure (§ 23) and the vocabulary is the surface's, so this
# table carries the order and reads the names out of the reader rather than
# listing them: a fourth third added to the surface arrives here unplaced, which
# `thirds` below reports rather than dropping.
#
# ⚠️ What each third reads is named and not resolved. Whether the port can write,
# whether a status's writer is this role's, and whether a store exists are each
# answered where they are configured, and a second answer here would be the
# duplication the whole toolkit exists to delete.
ORDER = ["tracker", "memory", "commit"]

READS = {
    "tracker": (
        "the tracker port's writes (§ 3) and the status writer model (§ 4.2) -- "
        "and no status whose writer is somebody else"
    ),
    "memory": (
        "the store § 25's `memory` block states, and which working directory that "
        "block lets a save write it from"
    ),
    "commit": "this role's own `commit.staging` entry (§ 6)",
}

# The third whose mechanism is a block of the project's rather than a capability
# of something else, and the key that carries it. ⛔ Availability is asked of the
# configuration rather than written down here: before § 25 this third had no
# store at all and was listed as unavailable unconditionally, and what replaced
# that is a question -- is the block there -- whose answer can be no again. ⚠️ It
# can be no on a *correct* project: § 1 resolves a work tree against its own
# surface, so a tree cut before § 25 states no block and the reader that ruled it
# marked none, which is the direction that fails safe.
MEMORY_THIRD = "memory"
MEMORY_KEY = "memory"


def _place(stated: list[str], carried: Callable[[str], bool] = lambda name: True) -> list[Third]:
    """The stated thirds in the procedure's order, whatever order they arrived in.

    ⛔ A seam of its own, so the ordering is asserted against a list written
    backwards rather than against a fixture that happens to be in the right
    order already -- an assertion written in the order it expects asserts the
    expectation and not the code.
    """
    placed = [name for name in ORDER if name in stated]
    # Anything the surface states that this module has no place for is reported
    # rather than lost: a third running in an order nothing decided is worse than
    # one reported as unplaced.
    unplaced = [name for name in stated if name not in ORDER]
    return [
        {
            "part": name,
            "reads": READS.get(name, "nothing this module can name"),
            "available": carried(name),
            "placed": name in ORDER,
        }
        for name in placed + unplaced
    ]


def thirds(configuration: _Reads) -> list[Third]:
    """Which thirds run here, in the procedure's order, each with its state."""
    stated = configuration.get("session.parts")

    def carried(name: str) -> bool:
        # ⛔ One third's availability is a question and the other two's is not:
        # the tracker third's mechanism is the port's own answer and the commit
        # third's is held by the reader refusing a mapped role with no staging,
        # so neither is answered a second time here (§ 23). The memory third's is
        # a block of the project's, and whether that block is there is a fact
        # this module can read.
        if name != MEMORY_THIRD:
            return True
        return configuration.get(f"{MEMORY_KEY}.carrier") is not None

    # ⛔ A value the reader has already refused cannot arrive here, and the
    # normalisation is still written: a string handed to `_place` is iterated
    # character by character, so the one shape that would read as a list of
    # thirds and be none is the one left out rather than guessed at.
    return _place(config.as_texts(stated), carried)


# --- the form --------------------------------------------------------------
#
# ⛔ Every field is required, and the list is what *resumable from the artifact
# alone* means in fields: a pass that reads this file and nothing else can say
# which item it is on, where the work is, what the item asks for and how much of
# that is answered, what is in the tree that is not in a commit, and what the
# last pass asked somebody. A field a project may omit would be a field a resume
# cannot rely on, which is the whole of what the artifact is for.
#
# ⚠️ `boundary` is first because it is the field that changes what a reader does
# with the rest: a save taken mid-item and one taken after the work was done
# license different next steps, and without it the two are indistinguishable.
FIELDS = [
    ("boundary", "which boundary this save was taken at"),
    ("item", "the work item, by identifier and title"),
    ("code_root", "the named code root the work is in (§ 1)"),
    ("branch", "the branch the claim is published on (§ 10)"),
    ("tree", "the tree the work happens in, or that there is none"),
    ("acceptance", "the item's stated condition, and which parts of it are answered"),
    ("committed", "what is committed, and what is in the tree and is not"),
    ("asked", "every question this pass asked and its answer, or that it is open"),
]

# The names this form gives § 23's five occasions, as the field's closed set. A
# save taken at a boundary this does not name is an artifact whose reader cannot
# tell what it is holding, so the value is refused rather than passed through.
#
# ⛔ The spellings are **this form's** and the surface states none of them, which
# is § 23's rule that the form is the carrier's rather than an omission. So a
# refusal here names the form and never the section: a message citing § 23 for
# these five tokens sends a person to a passage that does not carry them, which
# is worse than carrying the set here.
#
# `landed` is the one value written after the work rather than mid-item: the
# finishing role writes it once the merge is read back, the item moved and the
# tree released, so a reader tells it from the other four by this field alone.
#
# ⛔ Each name is printed with the occasion it is taken at, so a writer picks
# the value off what `form` prints rather than off this comment: a bare list
# hands a writer five tokens and no way to tell which one a landing is.
#
# ⚠️ What that leaves open is stated rather than closed: § 23 states *when* a
# save is owed in prose, and nothing holds these five names to that prose. An
# occasion added there and this set fall out of step with no check reporting it
# -- the same limit `READS` above carries, and the reason neither is written as
# though the surface decided it.
OCCASIONS: dict[str, str] = {
    "handoff": (
        "one role handed the item to the next: read in artifacts already "
        "written, and taken by no save"
    ),
    "compaction": "the window is about to be compacted",
    "session_end": "the session ends with no item in hand",
    "asked": "a person asks for a save",
    "landed": (
        "the item landed: the merge read back, the item moved and the tree "
        "released -- written by the finishing role, never by a save"
    ),
}
BOUNDARIES = list(OCCASIONS)

# Who wrote an artifact: the bookkeeping role, or the script the event before a
# compaction runs (§ 23), which reads only what a script can.
#
# ⛔ **Optional, and absent reads as `role`.** Every artifact written before this
# field existed is a role's, so reading the absence as a script's would let a
# snapshot outrank them; the absent reading is the one that fails safe. The
# script always writes it, so a snapshot is never mistaken for a role's work.
ROLE_WRITER = "role"
SCRIPT_WRITER = "script"
WRITERS = [ROLE_WRITER, SCRIPT_WRITER]
OPTIONAL_FIELDS = [
    ("writer", "who wrote the artifact: the bookkeeping role, or the compaction script"),
]

# The fields of this form whose value comes from a set, and what a reader loses
# where one is outside it. ⛔ Keyed by field so `_held` performs it for either
# form: a closed set is a property of a field rather than of a form, and a
# function taking one set for one named field would hold the other form's by
# nothing.
CLOSED: Closed = {
    "boundary": (
        BOUNDARIES,
        "A boundary a reader cannot place is a save it cannot tell mid-item from "
        "finished",
    ),
    "writer": (
        WRITERS,
        "A writer a reader cannot place is a snapshot it cannot tell from the "
        "role's own artifact",
    ),
}


def form() -> Form:
    """The fields a save artifact carries, and the boundary vocabulary."""
    return {
        "fields": [{"field": name, "carries": what} for name, what in FIELDS],
        "boundary": list(BOUNDARIES),
        "occasions": dict(OCCASIONS),
        "optional": [{"field": name, "carries": what} for name, what in OPTIONAL_FIELDS],
        "writer": list(WRITERS),
        "shape": (
            "one block of `field: value` pairs, the keys as spelled here and the "
            "values in the project's own language (§ 8)"
        ),
    }


def _held(
    text: str,
    fields: list[tuple[str, str]],
    closed: Closed,
    what: str,
    optional: list[tuple[str, str]] | None = None,
) -> tuple[Block | None, list[str]]:
    """(the fields a reader recovers, the problems holding the text to the form).

    ⛔ Parsed through the one reader's YAML rather than a grammar of its own: a
    written form is a configuration-shaped file, and a second parser for one
    format is the defect this module is an instance of refusing.

    ⛔ **One function for both of this module's forms**, and that is the rule
    rather than a convenience: the save artifact and § 25's memory entry are each
    a block of keys whose values a later pass reads, so a second copy of these
    arms would be a copy allowed to hold one of them to less than the other --
    and the half that drifted would be the newer one, with every assertion green.
    `closed` is the only thing that differs between them: the fields whose value
    comes from a set the form states.
    """
    try:
        document = config._load_yaml(text, what)
    except config.ConfigError as exc:
        return None, [str(exc)]
    # ⛔ An empty file is named as empty rather than by the type its parse
    # happened to produce: it is the commonest way this goes wrong — the role
    # created the file and wrote nothing into it — and a reader quoting a
    # language's type name at a person has reported the implementation instead
    # of the problem.
    if document is None:
        return None, [
            f"{what} is empty, so none of the form's fields can be read out "
            "of it: an empty file is a save that did not happen"
        ]
    if not isinstance(document, dict):
        return None, [
            f"{what} is not a block of fields, so none of the form's fields "
            "can be read out of it"
        ]

    problems: list[str] = []
    # ⛔ An optional field may be left out, and nothing else about it is relaxed:
    # written, it is held to every arm a required one is, so `writer: ""` is as
    # empty as any other field written empty.
    extra = list(optional or [])
    known = {name for name, _ in fields + extra}
    for name, carries in fields + [entry for entry in extra if entry[0] in document]:
        if name not in document:
            problems.append(f"`{name}` is missing, and it carries {carries}")
            continue
        value = document[name]
        if value is None or (isinstance(value, str) and not value.strip()):
            problems.append(
                f"`{name}` is written and empty, which reads as answered and is "
                f"not: it carries {carries}"
            )
            continue
        # ⛔ A structure is not an answer, and it passes every other arm here. A
        # field carries prose a later pass reads, so a mapping or a list under
        # one is a field a resume cannot read while the form reports it
        # answered. ⚠️ A number is accepted: an identifier is one.
        if isinstance(value, (dict, list)):
            problems.append(
                f"`{name}` carries a {'block' if isinstance(value, dict) else 'list'} "
                f"rather than an answer, so nothing reads what it carries: it "
                f"carries {carries}"
            )
            continue
        # ⛔ And a boolean is not an answer either, which the arms above all let
        # through: `false` is neither empty nor a container, so a field carrying
        # it reported as answered. ⚠️ A number is accepted on purpose — an
        # identifier is one — and the limit that leaves is stated rather than
        # closed: a field carrying `0` passes, because refusing it would refuse
        # an item numbered zero.
        if isinstance(value, bool):
            problems.append(
                f"`{name}` carries {str(value).lower()} rather than an answer, so "
                f"nothing reads what it carries: it carries {carries}"
            )
    # ⛔ Sorted by the key's text and not by the key, because a key YAML read as
    # a number sorts against a string and raises -- out of the one function whose
    # contract is to return problems rather than to fail.
    for name in sorted((key for key in document if key not in known), key=str):
        problems.append(
            f"`{name}` is not a field of the form, so whatever it carries is read "
            "by nothing. The form is this module's and not the writing role's"
        )
    for name, (allowed, why) in sorted(closed.items()):
        value = document.get(name)
        if value is not None and value not in allowed:
            problems.append(
                f"`{name}` is {value!r}; the form states {' | '.join(allowed)}. {why}"
            )
    recovered = {name: document.get(name) for name, _ in fields + extra}
    return recovered, problems


def read(text: str) -> tuple[Block | None, list[str]]:
    """(the fields a resuming pass reads, the problems holding it to the form)."""
    return _held(text, FIELDS, CLOSED, "the save artifact", OPTIONAL_FIELDS)


def writer_of(recovered: Block) -> str:
    """Who wrote an artifact `read` held: the field as written, `role` where absent."""
    stated = recovered.get("writer")
    return stated if isinstance(stated, str) and stated in WRITERS else ROLE_WRITER


# --- the artifacts an item has, and which one is fresh (§ 23) --------------
#
# ⛔ What a store holds for an item, which one a resume reads, and whether one is
# fresh enough that no snapshot is owed: the compaction script's question, read
# here. ⚠️ The Stop hook's question is another one -- whether a save was written
# for this tree within an age the project states -- and `save_owed.covered`
# answers it with a reading of its own. What the two share is `writer_of`: a
# snapshot never counts as the role's save for either.
#
# ⚠️ A store's layout is free: the role writes its artifact under a name of its
# own choosing, at the store's top or under `SAVES_DIR`. So the item an artifact
# is for is read off its own `item` field, never off its file name.
SAVES_DIR = "saves"
ARTIFACT_SUFFIXES = (".yaml", ".yml")
# The first identifier an `item` field names: a tracker key, or a bare number.
_FIRST_IDENTIFIER = re.compile(r"\b(?:[A-Z][A-Z0-9]+-[1-9]\d*|[1-9]\d*)\b")


def named_item(recovered: Block) -> str | None:
    """The item an artifact names: the first identifier its `item` field carries."""
    value = recovered.get("item")
    if isinstance(value, bool) or value is None:
        return None
    found = _FIRST_IDENTIFIER.search(str(value))
    return found.group(0) if found else None


def _by_time_then_path(entry: tuple[float, str, Block]) -> tuple[float, str]:
    return entry[0], entry[1]


def artifacts_for(item: str, store: str) -> list[tuple[str, Block]]:
    """Every artifact in `store` that the form holds and that names `item`, newest first.

    ⛔ An artifact the form refuses is not one of them: a file a resume cannot read
    is not a save, so it cannot make a snapshot unnecessary either.
    """
    found: list[tuple[float, str, Block]] = []
    for directory in (store, os.path.join(store, SAVES_DIR)):
        try:
            names = os.listdir(directory)
        except OSError:
            continue
        for name in names:
            path = os.path.join(directory, name)
            if not name.endswith(ARTIFACT_SUFFIXES) or not os.path.isfile(path):
                continue
            try:
                with open(path, encoding="utf-8") as handle:
                    recovered, problems = read(handle.read())
                stamp = os.path.getmtime(path)
            except (OSError, UnicodeDecodeError):
                continue
            if recovered is None or problems or named_item(recovered) != str(item):
                continue
            found.append((stamp, path, recovered))
    found.sort(key=_by_time_then_path, reverse=True)
    return [(path, recovered) for _stamp, path, recovered in found]


def last_change(tree: str) -> float | None:
    """The latest moment the tree's work moved: its last commit, or its newest uncommitted path.

    None where git cannot answer, which `fresh` reads as *not fresh*: an artifact
    whose freshness could not be read does not excuse a snapshot.
    """
    committed = _git(tree, "log", "-1", "--format=%ct")
    if committed is None or not committed.strip().isdigit():
        return None
    latest = float(committed.strip())
    # ⚠️ Paths only, from two lists, rather than one status line per path: the
    # helper strips its output, which would eat the leading space of a status
    # line and shift every path read off it.
    worked = _git(tree, "ls-files", "--modified", "--others", "--exclude-standard", "-z")
    staged = _git(tree, "diff", "--cached", "--name-only", "-z")
    if worked is None or staged is None:
        return None
    for name in (worked + "\0" + staged).split("\0"):
        if not name:
            continue
        with contextlib.suppress(OSError):
            latest = max(latest, os.path.getmtime(os.path.join(tree, name)))
    return latest


def fresh(path: str, tree: str) -> bool:
    """Whether the artifact at `path` was written after the tree's work last moved."""
    moved = last_change(tree)
    try:
        return moved is not None and os.path.getmtime(path) > moved
    except OSError:
        return False


def chosen(item: str, store: str, tree: str) -> tuple[str, Block] | None:
    """The artifact a resume reads for `item`: a fresh role's over any snapshot, however later.

    ⛔ **A snapshot never outranks a role's artifact.** The role's carries what a
    script cannot read -- the condition answered, the questions asked -- so a
    later, thinner snapshot is chosen only where no fresh artifact of the role's
    exists. With none fresh at all, nothing is chosen.
    """
    current = [(path, block) for path, block in artifacts_for(item, store) if fresh(path, tree)]
    for path, block in current:
        if writer_of(block) == ROLE_WRITER:
            return path, block
    return current[0] if current else None


# --- the memory store (§ 25) -----------------------------------------------
#
# ⛔ Three things the role must not perform for itself, for the reason the form
# above is here: each has more than one reader -- the bookkeeping role writes the
# store and the restoring role reads it -- and each is a question whose wrong
# answer is silent.
#
#   * **Where the store is**, which is a path the project states or an answer
#     that there is no path to compose.
#   * **Whether the working directory the session is standing in may write it**,
#     which is the only arm that turns § 25's measured hazard into something a
#     role can act on rather than a caution it has to remember.
#   * **What an entry carries**, which is the write-time admission § 25 states:
#     a fact with no provenance and no premise is a fact a later pass can only
#     restate.

# ⛔ The two readings an entry's provenance may carry, and the whole point of the
# set: a fact this pass observed and a fact it read somewhere and passed on are
# different evidence, and a store that renders them identically is a store where
# the second becomes the first by being read twice (§ 25).
PROVENANCE = ["measured", "repeated"]

# ⛔ The fields, by the same rule the artifact's are: every one required, and the
# list is what *checkable rather than restatable* means in fields. A reader with
# these four can say what the fact is, how it came to be believed, what it was
# established from, and what would have to change for it to stop being true --
# and § 24's obligation to check a recalled fact is takeable only with the last
# of those.
#
# ⚠️ `asof` is deliberately not among them, and the omission is stated rather
# than silent: a date says when the fact was written and not whether its premise
# still holds, so a form carrying one would answer staleness with a number that
# reads like an answer. What `premise` asks for is the check itself.
ENTRY_FIELDS = [
    ("fact", "the fact itself, in the project's own language (§ 8)"),
    ("provenance", "how it came to be believed -- " + " | ".join(PROVENANCE)),
    ("source", "what it was established from: the command, the file, the person"),
    ("premise", "what would have to change for it to stop being true"),
]

ENTRY_CLOSED: Closed = {
    "provenance": (
        PROVENANCE,
        "A fact whose provenance a reader cannot place is a fact that becomes "
        "measured by being read twice",
    ),
}


def entry_form() -> EntryForm:
    """The fields a memory entry carries, and the provenance vocabulary."""
    return {
        "fields": [{"field": name, "carries": what} for name, what in ENTRY_FIELDS],
        "provenance": list(PROVENANCE),
        "shape": (
            "one block of `field: value` pairs, the keys as spelled here and the "
            "values in the project's own language (§ 8)"
        ),
        "admission": (
            "an entry missing any of these is refused at write time rather than "
            "filtered at read time: a store already carrying an unprovenanced "
            "fact cannot be read back into one that does not (§ 25)"
        ),
    }


def read_entry(text: str) -> tuple[Block | None, list[str]]:
    """(what a reader recovers from an entry, the problems holding it to the form)."""
    return _held(text, ENTRY_FIELDS, ENTRY_CLOSED, "the memory entry")


# --- reading one entry out of a store whose admission never ran (§ 25) ------
#
# ⛔ The admission above runs at write time and is reachable only under a pinned
# store: under `derived` the command that performs it composes no path and writes
# nothing, so **no entry a store in that state holds went through it** and none
# that did not carries the two fields the rule requires. That is the third thing
# that carrier leaves open, and this is the half that makes the store it leaves
# readable at all.
#
# ⛔ **Read rather than refused, and each rule failing in the direction that
# under-claims.** A reading that refuses the whole entry tells its reader nothing
# about what they are holding; one that recovers the fact and names the absent
# fields leaves them with the fact and with the knowledge that it is neither
# provenanced nor checkable.
#
# ⛔ **And the reading is per entry and never per carrier.** Nothing stops an
# entry in the form from sitting in a derived store, and one that does reads back
# whole -- so this reads the entry it was handed and the carrier's report says
# what to *expect* rather than what every entry *is*. ⚠️ Found by review on this
# change, reproduced: the first form of both reports claimed no entry in such a
# store states either field, which this function falsifies for an entry somebody
# wrote in the form by hand.

# What a fact states nothing about its provenance reads as. ⛔ The whole of the
# failing-safe direction, in one name: `measured` is a value an entry has to
# state, and a store where its absence read as the better of the two is a store
# where a repeated fact becomes a measured one by being written without a field.
UNSTATED_READS_AS = "repeated"

# The standing a recalled fact is reported under, and ⛔ three rather than two.
# ⚠️ **Unlike `BOUNDARIES` above, the surface states these words**, and the
# difference is that § 25 spends a rule on one of them by name -- *reads as
# `repeated` and never as `measured`*, *reported stale and never current* -- which
# is unstatable without them. ⛔ So the two vocabularies are held to the surface
# by an arm of the suite rather than declared the carrier's and left to drift,
# which is the residue `BOUNDARIES` still carries and this one does not. Found by
# review on this change: the first form of § 25 named all three while the comment
# here said the surface named none.
CURRENT, STALE, UNCHECKED = "current", "stale", "unchecked"

# What a reader may answer about the premise, and what each answer puts the fact
# under. ⛔ The answer comes from the reader and never from the entry: the premise
# is read against the tree, which is the one part of this no command can take.
PREMISE_ANSWERS = {"holds": CURRENT, "broken": STALE, "unchecked": UNCHECKED}

# The fence a store's own entries are wrapped in where they carry one -- a
# leading YAML document, then prose. ⚠️ Named as a shape this module **reads**
# and never as one it writes: what `remember` admits is the entry form, and this
# is how the store a derived carrier hands over actually holds a fact.
FENCE = "---"

# A mark some editors write before the first character of a file. ⛔ Stripped
# before the fence is looked for, because it is invisible and `str.strip()` does
# not remove it -- so without this a correct store entry carrying one is refused
# under a message saying it is in no shape a store holds, which is false of it.
# Found by review on this change.
BYTE_ORDER_MARK = "﻿"


def _is_blank(text: str) -> bool:
    """Whether `text` carries nothing a reader could read as a fact.

    ⛔ Wider than `str.strip()`, which removes whitespace and leaves the format
    characters -- a zero-width space, a joiner, a byte-order mark. A body of
    those is empty to every reader and not to `strip`, so without this a fact
    comes back holding one invisible character. Found by review on this change.
    """
    import unicodedata  # noqa: PLC0415 -- the one arm that needs the table

    return all(
        character.isspace() or unicodedata.category(character) in ("Cf", "Cc")
        for character in text
    )


def _fenced(text: str) -> tuple[Block | None, str] | None:
    """(the leading document's keys, the prose after it), or None if unfenced.

    ⛔ **One foreign shape and not any shape**, which is § 25's rule read exactly:
    a leading document fenced off from prose, that being the shape the measured
    store holds. Anything else comes back `None` and is **refused** -- a file with
    no structure at all could be anything, and reading its whole text as a fact
    is the over-claiming direction this whole half is written against.

    ⛔ The keys come back and are **not mined for the form's fields**: a mapping
    invented here would be the procedure guessing another tool's vocabulary, and
    the guess actually on offer in the measured store is a subject label, which
    is not an evidence class (§ 25). They are returned so a reader can be told
    what shape the file is in, not so a field can be taken out of them.
    """
    lines = text.lstrip(BYTE_ORDER_MARK).splitlines()
    if not lines or lines[0].strip() != FENCE:
        return None
    for at in range(1, len(lines)):
        if lines[at].strip() == FENCE:
            head = "\n".join(lines[1:at])
            keys: Value
            try:
                keys = config._load_yaml(head, "the entry's leading document")
            except config.ConfigError:
                keys = None
            return (keys if isinstance(keys, dict) else None,
                    "\n".join(lines[at + 1:]))
    return None


def _no_reading(
    shape: str, problems: list[str], recovered: Block | None, report: list[str]
) -> tuple[int, Recalled]:
    """A refusal, and ⛔ with no reading manufactured beside it.

    ⛔ **The three reading fields are null rather than defaulted**, which is the
    whole of this function. ⚠️ Found by review on this change, reproduced: the
    first form filled them in from the failing-safe constants, so an entry in the
    form missing one field came back with `unstated` naming three fields its own
    `read` held, `reads_as` saying `repeated` where the entry said `measured`,
    and a report saying there was nothing to read a fact out of while `read`
    carried the fact. A refused entry has no standing, and a null says so where a
    default reads as an answer.
    """
    return 1, {
        "shape": shape,
        "holds": False,
        "problems": problems,
        "read": recovered,
        "unstated": None,
        "reads_as": None,
        "standing": None,
        "report": report,
    }


def recalled(text: str, premise: str = "unchecked") -> tuple[int, Recalled]:
    """(status, what a reader gets from one entry) -- § 25's read-time half.

    ⛔ **Two answers and not one**: what the entry *states*, and what it *reads
    as*. An entry that states no provenance reads as repeated, which is the only
    direction that does not turn a passed-on fact into a measured one by leaving
    a field out.

    ⛔ **And the standing is reported rather than implied.** A premise the reader
    checked and found broken makes the fact **stale**, which is § 24's rule given
    somewhere to land; a premise nothing checked leaves it unchecked; and
    *current* over an entry that states no premise is **refused**, that being the
    restatement the rule is against arriving through this very command.

    ⚠️ What comes back is narrower than it reads in three places, stated here
    rather than left to be inferred. `shape` is the form the entry was **read
    against** and not a claim about what the file is. `holds` is about that form
    alone -- a refusal of the *reader's own answer* leaves it true, the entry
    being fine and the answer not. And ⛔ **`unstated`, `reads_as` and `standing`
    are null wherever nothing was decided**: on an entry that holds no form, and
    on an answer about the premise outside the three. A default there reads as an
    answer nobody gave.
    """
    recovered, problems = read_entry(text)
    shape = "the entry form"
    unstated: list[str] = []
    report: list[str] = []
    if problems:
        # ⛔ The store's own shape, tried only once the form has failed -- so an
        # entry that holds the form is never read through the lenient arm, and
        # the admission's own refusals keep every bit of their reach.
        fenced = _fenced(text)
        if fenced is None:
            return _no_reading(
                shape, problems, recovered,
                [
                    "Read against the entry form, which it does not hold, and it "
                    "is not in the one shape a store holds either -- a leading "
                    "document fenced off from prose. ⛔ So no reading is produced: "
                    "`unstated`, `reads_as` and `standing` are null rather than "
                    "defaulted, and what `read` carries is whatever the form could "
                    "recover out of a file that failed it -- never a fact this "
                    "command stands behind (§ 25)."
                ],
            )
        keys, body = fenced
        shape = "the store's own"
        lenient: Block = {name: None for name, _ in ENTRY_FIELDS}
        lenient["fact"] = None if _is_blank(body) else body.strip()
        recovered = lenient
        unstated = sorted(name for name, _ in ENTRY_FIELDS if lenient[name] is None)
        problems = []
        report.append(
            f"This entry is in the store's own shape rather than the entry form, "
            f"so it went through none of § 25's admission: the fields it does not "
            f"carry are {', '.join('`' + name + '`' for name in unstated)}, and "
            "⛔ no key of its leading document is read as one of them -- the one "
            "on offer is a subject label and not an evidence class."
        )
        if keys is None:
            # ⚠️ Three states in one arm and the sentence names all three, rather
            # than reporting a parse that failed: a head that is empty and a head
            # that is a list both arrive here having parsed cleanly. Found by
            # review on this change.
            report.append(
                "Its leading document is not a block of keys -- it is empty, or it "
                "is not a mapping, or it did not parse -- which changes nothing "
                "about the fields above: none of them would have been taken out of "
                "it either way (§ 25)."
            )
        # ⛔ A fact is the one thing a reading cannot do without, so an entry in
        # this shape with nothing under its fence is refused rather than handed
        # back as a fact that is empty.
        if lenient["fact"] is None:
            return _no_reading(
                shape,
                [
                    "the entry carries nothing a reader could read after its "
                    "leading document, so there is no fact to recall out of it at "
                    "all (§ 25)"
                ],
                recovered, report,
            )

    stated = (recovered or {}).get("provenance")
    reads_as = stated if isinstance(stated, str) and stated in PROVENANCE else UNSTATED_READS_AS
    if not (isinstance(stated, str) and stated in PROVENANCE):
        report.append(
            f"`provenance` is unstated, so this fact reads as **{UNSTATED_READS_AS}** "
            f"rather than as measured: ⛔ `measured` is a value an entry has to "
            "state, and its absence is not the permissive reading of it (§ 25)."
        )

    # ⛔ The reader's answer, held to the three words before it is acted on: a
    # fourth would otherwise arrive as a standing nothing names.
    #
    # ⛔ **And it produces no standing at all**, which is the arm apart from the
    # two below it: nothing was decided about the fact, so `unchecked` here would
    # report a reading nobody took. ⚠️ Unreachable through the command line,
    # argparse holding the three; live for every in-process caller, this module's
    # own suite included. Found by review on this change.
    if premise not in PREMISE_ANSWERS:
        return 1, {
            "shape": shape,
            "holds": True,
            "problems": [
                f"the premise was answered {premise!r}; the three a reader may give "
                f"are {' | '.join(sorted(PREMISE_ANSWERS))}, and nothing was "
                "decided about the fact (§ 25)"
            ],
            "read": recovered,
            "unstated": unstated,
            "reads_as": reads_as,
            "standing": None,
            "report": report,
        }
    standing = PREMISE_ANSWERS[premise]
    # ⛔ *Current* over an entry stating no premise is refused, which is the arm
    # the whole standing exists for: there was nothing to check, so a reader
    # answering that it holds has asserted the fact rather than checked it.
    #
    # ⛔ **Absent and never falsy**, which is the one test that agrees with the
    # form above. `_held` accepts `premise: 0` -- a number being how an identifier
    # arrives, so the arm that refuses a boolean lets a zero through -- and a
    # truthiness test here would then refuse it as *stating none*, which is a
    # refusal whose own message is false about the entry. Found by review on this
    # change; the direction was safe and the sentence was not.
    #
    # ⛔ **And `broken` over the same entry is *not* refused**, which is an
    # asymmetry and not an oversight: a reader who has found the fact wrong has
    # found that out whatever the entry says, and `stale` under-claims where
    # `current` over-claims. ⚠️ So the two refusals are not symmetric and § 25
    # states the argument. Found by review on this change, which raised the
    # asymmetry as unstated rather than as wrong.
    if standing == CURRENT and (recovered or {}).get("premise") is None:
        return 1, {
            "shape": shape,
            "holds": True,
            "problems": [
                "the premise was answered as holding and the entry states none, so "
                "nothing was checked: ⛔ a fact reported current on an unstated "
                "premise is the restatement § 24 refuses, arriving through the "
                "command written to prevent it (§ 25)"
            ],
            "read": recovered,
            "unstated": unstated,
            "reads_as": reads_as,
            "standing": UNCHECKED,
            "report": report,
        }
    if standing == CURRENT:
        report.append(
            "The premise above was checked by whoever ran this and reported as "
            "holding, so the fact is **current** -- ⛔ on that reading and not on "
            "this command's, which checks nothing (§ 24)."
        )
    elif standing == STALE:
        report.append(
            "The premise above was checked and does not hold, so the fact is "
            "**stale**: ⛔ reported as stale and never restated as current, and "
            "the entry is re-measured or deleted rather than read again (§ 24, "
            "§ 25)."
        )
    else:
        report.append(
            "The premise has not been checked by this command and cannot be: it is "
            "read against the tree by whoever reads the fact. ⛔ Report the fact "
            "with its premise, or report it unchecked -- never as current (§ 24, "
            "§ 25)."
        )
    return (1 if standing == STALE else 0), {
        "shape": shape,
        "holds": True,
        "problems": [],
        "read": recovered,
        "unstated": unstated,
        "reads_as": reads_as,
        "standing": standing,
        "report": report,
    }


def _git(where: str, *args: str) -> str | None:
    """One read-only git answer from `where`, or None where git cannot give one."""
    import subprocess  # noqa: PLC0415 -- the only arm that needs a process

    try:
        done = subprocess.run(
            ["git", "-C", where, *args],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def standing_in_a_tree(where: str) -> tuple[bool | None, str | None]:
    """(whether `where` is a linked worktree, the main checkout's path).

    ⛔ Asked of git and never of the configuration, which is the whole substance
    of this function. § 1 resolves a work tree against that tree's own files, so
    a session standing in a tree resolves the *tree* as its skills root -- which
    means comparing a working directory against the resolved root answers `yes,
    this is the checkout` in exactly the case § 25 is written about.

    ⚠️ `None` where git could not answer, and it is returned rather than
    defaulted: a working directory nothing could place is reported unplaced, and
    the permissive reading of it is the one that writes a tree's own store
    (§ 11's rule that a report names what it could not establish).
    """
    own = _git(where, "rev-parse", "--path-format=absolute", "--git-dir")
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not own or not shared:
        return None, None
    checkout = os.path.dirname(os.path.normpath(shared))
    return os.path.normpath(own) != os.path.normpath(shared), checkout


# --- the plan a person stated for the next session -----------------------------
#
# ⛔ Kept in the repository's own git directory, the one every tree of it shares
# (`--git-common-dir`), and nowhere a project has to configure: a plan has to be
# readable by the next session whether or not an artifact store is carried, and
# it is neither a memory entry (a fact checked against the tree) nor a record a
# gate reads. Untracked by construction, so no commit carries it and no tree
# removal takes it (§ 24).
#
# ⛔ **One plan per branch**, never one per repository: sibling trees are the
# ordinary way parallel sessions work here, and a single file let one session's
# save overwrite the plan another stated -- which the other's load then opened
# with as its own. Found by review on this change, reproduced. A tree with no
# plan of its own reads the plan stated in the main checkout, named as that.

PLAN_DIR = "mjolnir"
PLAN_SUBDIR = "plans"


class Retirement(TypedDict):
    """When the person said to drop a plan, when the carrier recorded it, and their words."""

    said: str
    recorded: str
    word: str


class ReplacedPlan(TypedDict):
    """The plan a later one replaced: its steps, when it was stated, and its retirement if any."""

    steps: list[str]
    stated: str
    retired: Optional[Retirement]


class RetiredPlan(TypedDict):
    """A branch's plan file after a retire: the plan as it stood, whole, and the retirement."""

    steps: list[str]
    stated: str
    recorded: str
    branch: str
    replaced: Optional[ReplacedPlan]
    retired: Retirement


class Confirmation(TypedDict):
    """When the person said a plan still stands, and when the carrier recorded it."""

    said: str
    recorded: str


class _PlanBase(TypedDict):
    steps: list[str]
    stated: str
    recorded: str
    branch: str
    replaced: Optional[ReplacedPlan]


class Plan(_PlanBase, total=False):
    """The plan as the person stated it: their steps in their order, and when.

    `confirmed` is present only where the person said, after landings since it was stated, that
    the plan still stands (§ 24); a plan recorded later carries none.
    """

    confirmed: Confirmation


class PlanReading(TypedDict):
    """Where the plan lives, the plan or `None`, whose it is, and what was not established."""

    path: Optional[str]
    plan: Optional[Plan]
    stated_on: Optional[str]
    from_checkout: bool
    unestablished: Optional[str]


def _branch_of(where: str) -> str | None:
    """The branch `where` has checked out, `HEAD` where it is detached, None where git cannot say."""
    # ⚠️ The symbolic name first: a repository with no commit yet has a branch and
    # no `HEAD` commit, and `rev-parse --abbrev-ref` answers nothing for it.
    named = _git(where, "symbolic-ref", "--short", "-q", "HEAD")
    if named:
        return named
    return "HEAD" if _git(where, "rev-parse", "--verify", "-q", "HEAD") else None


def _plan_file(shared: str, branch: str) -> str:
    slug = "".join(one if one.isalnum() or one in "._-" else "_" for one in branch) or "_"
    return os.path.join(shared, PLAN_DIR, PLAN_SUBDIR, slug + ".json")


def plan_path(where: str) -> str | None:
    """The plan's file for the branch `where` has checked out, or None where git cannot say."""
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    branch = _branch_of(where)
    return _plan_file(shared, branch) if shared and branch else None


def _retirement(value: config.Value) -> Optional[Retirement]:
    """A `retired` block as three texts, or None where it is not one."""
    block = config.as_block(value)
    said, recorded, word = block.get("said"), block.get("recorded"), block.get("word")
    if isinstance(said, str) and isinstance(recorded, str) and isinstance(word, str):
        return {"said": said, "recorded": recorded, "word": word}
    return None


def _read_plan_record(
    path: str,
) -> tuple[Optional[Plan], Optional[RetiredPlan], Optional[str]]:
    """(the current plan the file holds, the retired plan it holds, what could not be read).

    ⛔ A retirement record is *no plan on this branch*, never an unreadable file: a reader
    applies it as absent, so a tree whose own plan was retired reads the main checkout's
    plan as a tree that never had one does (§ 24).
    """
    if not os.path.exists(path):
        return None, None, None
    try:
        with open(path, encoding="utf-8") as handle:
            raw: object = json.load(handle)
    except (OSError, ValueError) as exc:
        return None, None, f"the plan at {path} could not be read: {exc}"
    held = config.as_block(config.as_value(raw))
    steps = held.get("steps")
    stated = held.get("stated")
    if not isinstance(steps, list) or not all(isinstance(one, str) for one in steps) \
            or not isinstance(stated, str):
        return None, None, (
            f"the plan at {path} does not carry `steps` as a list of text and `stated` as text"
        )
    branch = held.get("branch")
    recorded = held.get("recorded")
    earlier = config.as_block(held.get("replaced"))
    earlier_steps = earlier.get("steps")
    earlier_stated = earlier.get("stated")
    replaced: Optional[ReplacedPlan] = None
    if isinstance(earlier_steps, list) and isinstance(earlier_stated, str):
        replaced = {"steps": [str(one) for one in earlier_steps], "stated": earlier_stated,
                    "retired": _retirement(earlier.get("retired"))}
    if "retired" in held:
        retired = _retirement(held.get("retired"))
        if retired is None:
            return None, None, (
                f"the plan at {path} carries `retired` without `said`, `recorded` and `word` "
                "as text"
            )
        return None, {"steps": [str(one) for one in steps], "stated": stated,
                      "recorded": recorded if isinstance(recorded, str) else "",
                      "branch": branch if isinstance(branch, str) else "",
                      "replaced": replaced, "retired": retired}, None
    plan: Plan = {
        "steps": [str(one) for one in steps],
        "stated": stated,
        "recorded": recorded if isinstance(recorded, str) else "",
        "branch": branch if isinstance(branch, str) else "",
        "replaced": replaced,
    }
    # A confirmation that is not two texts is read as none, so the start asks again rather
    # than taking a broken record for the person's word (§ 24).
    confirmed = config.as_block(held.get("confirmed"))
    said, stamped = confirmed.get("said"), confirmed.get("recorded")
    if isinstance(said, str) and isinstance(stamped, str):
        plan["confirmed"] = {"said": said, "recorded": stamped}
    return plan, None, None


def _read_plan_file(path: str) -> tuple[Optional[Plan], Optional[str]]:
    """(the current plan the file holds or None where there is none, what could not be read)."""
    plan, _retired, unread = _read_plan_record(path)
    return plan, unread


def read_plan(where: str) -> PlanReading:
    """The plan recorded for the branch `where` stands on, else the main checkout's.

    ⛔ Three answers and never two: a plan, no plan recorded, and a store nothing
    could place or read -- the last named, so a load never says *no plan* over a
    file it could not open.
    """
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    branch = _branch_of(where)
    if not shared:
        # No repository: nowhere a plan could have been recorded, which is not a
        # plan that could not be read.
        return {"path": None, "plan": None, "stated_on": None, "from_checkout": False,
                "unestablished": None}
    if not branch:
        return {"path": None, "plan": None, "stated_on": None, "from_checkout": False,
                "unestablished": (
                    f"git placed a repository at {where!r} and no branch in it, so which "
                    "plan is this session's is unknown"
                )}
    path = _plan_file(shared, branch)
    plan, unread = _read_plan_file(path)
    if plan is not None or unread is not None:
        return {"path": path, "plan": plan, "stated_on": branch if plan else None,
                "from_checkout": False, "unestablished": unread}
    # Nothing on this branch: the plan the main checkout's branch carries, which is
    # where a person who states a plan for the project rather than an item stands.
    checkout_branch = _branch_of(os.path.dirname(os.path.normpath(shared)))
    if checkout_branch and checkout_branch != branch:
        checkout_path = _plan_file(shared, checkout_branch)
        plan, unread = _read_plan_file(checkout_path)
        if plan is not None or unread is not None:
            return {"path": checkout_path, "plan": plan,
                    "stated_on": checkout_branch if plan else None,
                    "from_checkout": True, "unestablished": unread}
    return {"path": path, "plan": None, "stated_on": None, "from_checkout": False,
            "unestablished": None}


def record_plan(where: str, steps: list[str], stated: str, now: str) -> PlanReading:
    """Record the person's plan for the branch `where` stands on, replacing any earlier one.

    The plan it replaced is kept beside it, steps and all, so a load can say what
    the person stated before and when. ⛔ An empty plan is refused rather than
    recorded: a plan with no steps reads as *no plan* to every reader, and clearing
    one is not what a person stating a plan asked for. ⛔ So is a plan with no
    statement of when the person stated it: the save's own time is not that.
    """
    words = [one.strip() for one in steps if one.strip()]
    if not words:
        raise ValueError("a plan carries at least one step, in the person's own words")
    if not stated.strip():
        raise ValueError("a plan carries when the person stated it; the save's own time is not that")
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    branch = _branch_of(where)
    if not shared or not branch:
        raise ValueError(
            f"git could not place a repository and a branch at {where!r}, so the plan has "
            "nowhere to go"
        )
    path = _plan_file(shared, branch)
    with _plan_lock(path):
        earlier, retired, _unread = _read_plan_record(path)
        replaced: Optional[ReplacedPlan] = None
        if earlier:
            replaced = {"steps": earlier["steps"], "stated": earlier["stated"], "retired": None}
        elif retired:
            # A retired plan is still the plan this one replaced: its history goes on.
            replaced = {"steps": retired["steps"], "stated": retired["stated"],
                        "retired": retired["retired"]}
        plan: Plan = {
            "steps": words,
            "stated": stated.strip(),
            "recorded": now,
            "branch": branch,
            "replaced": replaced,
        }
        _write_plan_file(path, plan)
    return {"path": path, "plan": plan, "stated_on": branch, "from_checkout": False,
            "unestablished": None}


@contextlib.contextmanager
def _plan_lock(path: str) -> Iterator[None]:
    """Hold an exclusive lock on the branch's plan across a read and the write it decides.

    ⚠️ Where the platform has no `fcntl` the write still happens unlocked, as the index's
    append does; every runner this is held on is POSIX.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lock = _locking()
    handle = open(path + ".lock", "a", encoding="utf-8")
    try:
        if lock is not None:
            lock[0](handle.fileno(), lock[1])
        yield
    finally:
        if lock is not None:
            lock[0](handle.fileno(), lock[2])
        handle.close()


def _write_plan_file(path: str, held: Plan | RetiredPlan) -> None:
    """Replace the plan's file whole with `held`."""
    import tempfile  # noqa: PLC0415 -- only the plan's write needs a scratch file

    os.makedirs(os.path.dirname(path), exist_ok=True)
    # ⚠️ A scratch name of its own per write, so two saves racing on one branch each
    # replace the file whole rather than writing into one shared partial file.
    handle_no, partial = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".partial")
    with os.fdopen(handle_no, "w", encoding="utf-8") as handle:
        json.dump(held, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(partial, path)


class PlanRetired(TypedDict):
    """Where the retired plan lived, the record written, and the plan this place shows now."""

    path: str
    retired: RetiredPlan
    now_shows: Optional[str]


def retire_plan(where: str, said: str, word: str, now: str) -> PlanRetired:
    """Retire the plan recorded for the branch `where` stands on, on the person's word.

    ⛔ Only a plan of the branch's own: a tree showing the main checkout's plan is
    refused, so a retire from one tree never drops a plan every sibling tree reads.
    The file keeps the plan beside the retirement, which is its history (§ 24).
    """
    if not said.strip():
        raise ValueError("a retire carries when the person said to drop the plan; the save's "
                         "own time is not that")
    if not word.strip():
        raise ValueError("a retire carries the person's own words, verbatim")
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    branch = _branch_of(where)
    if not shared or not branch:
        raise ValueError(
            f"git could not place a repository and a branch at {where!r}, so there is no plan "
            "to retire"
        )
    path = _plan_file(shared, branch)
    if not os.path.exists(path):
        # Refused before any lock, which would itself be a file on a branch with no plan.
        shown = read_plan(where)
        if shown["from_checkout"] and shown["plan"] is not None:
            raise ValueError(
                f"no plan is recorded on `{branch}`: this tree shows the plan stated on "
                f"`{shown['stated_on']}` in the main checkout, and a retire of it is run "
                "from the main checkout."
            )
        raise ValueError(f"no plan is recorded on `{branch}`, so there is nothing to retire.")
    # ⛔ The read and the write under one lock, so a plan another session records on this
    # branch between them is never overwritten by a retirement of the plan before it.
    with _plan_lock(path):
        plan, retired, unread = _read_plan_record(path)
        if unread is not None:
            raise ValueError(f"{unread}. ⛔ Unread, not retired: the file is left as it was.")
        if retired is not None:
            raise ValueError(
                f"the plan on `{branch}` was already retired, said "
                f"{retired['retired']['said']} on the word \"{retired['retired']['word']}\"; "
                "there is nothing to retire."
            )
        if plan is None:
            raise ValueError(f"no plan is recorded on `{branch}`, so there is nothing to retire.")
        record: RetiredPlan = {
            "steps": plan["steps"], "stated": plan["stated"], "recorded": plan["recorded"],
            "branch": branch, "replaced": plan["replaced"],
            "retired": {"said": said.strip(), "recorded": now, "word": word.strip()},
        }
        _write_plan_file(path, record)
    after = read_plan(where)
    return {"path": path, "retired": record,
            "now_shows": after["stated_on"] if after["from_checkout"] else None}


def zoned_time(text: str) -> Optional[datetime.datetime]:
    """`text` as an ISO 8601 time carrying its zone, or None: a date alone, a time with no zone
    and free words are not a time a landing can be compared with (§ 24)."""
    written = text.strip()
    # ⚠️ A trailing `Z` is spelled out, since `fromisoformat` takes it only from Python 3.11.
    written = written[:-1] + "+00:00" if written.endswith(("Z", "z")) else written
    try:
        parsed = datetime.datetime.fromisoformat(written)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def confirm_plan(where: str, said: str, now: str) -> Plan:
    """Record beside the branch's own plan that the person said it still stands, and when.

    ⛔ The plan's steps, statement and history are left as they were: the confirmation is what
    the start reads against later landings, never a restatement (§ 24). Refused, writing
    nothing, as a retire is: no plan, a retired one, an unreadable file, a tree that only shows
    the main checkout's plan -- and a `said` that is not a time with its zone.
    """
    if zoned_time(said) is None:
        raise ValueError(f"`said` must be an ISO 8601 time with its zone, and {said!r} is not")
    shared = _git(where, "rev-parse", "--path-format=absolute", "--git-common-dir")
    branch = _branch_of(where)
    if not shared or not branch:
        raise ValueError(
            f"git could not place a repository and a branch at {where!r}, so there is no plan "
            "to confirm"
        )
    path = _plan_file(shared, branch)
    if not os.path.exists(path):
        shown = read_plan(where)
        if shown["from_checkout"] and shown["plan"] is not None:
            raise ValueError(
                f"no plan is recorded on `{branch}`: this tree shows the plan stated on "
                f"`{shown['stated_on']}` in the main checkout, and it is confirmed from there."
            )
        raise ValueError(f"no plan is recorded on `{branch}`, so there is nothing to confirm.")
    with _plan_lock(path):
        plan, retired, unread = _read_plan_record(path)
        if unread is not None:
            raise ValueError(f"{unread}. ⛔ Unread, not confirmed: the file is left as it was.")
        if retired is not None or plan is None:
            raise ValueError(f"no plan is recorded on `{branch}`, so there is nothing to confirm.")
        plan["confirmed"] = {"said": said.strip(), "recorded": now}
        _write_plan_file(path, plan)
    return plan


def memory(configuration: _Reads, standing_in: str) -> Memory:
    """§ 25's store, the write decision for one working directory, and what is open.

    ⛔ The decision is three-valued and never two: write, refuse, and *could not
    be established*. The third is the one a report collapses into a permission by
    accident, and collapsing it writes a tree's own store and says it succeeded.
    """
    carrier = configuration.get(f"{MEMORY_KEY}.carrier")
    if carrier is None:
        return {
            "carried": False,
            "carrier": None,
            "may_write": None,
            "store": None,
            "index": None,
            "unclosed": [],
            "report": [
                "No `memory` block is carried, so there is no store for the memory "
                "third to write and this pass composes no path (§ 25). ⛔ Not that "
                "the third ran: a surface older than § 25 marks no such block, so "
                "a tree cut before it reads as a project that states none."
            ],
        }
    # ⛔ The project's stated absence, answered before anything below reads a key
    # that carrier refuses. ⚠️ Found by review on this change, reproduced: without
    # this arm a project keeping no memory fell through to the `derived` branch
    # and was told *the store is the harness's own* -- naming a carrier it does
    # not state, reporting two hazards it does not have, and handing back a write
    # decision about a store that does not exist. ⛔ Reachable rather than
    # theoretical: the restoring role runs whatever `session.parts` says, so it
    # asks this question on exactly those projects.
    if carrier == "none":
        reason = configuration.get(f"{MEMORY_KEY}.absent_reason")
        return {
            "carried": False,
            "carrier": carrier,
            "may_write": None,
            "store": None,
            "index": None,
            "unclosed": [],
            "report": [
                "No memory store is carried (`memory.carrier: none`), so the memory "
                "third does not run and there is nothing for a restoring pass to "
                f"check a recalled fact against: {' '.join(str(reason).split())} "
                "⛔ Not a store that is empty, and not a write refused: there is no "
                "store (§ 25)."
            ],
        }
    write_from = configuration.get(f"{MEMORY_KEY}.write_from")
    in_a_tree, checkout = standing_in_a_tree(standing_in)

    report: list[str] = []
    unclosed: list[str] = []
    out: Memory = {
        "carried": True,
        "carrier": carrier,
        "write_from": write_from,
        "standing_in": os.path.abspath(standing_in),
        "in_a_tree": in_a_tree,
        "main_checkout": checkout,
        "store": None,
        "index": None,
        "unclosed": unclosed,
        "report": report,
    }

    if carrier == "path":
        # ⚠️ Expanded here and not by the reader, which is § 11's rule for the
        # artifact store's own path one facet over: the reader keeps what a
        # project wrote, and the role's command is what resolves `~` and a shell
        # variable in it. Relative is relative to the skills root, like every
        # path on this surface (§ 1).
        stated = configuration.get(f"{MEMORY_KEY}.store")
        named = configuration.get(f"{MEMORY_KEY}.index")
        # ⛔ Unanswered rather than stringified, which is what the first form of
        # this did: `str(None)` is a path called `None`, so a configuration this
        # reader had not refused -- one held to a surface whose conditional marker
        # predates these keys (§ 1) -- would have had its store composed as a
        # directory named after a Python literal, and written to. Found by review.
        if not isinstance(stated, str) or not isinstance(named, str):
            report.append(
                "`memory.carrier: path` with no `store` and `index` to resolve, so "
                "where the store is could not be established and this pass "
                "composes no path (§ 25). ⛔ Reported unanswered rather than "
                "guessed: the surface requires both keys under this carrier, so "
                "meeting this means the configuration was held to a surface that "
                "does not."
            )
            out["may_write"] = None
            return out
        resolved = os.path.expanduser(os.path.expandvars(stated))
        if not os.path.isabs(resolved):
            resolved = os.path.join(os.path.abspath(configuration.skills_root), resolved)
        store = os.path.normpath(resolved)
        out["store"] = store
        out["index"] = os.path.join(store, named)
        stale = configuration.harness_derived_directories().get(f"{MEMORY_KEY}.store")
        if stale:
            report.append(stale)
        unclosed.append(
            "The store the project pinned is the store the procedure writes, and "
            "nothing here holds it to being the store the harness writes: two of "
            "them held apart by nobody is the same defect one level out (§ 25)."
        )
    else:
        # ⛔ **Read out of the one reader and never written again here.** The
        # configuration reader reports the same list in `unavailable()`, and a
        # second copy is a copy allowed to price this carrier differently -- which
        # is measurably what happened, both reports naming two while the carrier
        # already left three open. ⚠️ Found by review on this change: its first
        # form kept the copy and added a suite arm comparing the two subject by
        # subject, which is synchronising a restated enumeration rather than
        # deleting it. The arm went with the copy.
        unclosed += [f"{line} (§ 25)." for line in config.DERIVED_LEAVES_OPEN]
        report.append(
            "The store is the harness's own (`memory.carrier: derived`), so this "
            "pass composes no path to it and the third is run through whatever "
            "the harness hands the session (§ 25)."
        )

    # ⛔ Held to the two words before any branch below quotes one of them. ⚠️ Each
    # of those branches names `main_tree` in its message, so an absent key -- § 1's
    # work-tree case again, a configuration held to a surface whose conditional
    # marker predates this key -- would have had the decision reported under a
    # value the project never stated. Found by review on this change.
    if write_from not in ("main_tree", "any_tree"):
        report.append(
            f"`memory.write_from` is {write_from!r} rather than one of the two "
            "words § 25 states, so which working directory may refresh memory "
            "could not be established. ⛔ Reported unanswered rather than read as "
            "either: the permissive reading of it writes a tree's own store."
        )
        out["may_write"] = None
        return out
    if write_from == "any_tree":
        out["may_write"] = True
        report.append(
            "`memory.write_from: any_tree`, so the memory third runs from this "
            "working directory and writes the configured store rather than the "
            "one the directory would derive (§ 25)."
        )
    elif in_a_tree is None:
        # ⛔ Unanswered, and never read as the checkout. The permissive reading
        # here is the one that writes a tree's own store and reports success.
        out["may_write"] = None
        report.append(
            "`memory.write_from: main_tree`, and whether this working directory "
            "is a linked tree or the checkout could not be established -- git "
            "answered neither `--git-dir` nor `--git-common-dir`. ⛔ Reported "
            "unanswered rather than as the checkout (§ 11): the permissive "
            "reading is the one that writes a tree's own store."
        )
    elif in_a_tree:
        out["may_write"] = False
        report.append(
            "`memory.write_from: main_tree` and this working directory is a "
            "linked tree, so the memory third **refuses** here and the refusal is "
            f"named: the checkout it would run from is {checkout!r} (§ 25)."
        )
    else:
        out["may_write"] = True
        report.append(
            "`memory.write_from: main_tree` and this working directory is the "
            "checkout, so the memory third runs here (§ 25)."
        )
    return out


def _contained(name: str) -> str | None:
    """The problem with `name` as a file inside the store, or None.

    ⛔ The role hands a name over and **this** places it, which is the whole
    reason the command exists -- so a name that is a path would be the role
    writing wherever it liked through the one call written to stop that (§ 25).
    """
    if not name or not name.strip():
        return (
            "the fact's own file is unnamed, so there is nothing for the store to "
            "hold it under (§ 25)"
        )
    if os.path.isabs(name) or os.path.basename(name) != name or name in (".", ".."):
        return (
            f"the fact's file name is {name!r}, which is a path rather than a name "
            "inside the store: this command places the file, so a name that "
            "reaches out of the store writes where nothing reads and where § 25's "
            "rules about the store do not hold"
        )
    return None


def remember(
    configuration: config.Config,
    standing_in: str,
    entry: str,
    name: str,
    line: str,
) -> tuple[int, Remembered]:
    """Admit one entry, place it in the store, and append its index line under a lock.

    ⛔ **The admission runs before anything is written**, which is § 25's whole
    position on this: a store that accepts an unprovenanced fact cannot be read
    back into one that does not, so the one place the rule buys anything is here.

    ⛔ **The fact's file is placed by this command and never by the role**, so no
    role ever composes a path inside the store -- which is the same division
    `memory` above draws for the store itself.

    ⛔ **And the index is appended under a lock rather than read, edited and
    written back.** The per-fact files are safe under parallel trees, two sessions
    rarely writing the same fact; the index is the file every session reads, and
    two concurrent rewrites of it lose each other.
    """
    where = memory(configuration, standing_in)
    if where.get("may_write") is not True:
        return 1, {
            "wrote": False,
            "problems": where.get("report", []),
            "where": where,
        }
    if where.get("carrier") != "path":
        return 1, {
            "wrote": False,
            "problems": [
                "The store is the harness's own (`memory.carrier: derived`), so "
                "there is no directory for this command to write a fact into and "
                "no index for it to lock: the third is run through the harness "
                "and ⛔ the contention on its index stays open (§ 25)."
            ],
            "where": where,
        }
    try:
        with open(entry, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        return 2, {"wrote": False, "problems": [str(exc)], "where": where}
    recovered, problems = read_entry(text)
    if problems:
        return 1, {"wrote": False, "problems": problems, "where": where}
    uncontained = _contained(name)
    if uncontained:
        return 1, {"wrote": False, "problems": [uncontained], "where": where}
    if not line.strip():
        return 1, {
            "wrote": False,
            "problems": [
                "the index line is blank, so the entry would be written into the "
                "store and reachable from nothing that reads it (§ 25)"
            ],
            "where": where,
        }
    store, index = where.get("store"), where.get("index")
    # ⚠️ Both are composed wherever a pinned store may be written, which is the
    # only state that reaches this line.
    assert store is not None and index is not None
    placed = os.path.join(store, name)
    # ⛔ The fact's file first and the index line second, which is ordering rather
    # than arrangement: an index line pointing at a file that is not there yet is
    # a store a concurrent reader finds broken, while a file no line points at is
    # a store that is merely missing one entry.
    #
    # ⛔ And the write is reported rather than raised. This function's contract is
    # to return a status and what went wrong, and a store that cannot be created
    # or a name that is already a directory are both ordinary states of somebody
    # else's filesystem -- so a traceback here would be the one failure mode the
    # whole report exists against, out of the one function whose promise is to
    # name the problem. ⚠️ The index is untouched on either, so a refusal leaves
    # no line pointing at a fact nobody wrote. Found by review on this change.
    try:
        os.makedirs(store, exist_ok=True)
        with open(placed, "w", encoding="utf-8") as handle:
            handle.write(text)
    except OSError as exc:
        return 1, {
            "wrote": False,
            "problems": [
                f"the store would not take the fact: {exc}. ⛔ The index was left "
                "alone, so nothing in it points at a fact that was never written "
                "(§ 25)"
            ],
            "where": where,
        }
    _append_under_lock(index, line.rstrip("\n") + "\n")
    return 0, {
        "wrote": True,
        "store": store,
        "index": index,
        "fact": placed,
        "read": recovered,
        "unclosed": where.get("unclosed", []),
        "where": where,
    }


def _locking() -> tuple[Callable[[int, int], None], int, int] | None:
    """(`fcntl.flock`, its exclusive operation, its release), or None without `fcntl`."""
    try:
        import fcntl  # noqa: PLC0415 -- POSIX only, and the fallback is the append
    except ImportError:
        return None
    return fcntl.flock, fcntl.LOCK_EX, fcntl.LOCK_UN


def _append_under_lock(path: str, line: str) -> None:
    """Append one line to `path`, holding an exclusive lock across the write.

    ⛔ `O_APPEND` alone is not what this rests on and the lock is not decoration:
    the failure § 25 names is a *read, edit, write back* of the whole index, and
    what the lock buys is that a reader taking the file between two sessions'
    writes cannot see it half-written either. ⚠️ Where the platform has no
    `fcntl` the append still happens and the lock does not, which is stated here
    rather than discovered: every runner this is held on is POSIX.
    """
    lock = _locking()
    handle = open(path, "a", encoding="utf-8")
    try:
        if lock is not None:
            lock[0](handle.fileno(), lock[1])
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    finally:
        if lock is not None:
            lock[0](handle.fileno(), lock[2])
        handle.close()


def a_repository(where: str, branch: str = "main", subject: str = "work") -> str:
    """A planted repository with one commit, dated an hour back so a file written now is later.

    Shared by every suite that plants an item's tree, so the planting is written once.
    """
    import subprocess  # noqa: PLC0415

    os.makedirs(where, exist_ok=True)
    past = str(int(datetime.datetime.now().timestamp()) - 3600)
    identity = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    env = {**os.environ, **identity,
           "GIT_AUTHOR_DATE": f"@{past} +0000", "GIT_COMMITTER_DATE": f"@{past} +0000"}
    with open(os.path.join(where, "work.txt"), "w", encoding="utf-8") as handle:
        handle.write("work\n")
    os.utime(os.path.join(where, "work.txt"), (float(past), float(past)))
    for args in (["init", "-q", "-b", branch], ["add", "work.txt"],
                 ["commit", "-q", "-m", subject]):
        subprocess.run(["git", "-C", where, *args], check=True, env=env, capture_output=True)
    return os.path.realpath(where)


# --- the command line ------------------------------------------------------

NOTHING_TO_ANSWER = 3


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    what: str | None
    file: str
    premise: str
    standing_in: str
    entry: str
    name: str
    line: str
    steps: list[str] | None
    drop: list[str] | None
    stated: str | None
    said: str
    word: str


def _bare(name: str) -> bool:
    """Whether `name` is a file name the store places, carrying no directory."""
    return bool(name) and name == os.path.basename(name) and name not in (".", "..") \
        and os.sep not in name


def keep(configuration: config.Config, text: str, name: str,
         drop: Sequence[str] = ()) -> tuple[int, dict[str, object]]:
    """Hold a drafted artifact to the form and write it into the save store, as `name` (§ 11).

    ⛔ The store is `config.save_store`'s answer, never a path the caller composes: a role
    hands over the draft and the file name, and this writes it. A session standing in an item
    tree may be refused a write the harness reads as outside that tree -- the default store is
    under the clone's common git directory -- so the write is this carrier's, not the role's.

    `drop` names the item's earlier artifacts, removed once this one is written, so an item
    keeps one artifact whatever name an earlier save chose; a name that is this one, or not in
    the store, is skipped.

    Exit 0 written; 1 the draft fails the form (`holds: false`) or a name is not a file name
    (`holds: true`); 2 the store did not resolve or could not be written; `NOTHING_TO_ANSWER`
    where no store is carried. ⛔ On any failure nothing is left in the store: a leftover draft
    holding the form would read as a fresh save to every walk of it.
    """
    recovered, problems = read(text)
    if problems:
        return 1, {"kept": None, "holds": False, "problems": problems, "read": recovered}
    refused_names = [each for each in (name, *drop) if not _bare(each)]
    if refused_names:
        return 1, {"kept": None, "holds": True,
                   "problems": [f"`{each}` is not a file name: the store is placed here, so "
                                "a name carries no directory" for each in refused_names]}
    try:
        store = config.save_store(configuration)
    except config.ConfigError as refused:
        return 2, {"kept": None, "holds": True, "problems": [f"No save store resolves: {refused}"]}
    if store is None:
        return NOTHING_TO_ANSWER, {
            "kept": None, "holds": True,
            "problems": ["No artifact store is carried (`context.artifacts.carrier` is not "
                         "`file`), so nothing is written (§ 23)."]}
    target = os.path.join(store, name)
    draft = f"{target}.{os.getpid()}.tmp"
    try:
        os.makedirs(store, exist_ok=True)
        with open(draft, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(draft, target)
        # The rename is durable only once the directory is: a save is kept to outlive a reboot.
        directory = os.open(store, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except OSError as exc:
        with contextlib.suppress(OSError):
            os.remove(draft)
        return 2, {"kept": None, "holds": True, "problems": [f"{target} could not be written: {exc}"]}
    dropped: list[str] = []
    for each in drop:
        earlier = os.path.join(store, each)
        if each == name or not os.path.isfile(earlier):
            continue
        with contextlib.suppress(OSError):
            os.remove(earlier)
            dropped.append(earlier)
    return 0, {"kept": target, "store": store, "dropped": dropped, "holds": True,
               "problems": [], "read": recovered}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The bookkeeping role's thirds, and the form of its artifact.",
    )
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="what")

    # ⛔ Four subcommands take no `--skills-root`, and that is a removal rather
    # than an omission: a form is procedure and a reading holds a file it is
    # handed, so none of them reads a project's configuration at all. A flag
    # accepted and unread is a flag somebody passes and believes.
    sub.add_parser("form", help="the fields a save artifact carries")
    sub.add_parser("entry", help="the fields a memory entry carries (§ 25)")

    reading = sub.add_parser("check", help="hold a written artifact to the form")
    reading.add_argument("--file", required=True)

    recalling = sub.add_parser(
        "recall", help="read one written memory entry, and its standing (§ 25)"
    )
    recalling.add_argument("--file", required=True)
    # ⛔ The reader's own answer about the premise, defaulting to the one that
    # claims nothing: a default of `holds` would make *current* the value a
    # caller gets by not answering, which is the restatement § 24 refuses written
    # as a flag nobody passes.
    premises: list[str] = sorted(PREMISE_ANSWERS)
    recalling.add_argument(
        "--premise", choices=premises, default="unchecked",
        help="what the reader found when they read the premise against the tree",
    )

    # ⛔ These two do read the configuration, and both take the working directory
    # explicitly rather than reading `os.getcwd()`: the decision they answer is
    # *about* a directory, so a caller asking about one it is not standing in --
    # `_save_suite.py`, and a role reporting what a tree would get -- has to be
    # able to ask. ⚠️ The default is the current directory, which is the case a
    # role actually invokes.
    located = sub.add_parser("memory", help="§ 25's store, and the write decision")
    located.add_argument("--skills-root", default=".")
    located.add_argument("--standing-in", default=".")

    # ⛔ The person's plan for the next session, recorded as their words in their
    # order. Procedure, with no key: it reads no configuration, so a project that
    # carries no artifact store still has somewhere the plan goes (§ 24).
    planning = sub.add_parser(
        "plan", help="record the plan the person stated for the next session"
    )
    planning.add_argument("--standing-in", default=".")
    planning.add_argument(
        "--step", action="append", default=None, dest="steps",
        help="one step, in the person's own words; repeated, in their order",
    )
    planning.add_argument(
        "--stated", required=True,
        help="when the person stated it, ISO 8601 -- never the save time unless they stated it then",
    )

    # ⛔ Its own subcommand, never `plan --retire`: `plan` with no step stays refused
    # without exception, `--stated` keeps one meaning, and argparse refuses a step
    # handed here (§ 24).
    retiring = sub.add_parser(
        "retire-plan", help="retire the branch's recorded plan, on the person's word"
    )
    retiring.add_argument("--standing-in", default=".")
    retiring.add_argument(
        "--said", required=True,
        help="when the person said to drop the plan, ISO 8601 -- never the save time",
    )
    retiring.add_argument("--word", required=True, help="the person's own words, verbatim")

    # The person's word that a plan still stands, given where a start asked over landings made
    # since it was stated (§ 24): the plan is kept as it was, with when they said so beside it.
    confirming = sub.add_parser(
        "confirm-plan", help="record that the branch's plan still stands, on the person's word"
    )
    confirming.add_argument("--standing-in", default=".")
    confirming.add_argument(
        "--said", required=True,
        help="when the person said the plan stands, ISO 8601 with its zone -- never the save time",
    )

    keeping = sub.add_parser(
        "keep", help="hold a drafted artifact to the form and write it into the save store"
    )
    keeping.add_argument("--skills-root", default=".")
    keeping.add_argument("--file", required=True, help="the drafted artifact")
    keeping.add_argument("--name", required=True, help="the file name it is kept under")
    keeping.add_argument("--drop", action="append", default=None,
                         help="an earlier artifact of the item's, by file name, removed once "
                              "this one is kept; repeated")

    writing = sub.add_parser(
        "remember", help="admit one entry and append its index line under a lock"
    )
    writing.add_argument("--skills-root", default=".")
    writing.add_argument("--standing-in", default=".")
    writing.add_argument("--entry", required=True)
    writing.add_argument("--name", required=True)
    writing.add_argument("--line", required=True)

    args = parser.parse_args(argv, namespace=_Arguments())
    # ⛔ Either form is this module's and is answered before any configuration is
    # read: both are procedure, so a project that configures nothing still has
    # them.
    if args.what == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if args.what == "entry":
        print(json.dumps(entry_form(), indent=2, ensure_ascii=False))
        return 0
    if args.what == "plan":
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        try:
            recorded = record_plan(args.standing_in, args.steps or [], args.stated or "", now)
        except (ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 2
        print(json.dumps(recorded, indent=2, ensure_ascii=False))
        return 0
    if args.what == "retire-plan":
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        try:
            dropped = retire_plan(args.standing_in, args.said or "", args.word or "", now)
        except (ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 2
        print(json.dumps(dropped, indent=2, ensure_ascii=False))
        return 0
    if args.what == "confirm-plan":
        now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        try:
            kept = confirm_plan(args.standing_in, args.said or "", now)
        except (ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 2
        print(json.dumps(kept, indent=2, ensure_ascii=False))
        return 0

    if args.what in ("check", "recall"):
        try:
            with open(args.file, encoding="utf-8") as handle:
                text = handle.read()
        except OSError as exc:
            print(exc, file=sys.stderr)
            return 2
        # ⛔ A recalled entry is never handed back as a fact that is current:
        # § 24 obliges the reading role to check one, and a carrier that returned
        # the fact alone would have made the restatement the easier of the two
        # paths. What `recalled` adds over the form is where it says so -- the
        # standing, and what an entry stating no provenance reads as.
        if args.what == "recall":
            status, reading_back = recalled(text, args.premise)
            print(json.dumps(reading_back, indent=2, ensure_ascii=False))
            return status
        recovered, problems = read(text)
        held: dict[str, object] = {
            "holds": not problems, "problems": problems, "read": recovered,
        }
        print(json.dumps(held, indent=2, ensure_ascii=False))
        return 0 if not problems else 1

    # ⛔ Asked before the configuration is loaded and answered rather than
    # refused, per § 7: whoever invoked this by name is owed the answer that the
    # project states nothing.
    if not config.configured(args.skills_root):
        unconfigured: dict[str, list[str]] = {
            "parts": [],
            "report": [
                "This project states no configuration, so nothing is known about "
                "its bookkeeping role. Write `.claude/mjolnir.yaml`; the keys are "
                "stated in the configuration surface shipped with the toolkit."
            ],
        }
        print(json.dumps(unconfigured, indent=2, ensure_ascii=False))
        return NOTHING_TO_ANSWER

    try:
        configuration = config.load(args.skills_root)
    except (config.ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.what == "memory":
        answer = memory(configuration, args.standing_in)
        answer["form"] = entry_form()
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        # ⛔ Zero wherever the question was answered, whichever way it was
        # answered: a refusal to write from this directory is this command
        # working, and a caller reading a non-zero status as a broken run would
        # go looking for a fault instead of moving to the checkout.
        if answer.get("may_write") is not None:
            return 0
        # ⛔ And the two remaining cases are apart, for the reason this module's
        # own exit statuses are apart at all: a project that states it keeps no
        # memory has *nothing to answer about*, while a decision nobody could
        # establish is a question that was asked and failed. Collapsing the first
        # into the second reports a stated decision as a fault. Found by review.
        if answer.get("carrier") == "none":
            return NOTHING_TO_ANSWER
        return 1

    if args.what == "keep":
        try:
            with open(args.file, encoding="utf-8") as handle:
                drafted = handle.read()
        except OSError as exc:
            print(exc, file=sys.stderr)
            return 2
        status, kept_answer = keep(configuration, drafted, args.name, args.drop or [])
        print(json.dumps(kept_answer, indent=2, ensure_ascii=False))
        return status

    if args.what == "remember":
        status, written = remember(
            configuration, args.standing_in, args.entry, args.name, args.line
        )
        print(json.dumps(written, indent=2, ensure_ascii=False))
        return status

    running = thirds(configuration)
    report = [
        f"`{entry['part']}` is mapped and its mechanism is absent, so the role "
        f"reports what it could not do: it reads {entry['reads']}."
        for entry in running
        if not entry["available"]
    ]
    report += [
        f"`{entry['part']}` is a third this module places nowhere, so the order "
        "it runs in is undecided (§ 23)."
        for entry in running
        if not entry["placed"]
    ]
    # ⛔ A third that runs and has nowhere to put its output reads exactly like
    # one that works, which is the direction the whole report exists against.
    # § 23 says the role reports the absent store rather than inventing a path,
    # and this is where it is handed that answer.
    if running and configuration.get("context.artifacts.carrier") == "none":
        report.append(
            "No artifact store is carried (`context.artifacts.carrier: none`), "
            "so there is nowhere for a save to write the artifact a later pass "
            "reads: the role reports that rather than inventing a path (§ 23)."
        )
    if not running:
        report.append(
            "No bookkeeping role runs here (`session.parts: []`), so there is no "
            "third to run and nothing to save (§ 23)."
        )
    # § 25's answer, carried in this report rather than left for the role to ask
    # about separately: the write decision is about the directory the role is
    # standing in, so a role that read it later -- after the tracker third, say,
    # or at the point of writing -- would have run two thirds before learning the
    # middle one refuses here.
    decided: Memory | None = None
    if any(entry["part"] == MEMORY_THIRD for entry in running):
        decided = memory(configuration, ".")
        report += decided.get("report", [])
        report += decided.get("unclosed", [])
    summary: dict[str, object] = {
        "parts": running, "store": configuration.get("context.artifacts.carrier"),
        "memory": decided, "report": report,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if running else NOTHING_TO_ANSWER


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
