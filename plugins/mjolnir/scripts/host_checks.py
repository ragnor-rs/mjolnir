#!/usr/bin/env python3
"""What the host's own runs answer about a command and a change.

A project states the host's workflows once, in `host.checks`, and the surface
beside this script -- `../config/schema.md` § 2 -- is the single statement of
what that facet holds: which local command each run mirrors, what starts it, and
which paths it watches. This module is the one piece of code that turns those
facts into an answer a role can act on, so that **no consumer carries a workflow
name, a trigger pattern or a path filter of its own**. The reviewing role driving
runs green, the finishing role refusing to merge without them and a guard
refusing a local run the host has already made all ask the same question here,
and a refusal they report names the workflow this module read.

Three things it deliberately does not do:

  * **It carries no workflow name, no trigger pattern and no path filter, and
    no trigger grammar either.** Every one of those is a project's fact, read
    through `config.py` at run time -- including the parse of § 2's
    `<event>(<types>) -> <ref>` form, which is `config.parse_trigger` and ⛔
    **never a second spelling here**. What this module carries is the one ref
    pattern a *rule* turns on, `*`, which the self-test holds to the surface so
    that renaming it there reddens the build rather than silently turning off
    the match that depends on it — and the glob characters a path filter is
    written with, which ⚠️ **the surface does not state and the self-test
    therefore cannot hold**: § 2 states each sense of a filter as a list of
    globs and nothing further, so which of them this module can answer about is
    its own judgement, erring towards refusing a pattern. ⛔ **Which sense a
    filter is in is not this module's judgement at all** — it is the value's
    shape, normalised once by the reader, and read here off the record.
    ⛔ **It enumerates no events**: § 2 states that vocabulary is the host's and
    that the facet holds no name against it, so an event this module has never
    seen is not this change's event rather than a trigger it may refuse.
  * **It never reads the host.** Which runs exist for a commit, whether one
    executed steps and how it concluded are § 2's four preconditions, answered
    from live state by the role that asks. This module answers the half the
    *facet* holds -- is there a run that answers for this command, and does it
    reach this change -- and ⛔ `reached` is therefore never *green*: it names
    the run whose conclusion is worth reading, and reading it is the caller's.
    ⚠️ **`conclusion` below is not an exception to this.** It takes the three
    facts the caller read off the host and turns them into § 2's reading; it
    asks the host nothing, and ⛔ **it carries no conclusion name of the
    host's** -- the vocabulary is the host's by the same rule that keeps the
    event names out of this file.
  * **It does not decide what a role then does.** It reports one of § 2's four
    answers and exits zero on every one of them, the way `config.py` reports
    what a configuration cannot support without acting on it. ⛔ A verdict in an
    exit status would make this module the guard rather than the guard's source,
    and a guard's own decision -- fail open, a never-guard list, an escape -- is
    its configuration and not this facet's.

**`checks: []` is an answer and not an empty one.** § 2 makes it the one
legitimate absence, meaning every verdict is local, so every question here comes
back *no answer* on it -- ⛔ never *not covered* and never green, which is the
absence rule the facet opens with.

**A question is a command and the directory it runs in.** § 1's command roots make one command
name a verdict in one package root and work in another, so every reading below takes
`--command-root` and an answer about the text alone is an answer about whichever root was written
first. ⚠️ Omitted, the question is about the **code root** -- which is every project whose commands
run there, and is never *any root*. `--root` is the other sense of the word: which of § 1's *code*
roots the facet is read from, where a project's code is several repositories.

Usage:
    host_checks.py [--skills-root DIR] [--root ROOT]
                                   print the facet as a consumer reads it
    host_checks.py mirrors --command CMD [--command-root NAME]
                           [--root ROOT] [--skills-root DIR]
                                   name where the host's runs mirror this
                                   command in that root, or that nothing does
    host_checks.py covers --command CMD --event EVENT --ref REF
                          [--command-root NAME] [--type TYPE] [--path PATH ...]
                          [--root ROOT] [--skills-root DIR]
                                   which of § 2's four answers this change gets
    host_checks.py conclusion --steps N --passed yes|no
                              [--superseded-by RUN] [--stopped]
                                   which of § 2's five readings a run that was
                                   reached concluded in
    host_checks.py runner [--skills-root DIR]
                                   where this project's jobs run, or that the
                                   host kind's own default answers
    host_checks.py --self-test     hold the grammar to the surface and every
                                   answer to a planted configuration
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
from typing import Iterable

import config
from _values import ConfigError

# --- what the surface states -----------------------------------------------
#
# Grammar only, per the rule above, and ⛔ **the trigger grammar is not here at
# all**: `config.parse_trigger` is the one parser of § 2's `<event>(<types>) ->
# <ref>` form, and a second spelling of it in this module would be the defect
# the facet exists against. What is carried is the vocabulary a *rule* turns on,
# which a grammar cannot say -- the discipline `config.py` applies to its own
# sentinels -- and each constant is held to the surface by the self-test.

SURFACE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "schema.md"
)

# `*`, which § 2 states as the ref a trigger filters on none by. ⛔ Special-cased
# rather than run through the glob translation below, because the two disagree:
# read as an ordinary glob `*` stops at a path separator, so every project whose
# branches are named with one would read as out of scope for every run it makes.
ANY = "*"

# The four answers § 2 names, and the order a disjunction of them is resolved
# in -- `reached` first, then the three that read as *run it here*.
#
# ⚠️ This tuple **is** a second statement of the ranking, the first being § 2's
# prose, and the self-test holds it to that prose rather than claiming
# otherwise: the set is asserted member by member, and the one ordering fact the
# surface states -- that `reached` outranks the other three -- is asserted as a
# phrase. ⛔ The relative order of the remaining three is this module's and
# nothing holds it, which costs nothing a caller can see: all three read as
# *run it here*, so only the reported reason differs between them.
#
# ⛔ What it is stated for is `_ranked` below, so that the three places a
# precedence is needed read one tuple. Before it did, they disagreed.
REACHED, OUT_OF_SCOPE, NO_ANSWER, UNREADABLE = (
    "reached", "out of scope", "no answer", "unreadable",
)
ANSWERS = (REACHED, UNREADABLE, NO_ANSWER, OUT_OF_SCOPE)

# § 2's five readings, and ⛔ **a different axis from the tuple above**: those say
# which run answers for a command and a change, these say what the run they
# named concluded. The two were deliberately not given one vocabulary -- a word
# meaning two findings is what `mirrors` above declines to borrow `reached` for.
#
# ⚠️ Held to the surface member by member, the way `ANSWERS` is — and ⛔ **a set
# rather than a sequence, because no order here would carry anything.** Unlike
# `ANSWERS`, which `_ranked` reads, nothing resolves through this: the one
# precedence § 2 states for this reading — that a superseded run has a successor
# to read whatever else was true of it — lives in `conclusion`'s own branch
# order, and is held by the three plants asserting it against each of the other
# readings. ⛔ Written as a sequence it would be a second statement of that
# precedence, and nothing would hold the two together: measured, a reordering
# left the whole suite green.
GREEN, FAILED, NEVER_STARTED, STOPPED, SUPERSEDED = (
    "green",
    "failed",
    "no answer, never started",
    "no answer, stopped by a cancel",
    "no answer, superseded — read the newer run",
)
READINGS = frozenset((GREEN, FAILED, NEVER_STARTED, STOPPED, SUPERSEDED))

# What a glob may be written with, and what makes one unreadable. § 2 states
# each sense of a path filter as a list of globs and nothing further, so the
# characters this module can answer about are stated here and everything else is
# refused as a pattern rather than guessed at.
#
# ⛔ The refused set is not decoration. `!` negates a filter on the host, `[` and
# `{` open a class and an alternation, and `+` opens an extended group: each one
# changes which paths a filter admits, and a translator that dropped it would
# answer *out of scope* for a change the run really covers -- a green reported
# for a run nobody read. Refusing the pattern errs the other way, which is § 17's
# direction.
#
# ⚠️ `!` stays refused now that § 2 states an excluding filter of its own, and
# the two are not the same fact: the sense is a property of the whole list and a
# negated glob is one member contradicting the rest, which is the ordering
# semantics neither the facet nor this module has a form for.
UNPARSEABLE_IN_A_GLOB = "![]{}+()"

# --- the facet, as a consumer reads it -------------------------------------


def _glob(pattern: str) -> re.Pattern[str] | None:
    """§ 2's glob as an expression over a path, or None where it cannot be read.

    `**` spans separators, `*` and `?` stop at one. ⚠️ `**` is translated before
    `*` and in one pass, because a two-pass translation turns the first star of a
    `**` into *anything but a separator* and the pattern then matches nothing a
    directory deep -- a filter that admits no path reads exactly like a filter
    that excludes this change.

    ⛔ **`**/` carries its separator and is therefore optional**, which is the
    host's own reading -- *zero or more directories* -- and not a refinement of
    it. ⚠️ Measured by review on the watching sense: translated as `.*/` the
    pattern requires a separator, so `**/*.md` matched nothing at the root of
    the repository and a change to one file there answered *out of scope* -- a
    green for a run the host does make, which is the direction this module's
    own glob rule refuses to err in. ⚠️ The excluding sense had it the other
    way round for the same input, which is what makes this the translation's
    defect rather than either sense's.
    """
    if any(character in pattern for character in UNPARSEABLE_IN_A_GLOB):
        return None
    out: list[str] = []
    index = 0
    while index < len(pattern):
        character = pattern[index]
        if character == "*":
            if pattern.startswith("**/", index):
                out.append("(?:.*/)?")
                index += 3
                continue
            if pattern.startswith("**", index):
                out.append(".*")
                index += 2
                continue
            out.append("[^/]*")
        elif character == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(character))
        index += 1
    return re.compile("^" + "".join(out) + "$")


# How one trigger, or one level of a path filter, stands to a change. ⚠️
# `UNESTABLISHED` is deliberately not named for either of the two facts that
# reach it -- an event type the caller did not state, and a change whose paths
# it did not state -- because both do, and a name belonging to one of them reads
# as a defect to whoever meets it under the other.
ADMITS, EXCLUDES, UNREADABLE_GLOB, UNESTABLISHED = (
    "admits", "excludes", "unreadable glob", "unestablished",
)

# Which of § 2's answers each standing is. ⛔ A map rather than a branch per
# standing, so that the ranking below is applied to standings and answers
# alike and there is one ordering in this module rather than two.
AS_AN_ANSWER = {
    ADMITS: REACHED,
    UNREADABLE_GLOB: UNREADABLE,
    UNESTABLISHED: NO_ANSWER,
    EXCLUDES: OUT_OF_SCOPE,
}


def _within(filters: config.Value, paths: list[str]) -> str:
    """How this filter stands to the paths a change touches, in its own sense.

    Four outcomes rather than a boolean with a `None`, because two of them are
    unanswerable for opposite reasons and § 2 gives them different answers: a
    glob the surface's form does not cover is the configuration's to fix, and a
    change whose paths the caller did not state is the caller's.

    ⛔ A level stating no filter bounds nothing and admits, which is § 2's rule
    that neither level is inherited and neither overrides the other: a filter
    that is not there is not a filter that excludes everything.

    ⛔ **Which sense the filter states is read off the record and never off the
    value's shape**, which is `config._path_filter`'s to normalise: a second
    reading of that shape here would be the per-consumer reading the facet
    exists to delete. ⚠️ **And the two senses are not mirror images.** A
    watching filter admits a change touching **one** path it matches; an
    excluding one excludes a change only where it matches **every** path the
    change touches, so a single path outside the list is a change the run
    covers. The asymmetry is the host's own and is § 2's to state; what would
    follow from mirroring it here is *out of scope* for a change the run really
    makes -- a green reported for a run nobody read.
    """
    if not filters:
        return ADMITS
    stated = config.as_block(filters)
    globbed = [_glob(pattern) for pattern in config.as_texts(stated["globs"])]
    expressions = [expression for expression in globbed if expression is not None]
    if len(expressions) != len(globbed):
        return UNREADABLE_GLOB
    # ⛔ Before either sense is applied: both readings are about the *whole* set
    # of paths a change touches, so a change whose paths the caller did not
    # state is unestablished under each of them rather than admitted by one.
    if not paths:
        return UNESTABLISHED
    matched = [
        path for path in paths
        if any(expression.match(path) for expression in expressions)
    ]
    if stated[config.EXCLUDING]:
        return EXCLUDES if len(matched) == len(paths) else ADMITS
    return ADMITS if matched else EXCLUDES


def filtered_out(filters: config.Value, paths: list[str]) -> bool:
    return _within(filters, paths) == EXCLUDES


def _fires(
    parsed: tuple[str, list[str] | None, str], event: str, ref: str, kind: str | None
) -> str:
    """How one parsed trigger stands to this change: the three parts in order.

    ⛔ An event this module does not recognise is **not** a non-match and not
    unreadable either -- § 2 states that the event vocabulary is the host's and
    that the facet neither enumerates it nor holds a name against it, so the
    only question here is whether it is *this change's* event. A trigger on
    some other event does not fire for this change, which is an answer rather
    than an absence.
    """
    trigger_event, types, trigger_ref = parsed
    if trigger_event != event:
        return EXCLUDES
    # ⛔ No clause means the workflow's event block states no `types:` key, which
    # § 2 says is never read as the host's default set for that event -- so it
    # filters on nothing and this change's type cannot exclude it.
    if types is not None:
        if kind is None:
            return UNESTABLISHED
        # A set, their order carrying nothing, which is § 2's own rule.
        if kind not in set(types):
            return EXCLUDES
    if trigger_ref == ANY:
        return ADMITS
    expression = _glob(trigger_ref)
    if expression is None:
        return UNREADABLE_GLOB
    return ADMITS if expression.match(ref) else EXCLUDES


def _answer_for(
    record: config.Block, event: str, ref: str, kind: str | None, paths: list[str]
) -> dict[str, str]:
    """§ 2's answer for one record of the facet, with what decided it."""
    triggers = record["triggers"]
    if triggers is None:
        return {
            "answer": NO_ANSWER,
            "because": "the entry states no `triggers`, so there is nothing to "
                       "match this change against (§ 2)",
        }
    patterns = (config.as_texts(triggers) if isinstance(triggers, list)
                else [config.as_text(triggers)])
    parsed = [config.parse_trigger(pattern) for pattern in patterns]
    unreadable = [
        pattern for pattern, found in zip(patterns, parsed) if found is None
    ]
    if unreadable:
        return {
            "answer": UNREADABLE,
            "because": "the entry states a trigger § 2's form does not cover: "
                       + ", ".join(f"`{pattern}`" for pattern in unreadable),
        }
    # ⛔ **A trigger list is a disjunction and the two filter levels are a
    # conjunction, so one ranking cannot be applied the same way to both.** A
    # workflow with two triggers runs when *either* fires, which is why `ADMITS`
    # wins here — the ranking § 2 states for a command mirrored twice, and for
    # the same reason: a trigger that fires on this change means the run exists,
    # so a sibling pattern nobody can parse does not unmake it. ⚠️ Measured as a
    # contradiction before it was a rule: the same two triggers answered
    # `reached` across two entries and `unreadable` inside one.
    fired = _ranked([_fires(found, event, ref, kind) for found in parsed if found is not None])
    if fired == UNREADABLE:
        return {
            "answer": UNREADABLE,
            "because": "no trigger of this entry fires on this change and one "
                       "states a ref pattern that is no glob this module can "
                       "read, so the entry cannot be answered about (§ 2)",
        }
    if fired == NO_ANSWER:
        return {
            "answer": NO_ANSWER,
            "because": "a trigger of this entry filters on event types and "
                       "the change's own type was not stated, so whether "
                       "the run fires for it is unestablished (§ 2)",
        }
    if fired == OUT_OF_SCOPE:
        return {
            "answer": OUT_OF_SCOPE,
            "because": f"no trigger of this entry fires on `{event} -> {ref}`, "
                       "so the host runs nothing for this change and the local "
                       "verdict is the only one there is (§ 17)",
        }
    # ⛔ And here `ADMITS` does **not** win: § 2 makes a command's run cover a
    # change that is within the workflow's filter *and* the job's, neither
    # inherited and neither an override — so one level admitting says nothing
    # while the other excludes. What is ranked is only which of the three
    # non-admitting standings to report.
    filtered = {**config.as_block(record["paths"])}
    if event == CHANGE_EVENT and record.get(config.CHANGE_PATHS) is not None:
        filtered["change"] = record[config.CHANGE_PATHS]
    levels = {
        level: _within(filters, paths)
        for level, filters in filtered.items()
    }
    blocked = {
        level: standing for level, standing in levels.items()
        if standing != ADMITS
    }
    if blocked:
        worst = _ranked(list(blocked.values()))
        level = next(
            name for name, standing in blocked.items()
            if AS_AN_ANSWER[standing] == worst
        )
        # ⚠️ Which sense that level's filter is in, named in the reason rather
        # than left to the reader: *admits no path this change touches* is a
        # sentence about one of § 2's two senses, and read against the other it
        # describes a filter the entry does not carry.
        excluding = config.as_block(filtered[level])[config.EXCLUDING]
        return {
            "answer": worst,
            "because": {
                UNREADABLE: f"the {level}'s path filter states a glob § 2's form "
                            "does not cover, so what the run watches cannot be "
                            "read off the configuration",
                NO_ANSWER: f"the {level} filters by path and the change's own "
                           "paths were not stated, so whether the run watches "
                           "this change is unestablished (§ 2)",
                OUT_OF_SCOPE: (
                    f"every path this change touches is one the {level}'s filter "
                    "excludes, so the host runs nothing for it (§ 17)"
                    if excluding else
                    f"the {level}'s path filter admits no path this change "
                    "touches, so the host runs nothing for it (§ 17)"
                ),
            }[worst],
        }
    return {
        "answer": REACHED,
        "because": f"{record['mirrored_by']} fires on `{event} -> {ref}` and its "
                   "filters admit this change -- so this is the run to read, and "
                   "how it concluded is § 2's four preconditions'",
    }


def _ranked(standings: list[str]) -> str:
    """The highest-ranked answer among these standings, by § 2's own order.

    ⛔ One ordering in this module and not one per caller: `ANSWERS` is applied
    to a trigger list, to a command two entries mirror, and to the filter
    levels, so a precedence written out at any of those three would be a second
    statement of the ranking — which is how the three came to disagree.
    """
    answers = {AS_AN_ANSWER[standing] for standing in standings}
    return next(answer for answer in ANSWERS if answer in answers)


def mirrors(configuration: config.Config, command: str,
            command_root: str | None = None) -> config.Block:
    """Where the host's runs mirror this command, read from the facet alone.

    The answer a guard's refusal names, so it carries the phrase § 2 keys the
    facet by -- the workflow, or the job of a workflow where a job is what
    mirrors the command.

    ⛔ **The question is a command *and* a root**, which is § 1's rule read from
    this end: one command name is a verdict in one package root and work in
    another, so an answer about the text alone is an answer about whichever root
    was written first. ⚠️ `command_root` omitted is the **code root** and not
    *any root* -- a project whose commands run at the code root passes nothing
    and reads exactly as it did, while a project with command roots gets an
    answer about the root it asked about.

    ⛔ `mirrored` is three-valued and the third value is not a `false`.
    Nothing mirroring the command is § 17's complement and a definite answer:
    that command is the one that must run locally, because nothing else will
    ever answer it. An **empty** facet is not that answer -- § 2 states it as
    every verdict being local, which is *no answer* about a host run, and
    collapsing the two would report a command as one the host does not run on
    the strength of a project having said nothing about its host at all.

    ⚠️ This answer is deliberately **not** one of § 2's four. Those are the
    answers about a run and a *change*, and this question has no change in it;
    borrowing `reached` here would name the same word for two findings.
    """
    if not configuration.get("host.checks"):
        return {
            "command": command,
            config.COMMAND_ROOT_REF: command_root,
            "mirrored": None,
            "answer": NO_ANSWER,
            "mirrored_by": [],
            "because": "`host.checks` is empty, which § 2 states as every verdict "
                       "being local. That is no answer about a host run, never a "
                       "command the host runs and never one it does not.",
        }
    records = _mirroring(configuration, command, command_root)
    if not records:
        return {
            "command": command,
            config.COMMAND_ROOT_REF: command_root,
            "mirrored": False,
            "answer": NO_ANSWER,
            "mirrored_by": [],
            # ⚠️ The root is named in the reason and not only in the answer: with
            # command roots configured, *nothing mirrors it* is a statement about
            # one root, and a reader given the text alone would read it as a
            # statement about the command.
            "because": "no `host.checks` entry mirrors this command in "
                       + (f"the `{command_root}` command root"
                          if command_root else "the code root")
                       + ", so no host run answers for it -- § 17's complement: "
                         "it is the one that must run locally.",
        }
    return {
        "command": command,
        config.COMMAND_ROOT_REF: command_root,
        "mirrored": True,
        "answer": None,
        "mirrored_by": [r["mirrored_by"] for r in records],
        "workflows": _sorted_texts(r["workflow"] for r in records),
        "jobs": _sorted_texts(r["job"] for r in records if r["job"]),
        "checks": _sorted_texts(r["check"] for r in records),
        # ⚠️ The root is named rather than referred to, and the code root is
        # named by name where there is none: *in this command root* read as a
        # sentence about a project that declares none, which is every project
        # whose commands run at its code root.
        "because": "the facet states a run that answers for this command in "
                   + (f"the `{command_root}` command root"
                      if command_root else "the code root")
                   + "; whether it reaches a given change is `covers`.",
    }


def _sorted_texts(values: Iterable[config.Value]) -> list[config.Value]:
    """Each distinct name once, in order -- a record's names being the reader's strings."""
    return [name for name in sorted({config.as_text(value) for value in values})]


def _mirroring(configuration: config.Config, command: str,
               command_root: str | None) -> list[config.Block]:
    """Every record of § 2's facet that mirrors this command in this root.

    ⛔ One filter and not one per caller: `mirrors` and `covers` ask the same
    question of the same facet, and the pair § 1 makes the key is easy to reduce
    to its text in one of two places -- which is the per-consumer reading the
    facet exists to delete.

    ⚠️ **A part the record states is the command too** (§ 2): the run answers for
    each part of the command it mirrors, so asking about one of them reaches the
    same record the guard refuses on.
    """
    wanted = " ".join(command.split())
    return [
        record
        for record in configuration.mirrors()
        if (record["normalised"] == wanted or wanted in config.as_list(record.get("parts", [])))
        and record[config.COMMAND_ROOT_REF] == command_root
    ]


def covers(
    configuration: config.Config,
    command: str,
    event: str,
    ref: str,
    kind: str | None = None,
    paths: list[str] | None = None,
    command_root: str | None = None,
) -> config.Block:
    """Which of § 2's four answers this change gets about this command.

    The change is its three facts, which are the three a trigger states: the
    event that produced it, the ref it is against, and the type of that event
    where the host sends one. ⚠️ `kind` is the **event's** type and not a
    change's kind in any other sense -- § 2's type clause, read from the other
    side.

    ⚠️ Every record mirroring the command is read and the answers ranked, never
    the first one found: a command mirrored by two entries is covered where
    either reaches the change, and stopping at the first would report *out of
    scope* on the strength of the entry that happens to be written above.

    ⛔ `command_root` is § 1's, as it is above: the question is about a command
    in a root, and a change covered in one package root is not covered in the
    other merely because the command is spelled the same.
    """
    paths = paths or []
    change: config.Block = {"event": event, "ref": ref, "type": kind, "paths": [*paths]}
    found = mirrors(configuration, command, command_root)
    # Both of that answer's negative values land here, and § 2's table is why
    # they land on the same verdict: an empty facet and a command nothing
    # mirrors are each *nothing to read*, however differently they got there.
    if not found["mirrored"]:
        return {
            "command": command,
            config.COMMAND_ROOT_REF: command_root,
            "change": change,
            "verdict": NO_ANSWER,
            "because": found["because"],
            "per_run": [],
        }
    per_run: list[config.Value] = []
    answers: list[dict[str, str]] = []
    for record in _mirroring(configuration, command, command_root):
        answer = _answer_for(record, event, ref, kind, paths)
        answers.append(answer)
        per_run.append({
            "mirrored_by": record["mirrored_by"],
            "workflow": record["workflow"],
            "job": record["job"],
            "check": record["check"],
            **answer,
        })
    # The same ranking `_answer_for` applies inside one entry, for § 2's stated
    # reason: a run that reaches this change exists, so there is something to
    # read, whatever a sibling entry could not say.
    answered = {a["answer"] for a in answers}
    verdict = next(
        (answer for answer in ANSWERS if answer in answered), NO_ANSWER
    )
    return {
        "command": command,
        config.COMMAND_ROOT_REF: command_root,
        "change": change,
        "verdict": verdict,
        "because": next(a["because"] for a in answers if a["answer"] == verdict),
        "per_run": per_run,
    }


def reaches(
    record: config.Block, event: str, ref: str, kinds: Iterable[str | None], paths: list[str]
) -> dict[str, str]:
    """§ 2's answer for one record of the facet, against a change whose event type is one of several.

    The question a guard asks of a change that is not on the host yet (§ 18): the
    push that puts it there produces an event whose type is not known in advance
    -- `opened` for the change's first head, `synchronize` after it -- so each
    candidate is asked. ⛔ **Reached only where every candidate reaches it**, and
    unestablished where they disagree: which of the types the next push produces
    is not read here, so a trigger firing on one of them alone may run nothing
    for it. Measured by review: read as reached where any one reached, a
    workflow filtering on `opened` refused a call for an already-open change the
    host would not run it for.
    """
    answers = [_answer_for(record, event, ref, kind, paths) for kind in kinds]
    if not answers:
        return {"answer": NO_ANSWER,
                "because": "no event type was stated for the change, so nothing was asked (§ 2)"}
    reached = [kind for kind, a in zip(kinds, answers) if a["answer"] == REACHED]
    if reached and len(reached) != len(answers):
        return {
            "answer": NO_ANSWER,
            "because": f"{record['mirrored_by']} fires on `{event} -> {ref}` for the "
                       f"{', '.join(str(kind) for kind in reached)} type alone, and which "
                       "type the next push produces is not read here, so whether it runs "
                       "for this change is unestablished (§ 2)",
        }
    ranked = next(answer for answer in ANSWERS if answer in {a["answer"] for a in answers})
    return next(a for a in answers if a["answer"] == ranked)


# The event types the next push of a change produces on the host: `opened` for the
# change's first head and `synchronize` for every head after it. Which one it is
# is not read here, so a trigger answering the two differently is unestablished
# rather than reached (§ 18).
NEXT_EVENT_TYPES: tuple[str, ...] = ("opened", "synchronize")
CHANGE_EVENT, PUSH_EVENT = "pull_request", "push"


def push_events(branch: str, base: str) -> list[tuple[str, str, tuple[str | None, ...]]]:
    events: list[tuple[str, str, tuple[str | None, ...]]] = [(PUSH_EVENT, branch, (None,))]
    if branch != base:
        events.append((CHANGE_EVENT, base, NEXT_EVENT_TYPES))
    return events


def selection_for(configuration: config.Config, base: str) -> config.Block:
    held = configuration.selection()
    if held["holds"] is not True:
        return held
    for run in configuration.defined_runs():
        if not config.states_lists(run):
            continue
        after = reaches(_as_a_record(run), PUSH_EVENT, base, (None,), [])
        if after["answer"] != REACHED:
            return {**held, "holds": False, "because": (
                f"no push to `{base}` starts the `{run['workflow']}` workflow, so no full run "
                "after a merge would find what a selection missed (§ 2)")}
    return held


def _as_a_record(run: config.Block) -> config.Block:
    return {"mirrored_by": f"the `{run['workflow']}` workflow", "workflow": run["workflow"],
            "triggers": run["triggers"], config.STEP: None, "check": run["workflow"],
            config.WATCHES: run[config.WATCHES], config.CHANGE_PATHS: run[config.CHANGE_PATHS],
            "paths": {"workflow": run["paths"], "job": None}}


def kept_off(configuration: config.Config, base: str, paths: list[str]) -> list[config.Block]:
    if selection_for(configuration, base)["holds"] is not True:
        return []
    records = configuration.mirrors() + [_as_a_record(run) for run in configuration.defined_runs()
                                         if not config.as_list(run["commands"])]
    return [{"check": record["check"], "workflow": record["workflow"], "step": record[config.STEP],
             "because": "the change touches no file this check watches"}
            for record in records if record[config.WATCHES] is not None
            and filtered_out(record[config.CHANGE_PATHS], paths)]


def names_of(configuration: config.Config, touched: config.Block) -> list[str]:
    keys = (("filename", "previous_filename") if configuration.selection()["holds"] is True
            else ("filename",))
    return [name for key in keys if (name := config.as_text(touched.get(key)))]


def workflows_kept_off(configuration: config.Config, base: str, paths: list[str]) -> list[str]:
    if selection_for(configuration, base)["holds"] is not True:
        return []
    return [config.as_text(run["workflow"]) for run in configuration.defined_runs()
            if config.states_lists(run) and filtered_out(run[config.CHANGE_PATHS], paths)]


def selected(configuration: config.Config, workflow: str, event: str, ref: str,
             paths: list[str]) -> list[str]:
    names = checks_in(configuration, workflow)
    if not names:
        raise ConfigError("host.checks", f"states no check that is a step of `{workflow}` (§ 2).")
    away = {one["check"] for one in kept_off(configuration, ref, paths)
            } if event == CHANGE_EVENT else set[config.Value]()
    return [name for name in names if name not in away]


def _touched_since(commit: str) -> list[str]:
    try:
        listed = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", f"{commit}...HEAD"],
            capture_output=True, text=True, errors="surrogateescape", check=False)
        why = listed.stderr.strip() if listed.returncode != 0 else ""
    except OSError as error:
        why = str(error)
    if why:
        print(f"what changed since {commit} was not read, so every check is selected: {why}",
              file=sys.stderr)
        return []
    return [path for path in listed.stdout.split("\0") if path]


def pushed(record: config.Block, branch: str, base: str, paths: list[str]) -> dict[str, str]:
    answers = [reaches(record, event, ref, kinds, paths)
               for event, ref, kinds in push_events(branch, base)]
    ranked = next(answer for answer in ANSWERS if answer in {a["answer"] for a in answers})
    return next(a for a in answers if a["answer"] == ranked)


def reaching(
    configuration: config.Config,
    event: str,
    ref: str,
    kind: str | None = None,
    paths: list[str] | None = None,
) -> config.Block:
    """Which workflows of § 2's facet reach this change, read off every record.

    The question a wait on a change's runs asks before it can end: which runs
    should exist for this change at all. ⛔ **Asked of every record and not of
    one command**, since a wait is about the change and every run reaching it,
    whatever command each mirrors -- and answered per **workflow**, the key the
    host lists a run under (§ 2).

    ⚠️ A workflow is reached where any of its records answers `reached`, by
    § 2's ranking: a run that reaches the change exists, so a sibling job that
    filters it out does not unmake it. A workflow none of whose records reaches
    the change is named with the answer `_ranked` puts first and its reason, so
    a caller can say which workflows nothing could place -- ⛔ never read as
    reached, and never as a run that is missing.
    """
    paths = paths or []
    per_workflow: dict[str, list[dict[str, str]]] = {}
    for record in configuration.mirrors():
        workflow = config.as_text(record["workflow"])
        per_workflow.setdefault(workflow, []).append(
            _answer_for(record, event, ref, kind, paths)
        )
    reached: list[str] = []
    elsewhere: list[config.Value] = []
    for workflow in sorted(per_workflow):
        answers = per_workflow[workflow]
        answered = {answer["answer"] for answer in answers}
        verdict = next(answer for answer in ANSWERS if answer in answered)
        if verdict == REACHED:
            reached.append(workflow)
            continue
        elsewhere.append({
            "workflow": workflow,
            "answer": verdict,
            "because": next(a["because"] for a in answers if a["answer"] == verdict),
        })
    return {
        "change": {"event": event, "ref": ref, "type": kind, "paths": [*paths]},
        "reached": [*reached],
        "not_reached": elsewhere,
        "left_out": [*kept_off(configuration, ref, paths)] if event == CHANGE_EVENT else [],
    }


def conclusion(steps: object, passed: bool, superseded_by: str | None = None,
               stopped: bool = False) -> config.Block:
    """Which of § 2's five readings a run that was `reached` concluded in.

    The three facts a caller reads off the host, and ⛔ **nothing else read
    here**: how many steps the run's jobs executed, whether the host calls it a
    pass, and the id of the run that retired it where one did. ⚠️ **The host's
    own conclusion string is deliberately not an input.** A `cancelled` arrives
    on several of these readings and a project's own runner account decides which,
    so a map keyed on that word would answer one of them for all -- and it
    would put the host's vocabulary in this file, which the module's first rule
    forbids for the same reason.

    ⛔ **Superseded outranks every other reading**, which is § 2's one stated
    precedence here: a successor exists, so there is a run to read, and what the
    retired one did or did not do stops mattering the moment there is a newer
    one for the same group.

    ⛔ **Zero steps is *never started* and never a failing check.** That is the
    reading this whole function exists for: on an account whose runners take one
    job at a time a job's budget is spent queued, so a short check at the back of
    the line concludes having run nothing -- an outcome of the queue wearing the
    conclusion of an outcome of the change.

    ⚠️ **A step count the caller could not establish is not an input either**,
    and this function has no value for it: § 2 reports an unanswerable
    precondition as the precondition it was, so a caller in that position says
    *precondition 3 is unanswered* rather than asking here and being told the run
    never started. The command line makes both facts required for that reason.

    ⛔ **Two inputs are refused rather than read as the absence they resemble**,
    which is § 2's own rule for every key here whose absence means something: a
    step count below zero is no count the host produces, and it would fall past
    the zero-step arm into a reading about the change; and a successor id given
    blank is the same text as one the caller meant to fill in, which would read
    as *no successor* and send a reader to a verdict instead of to a run.
    ⚠️ Raised rather than returned, the five readings being the whole of what
    this function may answer -- a sixth value for *you asked wrongly* is a value
    callers would have to handle alongside the five the surface states.
    """
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
        raise ValueError(
            f"steps is {steps!r}; it is how many steps the run's jobs executed, a "
            "whole number of at least zero. A count below zero is no count the host "
            "produces and would read past the never-started arm as a reading about "
            "the change (§ 2)."
        )
    if superseded_by is not None and not str(superseded_by).strip():
        raise ValueError(
            "superseded_by is blank; § 2 makes a successor's absence the id not being "
            "given at all, and a blank one is the same text as an id somebody meant to "
            "write. Read as the absence it sends a consumer to a verdict rather than "
            "to the run that answers."
        )
    if superseded_by:
        return {
            "reading": SUPERSEDED,
            "because": f"the `{superseded_by}` run retired this one, which a "
                       "`host.runner` supersession group arranges deliberately, so "
                       "this run is about an earlier state of the change and the "
                       "successor is what answers about this one (§ 2)",
            "coverage": False,
            "about_the_change": False,
            "read_instead": superseded_by,
        }
    if steps == 0:
        return {
            "reading": NEVER_STARTED,
            "because": "the run concluded having executed no step, so nothing about "
                       "the change was ever examined -- a queue a job never reached "
                       "the front of, a suspended account, or a label with no runner "
                       "behind it. § 2's precondition 3, reported as the step it was",
            "coverage": False,
            "about_the_change": False,
            "read_instead": None,
        }
    if stopped and not passed:
        return {
            "reading": STOPPED,
            "because": "the run was cancelled after it had started, and nothing in it had failed, "
                       "so it says nothing about the change (§ 2)",
            "coverage": False,
            "about_the_change": False,
            "read_instead": None,
        }
    if passed:
        return {
            "reading": GREEN,
            "because": "the run executed steps and the host calls it a pass, which is "
                       "§ 2's preconditions 3 and 4 both met -- for this commit, which "
                       "is precondition 2 and the caller's to have established",
            "coverage": True,
            "about_the_change": True,
            "read_instead": None,
        }
    return {
        "reading": FAILED,
        "because": "the run executed steps and did not pass, which is the one of the "
                   "five readings that is about the change (§ 2). ⚠️ An environment "
                   "failure is not a finding and consumes no fix cycle, and which of "
                   "the two this is the log says rather than the conclusion",
        "coverage": False,
        "about_the_change": True,
        "read_instead": None,
    }


def check_reading(found: int | None, ran: bool | None, passed: bool,
                  why: str = "", stopped: bool = False) -> config.Block:
    if found is None or found > 1 or (found == 1 and ran is None):
        return {
            "reading": None,
            "because": (why if found is None or found == 1 else
                        f"{found} steps of the run carry this name, so which one is the check "
                        "is not established (§ 2)")
            or "the host does not say how this step ended, so its result is not established (§ 2)",
        }
    if found == 0:
        return {"reading": NEVER_STARTED,
                "because": "not run: the run has no step of this name (§ 2)"}
    if stopped:
        return {"reading": STOPPED,
                "because": "its step was cancelled after it had started (§ 2)"}
    if not ran:
        return {"reading": NEVER_STARTED,
                "because": f"not run: {why or 'its step did not run'} (§ 2)"}
    if passed:
        return {"reading": GREEN, "because": "its step ran and passed (§ 2)"}
    return {"reading": FAILED, "because": "its step ran and failed (§ 2)"}


def group_reading(checks: list[config.Block], whole: config.Block) -> config.Block:
    if whole["reading"] in (SUPERSEDED, NEVER_STARTED):
        return whole

    def named(reading: str | None) -> list[str]:
        return [f"`{check['check']}`" for check in checks if check["reading"] == reading]

    failed, not_run, unread = named(FAILED), named(NEVER_STARTED), named(None)
    if failed:
        return {**whole, "reading": FAILED, "coverage": False, "about_the_change": True,
                "because": f"{', '.join(failed)} failed, a step each of this run's job (§ 2)"}
    cut = named(STOPPED)
    if cut and whole["reading"] == FAILED:
        return whole
    if cut or whole["reading"] == STOPPED:
        return {**whole, "reading": STOPPED, "coverage": False, "about_the_change": False,
                "because": f"{', '.join(cut) or 'a step before the checks'} was cancelled after it "
                           "had started, so this run says nothing about the change (§ 2)"}
    if not_run:
        return {**whole, "reading": NEVER_STARTED, "coverage": False, "about_the_change": False,
                "because": f"{', '.join(not_run)} did not run, whatever the host calls the job "
                           "(§ 2)"}
    if unread:
        return {**whole, "reading": None, "coverage": False, "about_the_change": False,
                "because": f"the result of {', '.join(unread)} is not established (§ 2)",
                "unanswered": f"the result of {', '.join(unread)} could not be read. ⛔ Neither "
                              "green nor failed (§ 2)."}
    return whole


def checks_in(configuration: config.Config, workflow: object) -> list[str]:
    return [config.as_text(record[config.STEP]) for record in configuration.mirrors()
            if record["workflow"] == workflow and record[config.STEP] is not None]


def runner(configuration: config.Config) -> config.Block:
    """Where this project's jobs run, or that the host kind's own default answers.

    The one place an installer reads the label, the budget and the supersession
    group it writes into a generated workflow -- ⛔ **and it writes no literal of
    its own**, which is § 2's rule and the reason this answer exists rather than
    each writer reading the key.

    ⛔ `stated: false` is the project's decision and not a gap, so nothing here
    names a default: § 2 keeps the per-kind label off the surface, and a value
    invented at this point would be the fact the facet exists to have stated.
    """
    stated = configuration.runner()
    if stated is None:
        return {
            "stated": False,
            "runner": None,
            "because": "`host.runner` is absent, which § 2 states as the host kind's "
                       "own default runner being the answer. What that default is "
                       "lives with the per-kind template and nowhere on the surface, "
                       "so nothing here names one.",
        }
    return {
        "stated": True,
        "runner": stated,
        "because": (
            "the project states where its jobs run. Its runners take "
            f"{stated['concurrent_jobs']} job(s) at once, so `budget_minutes` is "
            + ("a queue budget rather than a run budget (§ 2): a job can be "
               "cancelled having never started."
               if stated["budget_is_a_queue_budget"]
               else "a budget on a job that does not wait alone in line.")
        ),
    }


def facet(configuration: config.Config) -> config.Block:
    """The facet as a consumer reads it, with what an empty one means."""
    records = configuration.mirrors()
    return {
        "checks": [record for record in records],
        "empty": not configuration.get("host.checks"),
        # ⚠️ Carried for the reason `runner` below is: a reader printing the
        # facet is about to run a mirrored command or ask about one, and which
        # directory each runs in is the fact § 1 states beside it. ⛔ Rendered
        # rather than left to the entries, because a root an entry names is a
        # name until something resolves it.
        config.COMMAND_ROOTS: {
            name: configuration.command_root(name)
            for name in configuration.command_roots()
        },
        # ⚠️ Carried here as well as behind its own subcommand, because a reader
        # printing the facet is a reader about to write or wait for a run, and
        # where those run is the same statement one key over.
        "runner": runner(configuration),
        "report": (
            ["`host.checks` is empty: § 2 states that as every verdict being "
             "local, so every question about a host run here comes back no "
             "answer rather than not covered."]
            if not configuration.get("host.checks")
            else []
        ),
    }


# --- the self-test ---------------------------------------------------------


def _surface_text() -> str:
    with config.open_surface(SURFACE) as handle:
        return handle.read()


def _a_configuration(
    checks: config.Value, command_roots: config.Value = None, *, one_root: bool = False,
    selection: config.Value = None,
) -> config.Config:
    """A loadable configuration whose `host.checks` is the stated list.

    Built from an example rather than written here, so a facet this module reads
    is one the reader beside it accepts -- a planted configuration that does not
    load would make every answer below an answer about nothing.

    `command_roots` is § 1's block, absent by default: the example states none,
    which is the shape every answer below was written against and the one that
    has to keep answering identically.

    `one_root` writes the same facts as § 1's collection of one root, its path
    and its command roots inside the one entry -- the only form that states a
    root's command roots beside its other per-root blocks.
    """
    import yaml

    path = os.path.join(
        os.path.dirname(SURFACE), "examples", "github-issues.yaml"
    )
    with open(path, encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = config.as_block(config.as_value(loaded))
    host = data.setdefault("host", {})
    if isinstance(host, dict):
        host["checks"] = checks
        if selection is not None:
            host["selection"] = selection
            config.as_block(config.as_block(data["levels"])["radius"])["mode"] = config.RADIUS_READ
    if command_roots is not None:
        data[config.COMMAND_ROOTS] = command_roots
    if one_root:
        roots = config.as_block(data["roots"])
        entry: config.Block = {"path": roots["code"]}
        if config.COMMAND_ROOTS in data:
            entry[config.COMMAND_ROOTS] = data.pop(config.COMMAND_ROOTS)
        roots["code"] = {"a-root": entry}
    # § 17's refusal reads `host.checks` to find a local check the host already
    # runs, so a plant that happens to collide with one would be refused by the
    # reader rather than answered here.
    data["checks_local"] = []
    config.as_block(data["test_tiers"]).pop("at_release", None)
    return config.load_text(config._dump_yaml(data), ".", check_paths=False)


# The events the fixtures below describe a change as having. ⚠️ Fixture data and
# **not** a vocabulary this module holds -- § 2 states the event set is the
# host's, so these are two events a change can have and not two this module
# knows about. `an-event-this-module-has-never-heard-of` is the plant that keeps
# the distinction honest.
A_PULL_REQUEST, A_PUSH = "pull_request", "push"

ONE_ENTRY: list[config.Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": ["pull_request -> *", "push -> main"],
}]

TYPED: list[config.Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": "pull_request(opened, ready_for_review) -> *",
}]

FILTERED: list[config.Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": "pull_request -> *",
    "paths": ["a-tree/**"],
}]

# § 2's other sense, written through the key the reader normalises rather than
# with a record built here: the shape is the statement, so a fixture that handed
# this module a record would assert the comparison and leave the reader's own
# walk -- including every refusal § 2 carries -- out of it.
#
# ⛔ Named for the fixture it is and not for the sense, because `config.EXCLUDING`
# is the key's one spelling: a second `EXCLUDING` in this file would be one name
# meaning a configuration here and a key one module over.
EXCLUDING_FILTER: list[config.Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": "pull_request -> *",
    "paths": {config.EXCLUDING: ["a-tree/**"]},
}]

# One level in each sense, which § 2 permits: the workflow watches a tree and the
# job excludes a subtree of it. ⚠️ The two levels are a conjunction whichever
# senses they are in, so the job's exclusion is what decides a change the
# workflow's filter admits.
EACH_SENSE: list[config.Value] = [{
    "workflow": "A workflow",
    "triggers": "pull_request -> *",
    "paths": ["a-tree/**"],
    "jobs": [
        {"job": "a-job", "mirrors": "a-mirrored-command",
         "paths": {config.EXCLUDING: ["a-tree/one/**"]}},
    ],
}]

FOUR_JOBS: list[config.Value] = [{
    "workflow": "A workflow",
    "triggers": "pull_request -> *",
    "paths": ["a-tree/**"],
    "jobs": [
        {"job": "a-job", "mirrors": "a-mirrored-command", "paths": ["a-tree/one/**"]},
        {"job": "another-job", "mirrors": "another-mirrored-command"},
    ],
}]

# § 1's case, as a facet this module answers about: one command name in
# two command roots, each mirrored by a workflow of its own. ⚠️ The two entries
# are identical but for the root, which is the whole point -- keyed on the text
# alone, one of them is unreachable.
TWO_ROOTS: config.Block = {
    "a-package-root": {"path": "a-tree/one"},
    "a-root-reached-through-a-form": {"invoke": "a-wrapper <command>"},
}

ONE_NAME_TWO_ROOTS: list[config.Value] = [
    {
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-package-root",
        "triggers": "pull_request -> *",
    },
    {
        "workflow": "Another workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-root-reached-through-a-form",
        "triggers": "push -> main",
    },
]


def self_test() -> int:
    """Hold the grammar to the surface, then every answer to a planted facet."""
    failures: list[str] = []

    def check(label: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}"
              + (f": {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(label)

    # ⛔ Flattened, because every assertion below quotes a sentence out of a
    # document that is hard-wrapped at a stated width: a phrase that crosses a
    # line break is **there** and a substring search says it is not, so an
    # assertion that moved with a reword would read as a rule that had been
    # deleted. ⚠️ Measured on this suite -- the first form of the sense
    # assertion below quoted eleven words that the surface happens to wrap in
    # the middle of, and it failed against a surface stating exactly them.
    surface = " ".join(_surface_text().split())

    print("what a push of a branch starts, over both events it produces (§ 18)")
    for label, trigger, branch, expected in (
            ("a run on a pull request alone is started by a push to a change's branch",
             "pull_request -> main", "feature/1-x", REACHED),
            ("a run on a push to any branch is started too", "push -> *", "feature/1-x", REACHED),
            ("a run on a push to the base alone is not", "push -> main", "feature/1-x",
             OUT_OF_SCOPE),
            ("a push to the base itself opens no pull request", "pull_request -> main", "main",
             OUT_OF_SCOPE)):
        started = pushed({"mirrored_by": "the `A run` workflow", "workflow": "A run",
                          "triggers": trigger, "paths": {"workflow": None, "job": None}},
                         branch, "main", ["app/core.txt"])
        check(label, started["answer"] == expected, repr(started))

    print("the grammar this module carries is the surface's")
    # ⛔ The first of these is the one that matters most: it asserts that this
    # module has no trigger parser of its own. § 2's form is one grammar, and a
    # second reading of it here would be free to disagree with the reader every
    # consumer loads the facet through.
    # ⛔ Read off this module's own source, and ⛔ **not off a name and not off
    # what a compiled pattern contains.** Two forms of this assertion were
    # written and both held nothing: the first matched the literal name
    # `TRIGGER` and would have passed a `_TRIGGER_RE`, and the second searched
    # compiled patterns for § 2's arrow — which a parenthesis inside the
    # pattern truncates away, measured by planting a parser whose first group
    # closed before the arrow and watching the check stay green.
    #
    # ⚠️ What is asserted instead is positive and countable: the reader's parser
    # is called, and the one expression this module compiles is the path glob.
    # ⛔ **It does not reach a parser written with `str.split`** — nothing here
    # does, the arrow being a return annotation on half the functions in this
    # file — and that residue is stated with the check rather than left to
    # read as covered.
    with open(os.path.abspath(__file__), encoding="utf-8") as handle:
        own_source = handle.read()
    compiled = [found.start() for found in re.finditer(r"re\.compile\(", own_source)]
    check(
        "the reader's trigger parser is what this module calls",
        hasattr(config, "parse_trigger") and "config.parse_trigger(" in own_source,
        "this module does not call `config.parse_trigger`, so whatever reads a "
        "trigger here is a second spelling of one grammar",
    )
    check(
        "and the one expression it compiles is the path glob",
        len(compiled) == 1,
        f"{len(compiled)} compiled expression(s) in this module, where § 2's "
        "grammar is the reader's and a path glob is the only pattern left",
    )
    check(
        "§ 2 states `*` as the ref a trigger filters on none by",
        f"`{ANY}` for any" in surface,
        "the any-ref spelling is not stated with the trigger's three parts",
    )
    check(
        "§ 2 states that `reached` outranks the other three",
        f"`{REACHED}` outranks the other three" in surface,
        "the one ordering fact `ANSWERS` copies is not on the surface, so the "
        "ranking this module applies is held to nothing",
    )
    # § 2's second sense of a path filter: the key it is written under, and the
    # rule the excluding arm of `_within` performs. ⛔ Held here rather than
    # taken on trust, for the reason the any-ref spelling is: the key is the
    # reader's constant and renaming it there would turn this arm off, while the
    # asymmetry is a judgement this module would otherwise be making for itself.
    # ⛔ Against the sentence that states the rule and not against the fence
    # that illustrates it. ⚠️ Measured by review: the first form of this
    # assertion matched `excluding: [` and that text occurs **once**, inside an
    # example — so rewriting that example as a block sequence, which § 2 itself
    # says a host may write, reddened this module with the rule untouched, and
    # moving the rule to another key while leaving the stale example behind kept
    # it green. Both directions wrong, from one string in the wrong place.
    check(
        f"§ 2 states the excluding sense under `{config.EXCLUDING}`",
        f"a mapping under `{config.EXCLUDING}:` is the other" in surface,
        "the key the reader normalises that sense from is not one the surface "
        "states as the rule, so the shape this module reads is held to nothing",
    )
    check(
        "§ 2 states that an excluding filter excludes a change only where every path matches",
        "**not every** path it touches matches one" in surface,
        "the asymmetry the excluding arm performs is not on the surface, so "
        "treating the two senses as mirror images would redden nothing",
    )
    check(
        "§ 2 states that the event vocabulary is the host's and not this facet's",
        "event vocabulary is the host's" in surface,
        "the rule this module declines to enumerate events under is not stated, "
        "so an unrecognised event may have become refusable again",
    )
    for answer in ANSWERS:
        check(
            f"§ 2 names the `{answer}` answer",
            f"**{answer}**" in surface,
            "this module's answer is not one the surface names",
        )
    for reading in sorted(READINGS):
        check(
            f"§ 2 names the `{reading}` reading",
            f"**{reading}**" in surface,
            "this module's reading of how a run concluded is not one the surface "
            "names, so the five values a consumer reports are held to nothing",
        )
    check(
        "§ 2 states that a superseded run sends the reader to its successor",
        "says *read the successor*" in surface,
        "the one precedence this module applies to the five readings is not on "
        "the surface, so the order it resolves them in is held to nothing",
    )
    check(
        "§ 2 states that a run that executed no step is no answer",
        "without executing a step is no answer" in surface,
        "the rule the zero-step arm performs is not stated, so the arm is a "
        "judgement of this module's rather than the surface's",
    )

    print("\nhow a run concluded, which is not which run answers")
    for label, args, expected in (
        ("a run that executed steps and passed", (4, True, None), GREEN),
        ("a run that executed steps and did not", (4, False, None), FAILED),
        # ⛔ The reading this subcommand exists for. Before it, a consumer read
        # the conclusion and reported a failing check for a job that was never
        # given a runner -- a fact about the queue wearing a fact about the code.
        ("a run cancelled having executed no step", (0, False, None), NEVER_STARTED),
        ("a run retired by a newer one", (4, False, "a-newer-run"), SUPERSEDED),
        # ⛔ Superseded outranks each of the other three, asserted on all three
        # rather than on the one that is easy to reach: a successor exists, so
        # there is something to read whatever the retired run did.
        ("a superseded run that had also executed no step", (0, False, "a-newer-run"),
         SUPERSEDED),
        ("a superseded run that had passed", (4, True, "a-newer-run"), SUPERSEDED),
        ("a run cancelled after it had started", (2, False, None, True), STOPPED),
        ("a cancelled run a newer one retired", (2, False, "a-newer-run", True), SUPERSEDED),
        ("a run cancelled in the queue", (0, False, None, True), NEVER_STARTED),
        ("a run that passed before the cancel reached it", (2, True, None, True), GREEN),
    ):
        got = conclusion(*args)
        check(f"{label} is `{expected}`", got["reading"] == expected,
              f"read {got['reading']!r} -- {got['because']}")
    for label, facts, expected_reading in (
        ("a check whose step passed", (1, True, True), GREEN),
        ("a check whose step failed", (1, True, False), FAILED),
        ("a check whose step did not run", (1, False, False), NEVER_STARTED),
        ("a check the run has no step for", (0, None, False), NEVER_STARTED),
        ("a check two steps carry the name of", (2, None, False), None),
        ("a check whose steps could not be read", (None, None, False), None),
        ("a check the host does not say the end of", (1, None, False), None),
        ("a check whose step was cancelled after it had started", (1, False, False, "", True),
         STOPPED),
    ):
        read_as = check_reading(*facts)
        check(f"{label} is `{expected_reading or 'not established'}`",
              read_as["reading"] == expected_reading and bool(read_as["because"]), repr(read_as))
    green_job = conclusion(4, True)
    unrun = group_reading([{"check": "One", "reading": GREEN},
                           {"check": "Two", "reading": NEVER_STARTED}], green_job)
    check("a green job over a check that did not run is not green, and names the check",
          unrun["reading"] == NEVER_STARTED and not unrun["coverage"]
          and "`Two`" in str(unrun["because"]), repr(unrun))
    cancelled = conclusion(4, False, None, True)
    for label, kinds, wanted in (
        ("one of its checks was cancelled and none failed", [GREEN, STOPPED, NEVER_STARTED],
         STOPPED),
        ("a check had failed before the cancel", [FAILED, STOPPED], FAILED),
        ("the cancel came before its first check", [NEVER_STARTED, NEVER_STARTED], STOPPED),
    ):
        got = group_reading([{"check": str(at), "reading": one} for at, one in enumerate(kinds)],
                            cancelled)
        check(f"a cancelled run is `{wanted}` where {label}",
              got["reading"] == wanted and not got["coverage"], repr(got))
    failed_elsewhere = group_reading([{"check": "One", "reading": STOPPED}], conclusion(4, False))
    check("and a run in which something else had failed stays failed",
          failed_elsewhere["reading"] == FAILED, repr(failed_elsewhere))
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        status = main(["conclusion", "--steps", "2", "--passed", "no", "--stopped"])
    check("and the command says it of a run a caller says was stopped",
          status == 0 and STOPPED in printed.getvalue(), printed.getvalue())
    retired = conclusion(4, False, "a-newer-run")
    check("and a retired run stays retired, whatever its checks did",
          group_reading([{"check": "One", "reading": FAILED}], retired) == retired)
    check(
        "only the green reading is coverage",
        [r for r in (conclusion(4, True), conclusion(4, False), conclusion(0, False),
                     conclusion(4, False, "a-newer-run"))
         if r["coverage"]] == [conclusion(4, True)],
        "a reading that is not green was reported as coverage, which is the "
        "direction § 2's absence rule has to err against",
    )
    check(
        "and only the two that examined the change are about it",
        [r["reading"] for r in (conclusion(4, True), conclusion(4, False),
                                conclusion(0, False), conclusion(4, False, "a-run"))
         if r["about_the_change"]] == [GREEN, FAILED],
        "a no-answer reading was reported as a fact about the change, which is "
        "what sends a reader to fix a diff over a queue",
    )
    check(
        "a superseded reading names the run to read instead",
        conclusion(0, False, "a-newer-run")["read_instead"] == "a-newer-run"
        and conclusion(0, False)["read_instead"] is None,
        "the successor was not named, so the consumer is told a run is no answer "
        "and not where the answer is",
    )
    # ⛔ The two inputs that resemble an absence, each asserted to be refused
    # rather than read as one. Both fail in the permissive direction: a negative
    # count falls past the never-started arm into a reading about the change, and
    # a blank successor reads as *no successor* and sends a reader to a verdict.
    refusable: tuple[tuple[str, tuple[object, bool, str | None]], ...] = (
        ("a step count below zero", (-1, False, None)),
        ("a step count that is not a count", ("4", False, None)),
        ("a step count written as a flag", (True, False, None)),
        ("a successor id given blank", (4, False, "   ")),
        ("a successor id given empty", (4, False, "")),
    )
    for label, refused_args in refusable:
        try:
            conclusion(*refused_args)
            refused = False
        except ValueError:
            refused = True
        check(f"{label} is refused rather than read as the absence", refused,
              "the input was read as though it had not been given, which is the "
              "permissive direction on both of them")
    # ⛔ Read off this module's own source, and ⚠️ **off the half of it above
    # this suite**: the assertion has to name the words it forbids, so a scan of
    # the whole file would be a check that can never pass. The split is at the
    # banner the suite opens with, and what is scanned is every line a run of
    # `conclusion` can reach.
    #
    # § 2 states that the host's vocabulary is the host's, and the hazard is
    # specific: one `cancelled` arrives on two of these readings, so a map keyed
    # on that word answers one of the two for both -- and does it while looking
    # like a careful reading.
    answering_half = own_source.split("# --- the self-test")[0]
    check(
        "the split that scan reads is the banner this suite opens with",
        answering_half != own_source,
        "the self-test banner moved or was renamed, so the scan below is over "
        "the whole file and can never pass",
    )
    for word in ("cancelled", "success", "failure", "timed_out", "skipped",
                 "neutral", "stale", "action_required"):
        check(
            f"this module holds no conclusion named `{word}`",
            f'"{word}"' not in answering_half and f"'{word}'" not in answering_half,
            "a host conclusion name is carried here, which § 2 forbids and which "
            "collapses two readings that share one word",
        )

    print("\nwhere this project's jobs run")
    stated = _a_configuration(ONE_ENTRY)
    stated_host = stated.data.setdefault("host", {})
    if isinstance(stated_host, dict):
        stated_host["runner"] = {
            "label": "a-runner-label",
            "concurrent_jobs": 1,
            "budget_minutes": 30,
            "supersedes": "a-supersession-group",
        }
    answered = runner(stated)
    answered_runner = config.as_block(answered["runner"])
    check(
        "a stated runner is reported with its label",
        bool(answered["stated"]) and answered_runner["label"] == "a-runner-label",
        f"answered {answered!r}",
    )
    check(
        "and a single-runner account makes the budget a queue budget",
        bool(answered_runner["budget_is_a_queue_budget"])
        and "queue budget" in config.as_text(answered["because"]),
        "the pair § 2 says gives the budget its meaning was not read as one",
    )
    absent = runner(_a_configuration(ONE_ENTRY))
    check(
        "an absent runner is the project's stated absence",
        absent["stated"] is False and absent["runner"] is None,
        f"answered {absent!r}",
    )
    # ⛔ The direction that matters: § 2 keeps the per-kind default off the
    # surface, so a report that named one would be this module inventing the
    # fact the facet exists to have stated -- and every workflow file would then
    # be held to a label nobody chose.
    check(
        "and names no default of its own",
        "ubuntu" not in json.dumps(absent).lower()
        and "latest" not in json.dumps(absent).lower(),
        "the absent answer named a runner label, which is a default this surface "
        "does not carry",
    )

    print("\nthe facet's own absence")
    empty = _a_configuration([])
    for label, said in (
        ("mirrors", mirrors(empty, "a-mirrored-command")["answer"]),
        ("covers",
         covers(empty, "a-mirrored-command", A_PULL_REQUEST, "main")["verdict"]),
    ):
        check(
            f"`checks: []` answers no answer to `{label}`",
            said == NO_ANSWER,
            f"answered {said!r}, and § 2 makes an empty list no answer rather "
            "than a command the host does not run",
        )
    check(
        "`checks: []` is reported as a stated absence rather than an empty read",
        bool(facet(empty)["empty"]) and bool(facet(empty)["report"]),
        "an empty facet came back with nothing said about it",
    )

    print("\na command no entry mirrors")
    one = _a_configuration(ONE_ENTRY)
    unmirrored = mirrors(one, "an-unmirrored-command")
    check(
        "is a definite not-mirrored, naming § 17's complement",
        unmirrored["mirrored"] is False,
        f"answered {unmirrored['mirrored']!r}",
    )
    check(
        "and is told apart from a facet that states nothing at all",
        mirrors(empty, "a-mirrored-command")["mirrored"] is None,
        "an empty facet answered the same value as a command nothing mirrors, "
        "so a project that said nothing about its host reads as one that "
        "decided this command is not run there",
    )

    print("\na check whose change trigger states what it watches")
    watching: config.Value = [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
                               "triggers": [{"trigger": "pull_request -> *", "paths": ["a.py"],
                                             "imports": ["near.py"]},
                                            "push -> main", "push -> release/*"]}]
    for mode, far in (("radius", OUT_OF_SCOPE), ("none", REACHED)):
        selecting = _a_configuration(watching, selection={"mode": mode, "watched_by_all": ["all"]})
        answered = {path: covers(selecting, "a-mirrored-command", CHANGE_EVENT, "main", "opened",
                                 [path])["verdict"] for path in ("a.py", "near.py", "all", "far.py")}
        check(f"a change is held to it under `{mode}`", answered == {
            "a.py": REACHED, "near.py": REACHED, "all": REACHED, "far.py": far}, repr(answered))
        for ref in ("main", "release/1.0"):
            verdict = covers(selecting, "a-mirrored-command", PUSH_EVENT, ref, None, ["far.py"])
            check(f"a push to `{ref}` starts it whatever changed, under `{mode}`",
                  verdict["verdict"] == REACHED, repr(verdict))
    steps: config.Value = [{"workflow": "A group", "triggers": ["pull_request -> *", "push -> main"],
                            "jobs": [{"job": "a", "step": name, "mirrors": f"the-{name}-command",
                                      "watches": {"paths": [f"{name}.py"]}}
                                     for name in ("first", "second")]}]
    selecting = _a_configuration(steps, selection={"mode": "radius", "watched_by_all": ["all"]})
    answered = {name: covers(selecting, f"the-{name}-command", CHANGE_EVENT, "main", "opened",
                             ["second.py"])["verdict"] for name in ("first", "second")}
    check("a check of a shared job answers for its own files and not for another check's",
          answered == {"first": OUT_OF_SCOPE, "second": REACHED}, repr(answered))
    check("the setting is read with whether it holds",
          _a_configuration(watching, selection={"mode": "radius", "watched_by_all": ["all"]}
                           ).selection()["holds"] is True
          and _a_configuration(watching).selection()["holds"] is False)

    print("\nan entry stating no triggers")
    # ⛔ The arm no configuration in this tree is in -- every example states a
    # trigger -- which is exactly why it is planted here: an adopter's first
    # entry is written before anybody tells them the key exists, and § 2 permits
    # the absence, so this is the shape a consumer meets first on their tree.
    silent = _a_configuration(
        [{"workflow": "A workflow", "mirrors": "a-mirrored-command"}]
    )
    check(
        "is mirrored, the facet having stated the run",
        mirrors(silent, "a-mirrored-command")["mirrored"] is True,
        "an entry with no trigger stopped mirroring the command it mirrors",
    )
    silent_answer = covers(silent, "a-mirrored-command", A_PULL_REQUEST, "main")
    check(
        f"and is {NO_ANSWER} about a change, never coverage",
        silent_answer["verdict"] == NO_ANSWER,
        f"answered {silent_answer['verdict']!r} -- {silent_answer['because']}",
    )

    print("\na part a mirrored command states")
    # ⛔ § 2's `parts`, read here as the guard reads it: a part the run answers
    # for that this consumer called unmirrored would send a role to run locally
    # what the guard then refuses.
    parted = _a_configuration([{
        "workflow": "A workflow", "mirrors": "a-task-runner every-task",
        "parts": ["a-task-runner one-task"], "triggers": "pull_request -> *",
    }])
    check(
        "a stated part is mirrored by the run its command is",
        mirrors(parted, "a-task-runner one-task")["mirrored"] is True,
        "a part the facet states read as a command nothing mirrors",
    )
    check(
        "and reaches a change that run reaches",
        covers(parted, "a-task-runner one-task", A_PULL_REQUEST, "main")["verdict"] == REACHED,
        "a part the facet states was not answered as its command's run",
    )
    check(
        "while a part the list does not state is mirrored by nothing",
        mirrors(parted, "a-task-runner a-third-task")["mirrored"] is False,
        "a part outside the list read as mirrored",
    )

    print("\nwhat a trigger's event and ref reach")
    for label, event, ref, expected in (
        ("a pull request against any ref", A_PULL_REQUEST, "main", REACHED),
        # ⛔ `*` is any ref and not *any ref without a separator in it*. Read as
        # an ordinary glob it stops at the separator, so every project whose
        # branches are named with one would read as out of scope — and `*` is
        # the pattern every entry in this repository is written with.
        ("a pull request whose ref carries a separator", A_PULL_REQUEST,
         "release/1.0", REACHED),
        ("a push to the branch the entry names", A_PUSH, "main", REACHED),
        ("a push to a branch it does not name", A_PUSH, "a-topic", OUT_OF_SCOPE),
        # ⛔ Out of scope and never unreadable: § 2 states the event vocabulary
        # is the host's, so an event this module has never seen is simply not a
        # trigger of this entry's — the facet holds no name against it.
        ("an event no trigger of the entry names",
         "an-event-this-module-has-never-heard-of", "main", OUT_OF_SCOPE),
    ):
        said = covers(one, "a-mirrored-command", event, ref)["verdict"]
        check(f"{label} is {expected}", said == expected, f"answered {said!r}")

    print("\nwhat a type clause reaches")
    typed = _a_configuration(TYPED)
    for label, kind, expected in (
        ("a type the clause states", "opened", REACHED),
        ("a type stated second, the clause being a set", "ready_for_review",
         REACHED),
        ("a type the clause does not state", "closed", OUT_OF_SCOPE),
        # ⛔ Fail-closed, as § 17's arm requires: a clause the change cannot be
        # matched against is unestablished, which reads as *run it here*.
        ("a change whose event type was not stated", None, NO_ANSWER),
    ):
        got = covers(typed, "a-mirrored-command", A_PULL_REQUEST, "main", kind)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")
    check(
        "a trigger stating no clause is not filtered by the change's type",
        covers(one, "a-mirrored-command", A_PULL_REQUEST, "main",
               "a-type-nothing-names")["verdict"] == REACHED,
        "an omitted clause was read as a filter, which § 2 forbids: it means "
        "the workflow's event block states no `types:` key",
    )

    print("\nwhat a path filter reaches")
    filtered = _a_configuration(FILTERED)
    for label, paths, expected in (
        ("a path the filter admits", ["a-tree/a-file"], REACHED),
        ("a path a directory deeper", ["a-tree/below/a-file"], REACHED),
        ("a path outside it", ["another-tree/a-file"], OUT_OF_SCOPE),
        ("a change whose paths were not stated", [], NO_ANSWER),
    ):
        got = covers(filtered, "a-mirrored-command", A_PULL_REQUEST, "main",
                     None, paths)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")

    print("\nwhich workflows reach a change, across every record")
    # Three workflows: one reached, one filtered out by path, and one whose
    # trigger filters on a type the change did not state.
    three_workflows = _a_configuration([
        *FILTERED,
        {"workflow": "Another workflow", "mirrors": "another-mirrored-command",
         "triggers": "pull_request -> *", "paths": ["another-tree/**"]},
        {"workflow": "A typed workflow", "mirrors": "a-third-mirrored-command",
         "triggers": "pull_request(opened) -> *"},
    ])
    reach_three = reaching(three_workflows, A_PULL_REQUEST, "main", None, ["a-tree/a-file"])
    check(
        "a workflow whose filters admit the change is reached",
        reach_three["reached"] == ["A workflow"],
        f"reached {reach_three['reached']!r}",
    )
    named_elsewhere = {
        config.as_text(config.as_block(entry)["workflow"]): config.as_block(entry)["answer"]
        for entry in config.as_list(reach_three["not_reached"])
    }
    check(
        "a workflow a path filter excludes is named out of scope, never reached",
        named_elsewhere.get("Another workflow") == OUT_OF_SCOPE,
        f"named {named_elsewhere!r}",
    )
    check(
        "a workflow nothing could place is named with its answer, never reached",
        named_elsewhere.get("A typed workflow") == NO_ANSWER,
        f"named {named_elsewhere!r}",
    )
    # ⛔ `reaches`, the already-run guard's question of a change not on the host
    # yet (§ 18): asked over every type the next push may produce, and reached
    # only where all of them reach it.
    by_workflow = {config.as_text(r["workflow"]): r for r in three_workflows.mirrors()}
    next_types = ("opened", "synchronize")
    for label, workflow, asked_types, expected in (
        ("a workflow with no type clause is reached over both types",
         "A workflow", next_types, REACHED),
        ("a workflow firing on one type of the two is unestablished, never reached",
         "A typed workflow", next_types, NO_ANSWER),
        ("and reached where that type is the only one asked",
         "A typed workflow", ("opened",), REACHED),
        ("a workflow a path filter excludes is out of scope over both types",
         "Another workflow", next_types, OUT_OF_SCOPE),
        ("and asking no type at all is no answer",
         "A workflow", (), NO_ANSWER),
    ):
        reach = reaches(by_workflow[workflow], A_PULL_REQUEST, "main", asked_types,
                        ["a-tree/a-file"])
        check(label, reach["answer"] == expected, f"answered {reach!r}")
    # ⛔ § 2's ranking per workflow: a job that filters the change out does not
    # unmake a sibling job's run that reaches it.
    reach_jobs = reaching(_a_configuration(FOUR_JOBS), A_PULL_REQUEST, "main", None,
                          ["a-tree/two/a-file"])
    check(
        "a workflow one job of which reaches the change is reached",
        reach_jobs["reached"] == ["A workflow"] and not reach_jobs["not_reached"],
        f"answered {reach_jobs!r}",
    )

    # ⛔ `**/` carries its separator and the host reads it as *zero or more
    # directories*, so a root-level path is inside it. ⚠️ Measured by review as
    # the one translation defect that answers green for a run the host makes:
    # read as requiring a separator, `**/*.md` matched nothing at the root.
    # ⛔ Asserted in **both** senses, because the same translation answers
    # opposite ways under each and only the pair holds the glob rather than one
    # sense's arm.
    either_sense: tuple[tuple[str, config.Value, list[str], str], ...] = (
        ("a root-level path inside a `**/` filter",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> *", "paths": ["**/*.md"]}],
         ["a-file.md"], REACHED),
        ("a path a directory deep inside the same filter",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> *", "paths": ["**/*.md"]}],
         ["a-tree/a-file.md"], REACHED),
        ("a root-level path a `**/` filter excludes",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> *",
           "paths": {config.EXCLUDING: ["**/*.md"]}}],
         ["a-file.md"], OUT_OF_SCOPE),
        ("a path outside a `**/` filter in either sense",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> *", "paths": ["**/*.md"]}],
         ["a-file.txt"], OUT_OF_SCOPE),
    )
    for label, checks, paths, expected in either_sense:
        got = covers(_a_configuration(checks), "a-mirrored-command",
                     A_PULL_REQUEST, "main", None, paths)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")

    print("\nwhat the other sense of a filter reaches")
    excluding = _a_configuration(EXCLUDING_FILTER)
    for label, paths, expected in (
        ("a path the list does not name", ["another-tree/a-file"], REACHED),
        # ⛔ The asymmetry § 2 states, and the one case that decides whether this
        # sense was read as the other's mirror image: a change is out of scope
        # only where **every** path it touches is excluded.
        ("a change whose every path the list excludes", ["a-tree/a-file"],
         OUT_OF_SCOPE),
        ("a change whose every path it excludes, two of them",
         ["a-tree/a-file", "a-tree/below/another"], OUT_OF_SCOPE),
        ("a change with one excluded path and one outside the list",
         ["a-tree/a-file", "another-tree/a-file"], REACHED),
        ("a change whose paths were not stated", [], NO_ANSWER),
    ):
        got = covers(excluding, "a-mirrored-command", A_PULL_REQUEST, "main",
                     None, paths)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")
    check(
        "and the reason names the sense the filter is in",
        "excludes" in config.as_text(covers(excluding, "a-mirrored-command", A_PULL_REQUEST,
                                            "main", None, ["a-tree/a-file"])["because"]),
        "the reason reads as a watching filter admitting no path, which is a "
        "sentence about the other sense",
    )
    # ⛔ The sense is the reader's to normalise and this module's only to read:
    # asserted by handing the same globs over in each sense and watching one
    # change get opposite answers. A module that had read the shape itself, or
    # ignored it, would answer the same way twice.
    watching = covers(_a_configuration(FILTERED), "a-mirrored-command",
                      A_PULL_REQUEST, "main", None, ["a-tree/a-file"])
    check(
        "one change, two senses of one glob list, opposite answers",
        watching["verdict"] == REACHED
        and covers(excluding, "a-mirrored-command", A_PULL_REQUEST, "main",
                   None, ["a-tree/a-file"])["verdict"] == OUT_OF_SCOPE,
        "the same path list answered the same way in both senses, so the sense "
        "reached no reading at all",
    )
    unreadable = _a_configuration([{
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "triggers": "pull_request -> *",
        "paths": {config.EXCLUDING: ["a-tree/[0-9]*"]},
    }])
    got = covers(unreadable, "a-mirrored-command", A_PULL_REQUEST, "main", None,
                 ["a-tree/a-file"])
    check(
        f"a glob this module cannot read is {UNREADABLE} in either sense",
        got["verdict"] == UNREADABLE,
        f"answered {got['verdict']!r} -- {got['because']}",
    )

    print("\nthe two levels a filter sits at, neither inherited")
    jobs = _a_configuration(FOUR_JOBS)
    for label, command, paths, expected in (
        ("a path within both levels", "a-mirrored-command",
         ["a-tree/one/a-file"], REACHED),
        ("a path within the workflow's filter and outside the job's",
         "a-mirrored-command", ["a-tree/two/a-file"], OUT_OF_SCOPE),
        ("a job stating no filter is bounded by the workflow's alone",
         "another-mirrored-command", ["a-tree/two/a-file"], REACHED),
    ):
        got = covers(jobs, command, A_PULL_REQUEST, "main", None, paths)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")
    check(
        "a job's own id is what the answer names",
        config.as_blocks(covers(jobs, "a-mirrored-command", A_PULL_REQUEST, "main", None,
                                ["a-tree/one/a-file"])["per_run"])[0]["job"] == "a-job",
        "the answer did not name the job that mirrors the command",
    )
    # ⛔ The levels need not agree on the sense (§ 2), and the conjunction is
    # unchanged by which sense either is in: the workflow watches a tree and the
    # job excludes a subtree of it, so a change inside that subtree is out of
    # scope on the job's filter alone.
    mixed = _a_configuration(EACH_SENSE)
    for label, paths, expected, says in (
        ("a path the workflow watches and the job excludes",
         ["a-tree/one/a-file"], OUT_OF_SCOPE, "every path this change touches"),
        ("a path the workflow watches and the job does not exclude",
         ["a-tree/two/a-file"], REACHED, None),
        ("a path outside the workflow's own filter", ["another-tree/a-file"],
         OUT_OF_SCOPE, "admits no path"),
    ):
        got = covers(mixed, "a-mirrored-command", A_PULL_REQUEST, "main", None,
                     paths)
        check(f"{label} is {expected}", got["verdict"] == expected,
              f"answered {got['verdict']!r} -- {got['because']}")
        # ⛔ The sense in the reason, read at **each** level rather than at the
        # workflow's alone. ⚠️ Measured by review: the one-level fixture above
        # asserts this only where `level` is the workflow, so taking the sense
        # from the wrong level passed — and these two levels are in opposite
        # senses, which is the only shape that tells the two reads apart.
        if says is not None:
            check(
                f"and its reason names the sense that level's filter is in",
                says in config.as_text(got["because"]),
                f"said {got['because']!r}, which describes the other sense -- "
                "the level that excluded this change and the level the sense "
                "was read from are not the same one",
            )

    print("\na pattern no consumer can parse")
    unparseable: tuple[tuple[str, config.Value], ...] = (
        ("a trigger written with no arrow",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request"}]),
        ("a filter negating a glob",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> *", "paths": ["!a-tree/**"]}]),
        # The same refusal one key over, which the filter plant above does not
        # reach: a trigger whose event parses and whose ref pattern does not.
        ("a trigger whose ref pattern is no glob this module reads",
         [{"workflow": "A workflow", "mirrors": "a-mirrored-command",
           "triggers": "pull_request -> release/[0-9]*"}]),
    )
    for label, entry in unparseable:
        got = covers(_a_configuration(entry), "a-mirrored-command",
                     A_PULL_REQUEST, "main", None, ["a-tree/a-file"])
        check(f"{label} is {UNREADABLE}", got["verdict"] == UNREADABLE,
              f"answered {got['verdict']!r} -- {got['because']}")

    print("\none entry whose own trigger list has more than one member")
    # ⛔ The finding this review reproduced: the same two triggers answered
    # `reached` across two entries and `unreadable` written as one entry's list,
    # so the module answered two ways about one configuration. Both shapes are
    # planted here, and the pair is the assertion rather than either alone.
    inside = _a_configuration([{
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "triggers": ["pull_request -> *", "pull_request -> release/[0-9]*"],
    }])
    across = _a_configuration([
        {"workflow": "A workflow", "mirrors": "a-mirrored-command",
         "triggers": "pull_request -> *"},
        {"workflow": "Another workflow", "mirrors": "a-mirrored-command",
         "triggers": "pull_request -> release/[0-9]*"},
    ])
    answers = [
        covers(where, "a-mirrored-command", A_PULL_REQUEST, "main")["verdict"]
        for where in (inside, across)
    ]
    check(
        f"a trigger that fires beside one that cannot be read is {REACHED}",
        answers[0] == REACHED,
        f"answered {answers[0]!r}, so a sibling pattern nobody can parse unmade "
        "a run that fires",
    )
    check(
        "and the list and the two entries answer the same way",
        answers[0] == answers[1],
        f"answered {answers[0]!r} as one entry's list and {answers[1]!r} across "
        "two entries, which is two answers about one configuration",
    )
    typed_beside = _a_configuration([{
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "triggers": ["pull_request -> *", "pull_request(edited) -> *"],
    }])
    got = covers(typed_beside, "a-mirrored-command", A_PULL_REQUEST, "main")
    check(
        f"a trigger with no clause beside a typed one is {REACHED}",
        got["verdict"] == REACHED,
        f"answered {got['verdict']!r} -- {got['because']}",
    )

    print("\na command two entries mirror")
    both = _a_configuration([
        {"workflow": "A workflow", "mirrors": "a-mirrored-command",
         "triggers": "pull_request -> a-release-branch"},
        {"workflow": "Another workflow", "mirrors": "a-mirrored-command",
         "triggers": "pull_request -> *"},
    ])
    got = covers(both, "a-mirrored-command", A_PULL_REQUEST, "main")
    check(
        f"is {REACHED} where either entry reaches the change",
        got["verdict"] == REACHED,
        f"answered {got['verdict']!r} on the strength of the entry written first",
    )
    check(
        "and both entries are reported, not only the one that decided it",
        len(config.as_list(got["per_run"])) == 2,
        "the answer named fewer runs than the facet states for this command",
    )

    print("\none command name in two command roots")
    rooted = _a_configuration(ONE_NAME_TWO_ROOTS, TWO_ROOTS)
    names = list(TWO_ROOTS)
    # ⛔ The discrimination is the assertion. Keyed on the command text alone,
    # the second entry is unreachable and both of these answers come back as the
    # first entry's -- which is the defect § 1 names: one command name is a
    # verdict in one package root and work in the other.
    rooted_answers = [mirrors(rooted, "a-mirrored-command", name) for name in names]
    check(
        "each root gets its own answer about the same command text",
        all(a["mirrored"] for a in rooted_answers)
        and len({tuple(config.as_texts(a["mirrored_by"])) for a in rooted_answers}) == 2,
        f"answered {[a['mirrored_by'] for a in rooted_answers]!r}",
    )
    check(
        "and each answer names the root it was asked about",
        [a[config.COMMAND_ROOT_REF] for a in rooted_answers] == names,
        f"answered {[a[config.COMMAND_ROOT_REF] for a in rooted_answers]!r}",
    )
    # ⚠️ And the two roots' runs are reached by different changes, which is what
    # makes the discrimination worth having: a change on the integration branch
    # is covered in one root and has no answer in the other.
    verdicts = [
        covers(rooted, "a-mirrored-command", A_PULL_REQUEST, "main", None, [], name)[
            "verdict"
        ]
        for name in names
    ]
    check(
        "so one root's run reaches a pull request and the other's does not",
        verdicts[0] == REACHED and len(set(verdicts)) == 2,
        f"answered {verdicts!r}",
    )
    # ⛔ The code root is a root like any other and not a wildcard: asked with no
    # root, this facet answers about the code root -- where neither entry runs.
    unrooted = mirrors(rooted, "a-mirrored-command")
    check(
        "while the same command asked with no root is not mirrored at the code root",
        unrooted["mirrored"] is False
        and "the code root" in config.as_text(unrooted["because"]),
        f"answered {unrooted!r}",
    )
    # ⛔ And the green side of the absence: a project stating no command roots
    # answers exactly as it did, which is the arm every assertion above this
    # section already runs against and this one states.
    plain = mirrors(_a_configuration(ONE_ENTRY), "a-mirrored-command")
    check(
        "a project declaring no command roots answers about the command alone",
        plain["mirrored"] is True
        and plain[config.COMMAND_ROOT_REF] is None,
        f"answered {plain!r}",
    )
    check(
        "and the facet reading renders each command root rather than naming it",
        set(config.as_block(facet(rooted)[config.COMMAND_ROOTS])) == set(names)
        and all(
            "runs_at" in config.as_block(each)
            for each in config.as_block(facet(rooted)[config.COMMAND_ROOTS]).values()
        ),
        f"reported {facet(rooted)[config.COMMAND_ROOTS]!r}",
    )

    # ⛔ The same facts written as § 1's collection of one root, read through
    # the project's own object. The block is inside the entry there, and a
    # project-level read refused it -- so every consumer handed the project
    # rather than a root stopped on a configuration the reader accepted.
    one_root = _a_configuration(ONE_NAME_TWO_ROOTS, TWO_ROOTS, one_root=True)
    answered = {}
    for name in names:
        try:
            answered[name] = mirrors(one_root, "a-mirrored-command", name)["mirrored"]
        except config.ConfigError as error:
            answered[name] = f"refused: {error}"
    check(
        "a collection of one root answers through its command roots from the project",
        all(answer is True for answer in answered.values()),
        f"answered {answered!r}",
    )
    rendered: set[str] | str
    try:
        rendered = set(config.as_block(facet(one_root)[config.COMMAND_ROOTS]))
    except config.ConfigError as error:
        rendered = f"refused: {error}"
    check(
        "and the facet reading renders that root's command roots",
        rendered == set(names),
        f"reported {rendered!r}",
    )

    # ⛔ Both of the options the top-level parser and every subcommand carry, in
    # both positions. ⚠️ Found by review and reproduced: with the repeat
    # defaulting rather than suppressing, a value given **before** the
    # subcommand was overwritten by the repeat's own absence -- so `--root` was
    # accepted and dropped, and `--skills-root` had been dropped the same way
    # since before this facet existed, invisibly, both defaults being `.`.
    print("\neither position of the two options every subcommand repeats")
    for position, argv in (
        ("before the subcommand",
         ["--skills-root", "a-root-no-project-is-at", "mirrors", "--command", "x"]),
        ("after it",
         ["mirrors", "--command", "x", "--skills-root", "a-root-no-project-is-at"]),
    ):
        printed = io.StringIO()
        with contextlib.redirect_stderr(printed):
            code = main(argv)
        check(
            f"a skills root given {position} is the one resolved",
            code == 2 and "a-root-no-project-is-at" in printed.getvalue(),
            f"exited {code} saying {printed.getvalue()[:120]!r}",
        )

    print("\nthis project's own facet loads and answers")
    # ⚠️ The reader beside this file and never whichever one is first on the
    # path: a run from a worktree that imported the primary checkout's reader
    # would answer about a tree nobody is editing, and print a convincing
    # verdict doing it.
    check(
        "the reader this module read the facet through is the one beside it",
        os.path.dirname(os.path.abspath(config.__file__))
        == os.path.dirname(os.path.abspath(__file__)),
        f"imported {config.__file__}, which is not in this tree",
    )
    try:
        here = config.load(config.REPO_ROOT)
    except (ConfigError, OSError) as exc:
        here = None
        check("this repository's configuration loads", False, str(exc))
    if here is not None:
        check(
            "every entry of it states a command and a trigger this module reads",
            all(
                r["triggers"] is not None
                and all(config.parse_trigger(p) for p in (
                    config.as_texts(r["triggers"]) if isinstance(r["triggers"], list)
                    else [config.as_text(r["triggers"])]
                ))
                for r in here.mirrors()
            ),
            "an entry of this repository's own facet is one this module cannot "
            "answer about, which is the state every consumer would report no "
            "answer from",
        )

    print()
    if failures:
        print(f"{len(failures)} check(s) failed:")
        for label in failures:
            print(f"  - {label}")
        return 1
    print("every check passed.")
    return 0


# --- the command line ------------------------------------------------------


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument -- each
    subcommand's own only where that subcommand was named."""

    skills_root: str
    root: str | None
    self_test: bool
    what: str | None
    command: str
    command_root: str | None
    event: str
    ref: str
    kind: str | None
    path: list[str]
    steps: int
    passed: str
    superseded_by: str | None
    stopped: bool
    workflow: str
    since: str | None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="What the host's own runs answer about a command and a change.",
    )
    parser.add_argument("--skills-root", default=".")
    # ⛔ § 1's code root, named on every reading rather than on one: this facet
    # is read per code root where a project's code is several repositories, so a
    # project-level read of it has no answer -- and § 1's command roots, which
    # every reading below also asks about, are that same root's.
    code_root_help = (
        "the named code root to read the facet from, where § 1's collection "
        "carries several. Omitted on such a project, every reading is a stop "
        "naming the roots rather than an answer about the first of them"
    )
    parser.add_argument("--root", help=code_root_help)
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="what")

    # ⛔ The root is a named argument on both readings and not a positional
    # convenience: § 1 makes the question *a command in a root*, and a caller
    # that omitted it would be asking about the code root while believing it had
    # asked about the command.
    root_help = (
        "which of § 1's command roots the command runs in. Omitted, the question "
        "is about the code root -- which is every project whose commands run "
        "there, and is never *any root*"
    )

    # The two options the top-level parser also carries, repeated so that either
    # position works. The value given before the subcommand is what survives a
    # subcommand that does not repeat it, and the suppressed default is what
    # stops the repeat from overwriting it with its own absence.
    def also_rooted(which: argparse.ArgumentParser) -> None:
        which.add_argument("--skills-root", default=argparse.SUPPRESS)
        which.add_argument("--root", default=argparse.SUPPRESS, help=code_root_help)

    named = sub.add_parser("mirrors", help="where the host's runs mirror a command")
    named.add_argument("--command", required=True)
    named.add_argument("--command-root", dest="command_root", help=root_help)
    also_rooted(named)

    reach = sub.add_parser("covers", help="which answer a change gets about a command")
    reach.add_argument("--command", required=True)
    reach.add_argument("--command-root", dest="command_root", help=root_help)
    # ⛔ No `choices` here: § 2 states the event vocabulary is the host's, so a
    # closed set in this parser would refuse a change whose event the host
    # really sends and the facet really names.
    reach.add_argument("--event", required=True,
                       help="the event that produced this change, as the host "
                            "and the facet both name it")
    reach.add_argument(
        "--ref", required=True,
        help="the ref this change is against -- its base branch under a pull "
             "request, and the branch pushed to under a push",
    )
    reach.add_argument(
        "--type", dest="kind",
        help="the type of that event, where the host sends one. Omitted, an "
             "entry that filters on types answers no answer rather than covered",
    )
    no_paths: list[str] = []
    reach.add_argument("--path", action="append", default=no_paths,
                       help="a path this change touches; repeatable")
    also_rooted(reach)

    # ⛔ Both facts are required, and that is § 2's rule rather than this
    # parser's convenience: a precondition the caller could not answer is
    # reported as unanswered, never handed here to come back as a reading.
    concluded = sub.add_parser(
        "conclusion", help="which of § 2's five readings a reached run concluded in"
    )
    concluded.add_argument(
        "--steps", required=True, type=int,
        help="how many steps the run's jobs executed. Zero is a run that never "
             "started, which § 2 reads as no answer rather than as a failing check",
    )
    # ⛔ Two values and not the host's own conclusion word: § 2 keeps the host's
    # vocabulary out of this module, and the same `cancelled` arrives on several of
    # the five readings anyway.
    concluded.add_argument(
        "--passed", required=True, choices=("yes", "no"),
        help="whether the host calls this run a pass, read from the host and "
             "never from its conclusion string here",
    )
    concluded.add_argument(
        "--superseded-by", dest="superseded_by",
        help="the id of the run that retired this one, where a newer run for the "
             "same group did. Given, it outranks every other reading",
    )
    concluded.add_argument(
        "--stopped", action="store_true",
        help="somebody cancelled the run after a step of it had started, and no step had "
             "failed. A run over its own time limit is not one",
    )

    picked = sub.add_parser(
        "selected", help="the checks of a shared job this event runs, as `checks=<a JSON list>`")
    picked.add_argument("--workflow", required=True)
    picked.add_argument("--event", required=True)
    picked.add_argument("--ref", required=True,
                        help="the change's base branch, or the branch pushed to")
    picked.add_argument("--since", help="the commit the change is read from, up to the one "
                                        "checked out")
    also_rooted(picked)

    where = sub.add_parser("runner", help="where this project's jobs run")
    also_rooted(where)

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    # ⛔ Answered before the configuration is read, the three facts being the
    # caller's and no project's: a reading that needed a loadable configuration
    # would be unavailable in the one place it is most needed, which is a role
    # standing in a tree whose configuration is what the change is editing.
    if args.what == "conclusion":
        # ⛔ Named on stderr and exited non-zero, never printed as a reading: an
        # input this function refuses is the caller's question being malformed,
        # and a sixth value on the way out would be a reading § 2 does not have.
        try:
            answered = conclusion(
                args.steps, args.passed == "yes", args.superseded_by, args.stopped
            )
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 2
        print(json.dumps(answered, indent=2, ensure_ascii=False))
        return 0
    # ⛔ The load and every reading below are inside one handler, and the reading
    # is why: § 1's collection states `checks` per code root and § 1's command
    # roots per code root too, so a project-level read of either is a stop with
    # the roots named -- which reached the caller as a traceback while only the
    # load was handled. ⚠️ Exit 2 and the refusal on stderr, as the load's own
    # failure already is: a reading this module cannot give is never printed as
    # one of § 2's four answers.
    try:
        configuration = config.load(args.skills_root)
        if args.root:
            configuration = configuration.root(args.root)
        if args.what == "mirrors":
            answer = mirrors(configuration, args.command, args.command_root)
        elif args.what == "covers":
            answer = covers(
                configuration, args.command, args.event, args.ref, args.kind,
                args.path, args.command_root,
            )
        elif args.what == "selected":
            names = selected(configuration, args.workflow, args.event, args.ref,
                             _touched_since(args.since) if args.since else [])
            print(f"checks={json.dumps(names, ensure_ascii=False)}")
            return 0
        elif args.what == "runner":
            answer = runner(configuration)
        else:
            answer = facet(configuration)
    except (ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    # ⚠️ Not escaped: every `because` cites a section by its sign, and a report
    # that printed the escape would send a reader looking for a section number
    # the surface does not have.
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
