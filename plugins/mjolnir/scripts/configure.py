#!/usr/bin/env python3
"""The questions a project is asked, derived from the surface rather than listed.

A project adopts this toolkit by writing one file. Hand-writing it is how a board
id, a status word or a label prefix gets mistyped into something that fails much
later and somewhere else, so this module is the step that **asks** instead: it
interrogates what can be interrogated, puts a question for everything else, and
writes `.claude/mjolnir.yaml` from the answers.

⛔ **The question set is the surface's own key inventory, read at run time.** It
is not an enumeration in this module and never becomes one: `config.surface_facts`
already parses every fenced block of `../config/schema.md`, and what this module
adds is one fact per key -- whether that key is **detected**, **asked**, or
deliberately **not asked** with the reason stated. A facet the surface states and
this module places in none of the three is a **bug in this module**, and the
suite below is what says so.

⛔ **The install is a different step and this one asks nothing of it.** That split
is § What the toolkit installs into a project's own, and the reason is here: the
question set grows with the surface, and an artifact that had to wait for it would
wait on every facet added after it.

What this module owns, which none of its callers should perform again:

  * **The question set**, in the surface's own section order, each question
    carrying its key, its menu where the surface states a closed set, its
    requiredness and the condition that turns it on -- every one of those read
    off the surface rather than written here.
  * **The interrogation**, which writes nothing anywhere: the code host from git
    and the host's own client, and the tracker through the port's own vocabulary
    read. ⛔ **An interrogation that could not answer is reported as
    unestablished and the key is asked**, never filled with a guess.
  * **The write**, which is an **edit** of an existing file and a render only of
    one that is not there. A round trip through a parser takes out a project's
    own comments and its line terminator with nothing reporting the loss, so a
    configured project's file is edited key by key and read back twice -- once
    that it still loads, and once that it carries the change.
  * **The routing**, so that a value a repository may not hold reaches § 28's
    own file and never the tracked one.
  * **The proposal**, which is what a person is shown first: a whole
    configuration built from what was read, what the best-matching configured
    project beside this one states, and the surface's own defaults, every value
    saying which. ⛔ **Held to the reader before anything is asked**, so a
    question is never put whose answer the write would refuse, and what is left
    to ask is counted in decisions rather than in keys.

  * **The preparation**, once the file is written: the labels the configuration
    names and the tracker lacks, the ignore entries for the paths it says stay
    untracked, and every facet check red on the tree, each reported with its
    cause and a proposed fix. ⛔ Computed whole and applied on one confirmation.

⛔ **The questions write nothing to the tracker or to the code host.** What the
preparation changes, it changes after the person has seen the whole set.

⚠️ **What it does not decide is an answer.** Where a value is neither detected nor
derivable, the question is put and this module waits: the carrier that invokes it
asks the person, hands the answers back, and nothing here picks a default for a
key the surface does not mark one for. A proposed value is not a decision
either: it is shown with where it came from, and it is written only once a
person hands the proposal back.

Usage:
    configure.py [--skills-root DIR]          whether this project is configured, what
                                          the interrogation sees, and how many
                                          questions stand
    configure.py propose [--answers FILE] [--search-root DIR] [--sibling NAME]
                         [--out FILE]     a whole configuration, every value
                                          saying where it came from, and the
                                          decisions left to ask
    configure.py questions [--answers FILE]   every question, in the surface's order
    configure.py interrogate [--code-root DIR]
                                          what the host and the tracker answer,
                                          and what could not be established
    configure.py write --answers FILE [--dry-run]
                                          the configuration, and § 28's own file
                                          where the answers carry a private value
    configure.py prepare --dry-run            what the written configuration needs
                                          outside its file -- labels, ignore
                                          entries, red facet checks
    configure.py prepare --plan FILE          that plan applied, where FILE is the
                                          dry run's output the person confirmed
    configure.py unmark                       take this module's own head marker out
    configure.py measure-always-loaded        the always-loaded total the tree holds,
                                          the `CLAUDE.md` files above it, and the
                                          block proposed at that total (§ 38)
    configure.py session-start            the plugins and servers a session here
                                          starts with that no stored transcript
                                          shows called, and what switches each off
    configure.py session-start --switch-off ID [--switch-off ID]
                                          exactly these, in the person's own
                                          local harness settings, after their yes
    configure.py --self-test                  assert every answer against planted
                                          trees, then report this project's own

Exit status: 0 the answer was produced, 1 the write cannot be made and names why,
2 the surface or the configuration could not be read, 3 questions stand unanswered.
⚠️ The last is § 11's rule at a command line -- a write refused for want of an
answer is not the same thing as a write that would have been wrong.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import fnmatch
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from typing import Callable, Iterator, Sequence, TypedDict, TypeVar

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface
from config import Block, ConfigError, Facts, Value  # noqa: E402

# ⛔ Imported for two things and neither is a rule: the one seam a tracker is
# reached through, and the words a vocabulary read answers with. Those words are
# the port's because every adapter answers in them, and a second spelling here
# would have this module reading an unestablished vocabulary as one it had read.
import port as tracker_port  # noqa: E402

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - environment, not logic
    sys.exit(
        "configure.py needs PyYAML to read an answers file and render a configuration.\n"
        "Install it with: python3 -m pip install pyyaml"
    )


def _loaded(text: str) -> Value:
    """One YAML document as a `Value`, a parser error left to propagate as PyYAML raises it.

    A document holding what no configuration carries -- a `!!binary`, a `!!set` -- is the
    reader's refusal, raised as the reader raises it, so a verb reports it the way it reports
    every other refusal rather than ending in a traceback.
    """
    loaded: object = yaml.safe_load(text)
    try:
        return config.as_value(loaded)
    except ValueError as error:
        raise ConfigError("the YAML", f"holds a value no configuration carries -- {error}") from None


def _dumped(value: Value) -> str:
    """One value written as YAML the way this module renders a configuration: in the order
    given, unicode kept, and never folded."""
    written: str = yaml.safe_dump(value, sort_keys=False, allow_unicode=True, width=10 ** 6)
    return written


# The exit status reserved for questions still standing, named for the reason
# `release.py` names its own: a caller comparing against a literal is comparing
# against a number, and the number is the least readable part of the contract.
UNANSWERED = 3

# --- the head marker -------------------------------------------------------
#
# ⛔ Nothing in it moves between runs -- no date, no version, no commit. A head
# line that moved every run would be the record of a pass § An artifact states
# what is true now forbids, and it would make every run a change.
#
# ⚠️ **And it says that edits are kept, which is the opposite of what the
# install's own marker says.** The two files are not the same kind of thing: an
# installed artifact is the toolkit's and is overwritten, while this one is the
# project's own and is edited key by key. A marker copied from the install would
# tell a reader their comments were about to be destroyed.

MARKER = "mjolnir-setup"

HEAD = (
    f"# {MARKER}: this project's configuration, written by the setup role",
    "# edits here are kept -- a later run changes only the keys it is asked to",
)


def _marked(text: str) -> bool:
    """Whether this text carries the head marker, read at the head alone.

    ⛔ The first two lines and nowhere else. Read anywhere in the file, a
    configuration that merely *quotes* the marker in a comment would read as
    written by this module, and so would this module's own source.
    """
    return any(f"{MARKER}:" in line for line in text.splitlines()[:2])


# --- what a key's segment is, where the project chose it -------------------
#
# ⛔ Grammar, and the one thing here that cannot be derived. The surface shows a
# collection by showing entries of it, and an entry's key is a name the project
# chose: `roots.code.app` is one project's root and `type_branch_prefix.bug` is
# one project's item type. A coverage map keyed on those paths would be keyed on
# the surface's own examples, so every project with differently-named roots would
# fall outside it.
#
# ⚠️ Each is a *decision* rather than a shape a parser could find, which is why
# the reason sits beside it: nothing on the surface distinguishes a fixed key
# from an entry's name, and a rule that guessed would read `host.landing` as a
# collection the first time a project had two landings.

COLLECTIONS = {
    "roots.code":
        "each entry's key is that code root's own name, chosen by the project "
        "(§ 1), so the question is asked once per root rather than once per name",
    "roots.code.*.command_roots":
        "each entry's key is a command root's own name, chosen by the project "
        "(§ 1), and the question is asked per entry",
    "carriers":
        "each key is one of the loop's role keys, and § 7 states that `carriers` "
        "carries no statement of its own keys -- the two the surface shows are "
        "examples, so the question is asked once per role the project maps",
    "type_branch_prefix":
        "each key is one of this project's own item types (§ 4.1), so the "
        "question is asked once per value `work_item.type.values` states",
    "work_item.code_root.roots":
        "each key is the carrier's own value and each value a root's name "
        "(§ 4.7), so the question is asked once per pair",
    "test_tiers.tiers.establish":
        "each key is one of the suite's own needs (§ 31), which the suite chose "
        "from the surface's list, so the question is asked once per need it "
        "states rather than once per name the surface shows",
    "verify.identity":
        "each key is a deploy target's own name (§ 33), chosen by the project, "
        "so the question is asked once per target it judges on rather than once "
        "per name",
    "verify.browser":
        "each key is a deploy target's own name (§ 33) that `verify.identity` "
        "judges on, so the instrument is asked once per target rather than once "
        "per name",
    "tracker.relations":
        "each key is the project's own word for a relation that blocks nothing "
        "(§ 3), so the question is asked once per relation it links",
    "work_item.template.by_type":
        "each key is one of this project's own item types (§ 4.4), so a template "
        "is named once per type rather than once per name the surface shows",
    "work_item.type.statuses_by_type":
        "each key is one of this project's own item types (§ 4.2), so a workflow is "
        "stated once per type that runs one of its own",
    "billing.rates":
        "each key is a client an invocation names (§ 37), which the project "
        "chooses and the surface shows as an empty mapping",
    "deploy.inputs":
        "each key is one of the target's own typed inputs (§ 33), named by the "
        "workflow it dispatches rather than by the surface",
    "deploy.choices.warnings":
        "each key is one of that choice's own values (§ 33), so a warning is "
        "stated once per value the project offers",
}

# The two leaf names that are a facet's own absence record. ⛔ Covered by the
# facet's `carrier` question rather than asked for separately: the surface's rule
# is that an absence is a stated decision, so the reason and its trigger are part
# of answering `none` and a question of their own would let a project answer the
# carrier and leave the decision unwritten.
RECORD_LEAVES = ("absent_reason", "revisit_when")

# --- how a key is answered -------------------------------------------------

DETECTED, ASKED, NOT_ASKED = "detected", "asked", "not_asked"


class Answer:
    """How one key of the surface is answered, and the prose that says so.

    ⛔ Three kinds and no fourth. A key with no entry here is a key this module
    would silently leave out of a project's configuration, which is the one
    failure the coverage arm of the suite exists to catch.
    """

    __slots__ = ("how", "detail", "by")

    def __init__(self, how: str, detail: str, by: str | None = None):
        self.how = how
        self.detail = detail
        # What performs the detection, for a `detected` answer: the name of the
        # reading in `interrogate` below, so a report can say which reading
        # failed rather than only that something did.
        self.by = by

    def __repr__(self) -> str:  # pragma: no cover -- a failure message's shape
        return f"Answer({self.how!r}, {self.detail!r})"


def detect(reading: str, detail: str) -> Answer:
    return Answer(DETECTED, detail, by=reading)


def ask(question: str) -> Answer:
    return Answer(ASKED, question)


def laid_out(answer: Answer) -> str:
    """The question put for a key, the facts first and the ask last and alone (§ 8, a question
    laid out in lines). An asked key's text is the ask, then what bears on it; a detected key that
    could not be read is the fact that went unread, then the ask."""
    if answer.how != ASKED:
        return f"Not read here: {answer.detail}.\n\nWhat is it for this project?"
    ask_ends = answer.detail.find("?") + 1
    if not ask_ends:
        return answer.detail
    ask_said, rest = answer.detail[:ask_ends], answer.detail[ask_ends:].strip()
    return f"{rest}\n\n{ask_said}" if rest else ask_said


def skip(reason: str) -> Answer:
    return Answer(NOT_ASKED, reason)


# The readings the interrogation takes, named so that a `detected` answer can
# say which one answers it and a report can name the one that failed.
GIT_REMOTE, GIT_TREE, HOST_CLIENT, TRACKER_VOCABULARY = (
    "git_remote", "git_tree", "host_client", "tracker_vocabulary",
)

# ⛔ One entry per key the surface declares, keyed on the **normalized** path --
# a collection's entry name replaced by `*` per `COLLECTIONS` above. The
# questions are this module's own content; everything about them that the
# surface already states is read from it instead: the menu, the requiredness,
# the condition, the default, and whether the facet has a real absent case.
#
# ⚠️ Three properties of asking run through the whole table, and each is this
# module's rather than any facet's:
#
#   * **Ask rather than infer where a wrong guess is quiet.** A code root that is
#     its own repository, or one nested inside another, cannot be guessed and
#     fails having done something plausible first.
#   * **The writer question is the one a person must answer.** A tracker can be
#     asked what its statuses are; nothing in any tracker records who is allowed
#     to set one (§ 4.2).
#   * **A menu, never a free-text field, wherever the surface names a shared
#     vocabulary.** The menu is read off the surface's own alternation, so a
#     value added there reaches the question without this table changing.

# What every § 46 question says of a key marked `# unread`.
UNREAD_NOTE = (
    "⚠️ No role acts on any value but the default: another value is "
    "accepted, resolves to the default, and is reported as doing nothing (§ 46)."
)


ANSWERED_BY: dict[str, Answer] = {
    # --- § 1. Roots --------------------------------------------------------
    "roots.code.*.path": detect(
        GIT_TREE,
        "the path from the skills root to the work tree git reports, which is `.` "
        "for the ordinary project whose configuration sits at its own root",
    ),
    "roots.code.*.host": ask(
        "Does this root live in a repository of its own, under its own host and "
        "slug? ⛔ Asked and never inferred: a root that is its own repository "
        "under another owner reads exactly like a directory of this one.",
    ),
    "roots.code.*.branch_model": ask(
        "Does this root use a branch model of its own, rather than the project's?",
    ),
    "roots.code.*.code_root_runs_nothing": ask(
        "Is there nothing to run at the top of this root -- every command "
        "belonging to a package root inside it?",
    ),
    "roots.code.*.command_roots.*.path": ask(
        "Where does this command root sit, relative to its code root?",
    ),
    "roots.code.*.command_roots.*.invoke": ask(
        "What does a command have to be run through in this command root?",
    ),

    # --- § 2. Code host ----------------------------------------------------
    "host.kind": detect(
        GIT_REMOTE, "the scheme and domain of the remote git reports for this root",
    ),
    "host.repo": detect(
        GIT_REMOTE, "the owner and name in the remote's own path",
    ),
    "host.landing.method": ask(
        "How does a change land on the integration branch here?",
    ),
    "host.landing.delete_branch": ask(
        "Who deletes the branch once a change has landed?",
    ),
    "host.landing.approval_covers": ask(
        "Does a merge approval cover one commit only, or survive a push that leaves "
        "the change's content the same?",
    ),
    "host.landing.admin_override": ask(
        "May a merge here override what the host protects the integration branch "
        "with, once the change's own approval is recorded?",
    ),
    "host.landing.protected": ask(
        "Which branches besides the integration branch is a local merge into held "
        "to a change's recorded approval?",
    ),
    "host.landing.bases": ask(
        "Which branches besides the integration branch does a pull request land on — "
        "a grouping branch the integration branch reaches only at release?",
    ),
    "host.landing.unrecorded_merge": ask(
        "Where no recorded approval covers a merge, is it refused, or put to the "
        "person at the harness's own prompt?",
    ),
    "host.checks.workflow": detect(
        HOST_CLIENT,
        "the name each of the host's own workflow definitions states, read out of "
        "the definitions already in the tree",
    ),
    "host.checks.mirrors": ask(
        "Which command does this check run, such that running it here gives the "
        "same verdict the host's run gives? ⛔ Asked and not read out of the "
        "definition: nothing in this toolkit holds the facet to the command a "
        "workflow's steps run, so a value read out of one would be a reading no "
        "later check keeps true.",
    ),
    "host.checks.triggers": detect(
        HOST_CLIENT,
        "the events and branches each workflow definition states, read out of its "
        "own trigger block",
    ),
    "host.checks.command_root": ask(
        "Which command root does this check's mirrored command run in?",
    ),
    "host.checks.parts": ask(
        "Which commands does this check's mirrored command run, each of which its run "
        "also answers for when run on its own?",
    ),
    "host.checks.not_locally": ask(
        "Can this check not be run on a session's own machine, and why? Leave it out where it "
        "can. A check that reads the open change, or needs a service or a credential only the "
        "host holds, is one that cannot: it is then named as not run, with this reason, and the "
        "host's run answers it.",
    ),
    "host.checks.paths.excluding": ask(
        "Which paths under this check's own does it not run for?",
    ),
    "host.checks.jobs.mirrors": ask(
        "And which command does this job of the workflow run? ⛔ Asked for the "
        "reason the entry's own `mirrors` is: nothing here holds the facet to the "
        "command a definition's steps run, so a value read out of one would be a "
        "reading no later check keeps true.",
    ),
    "host.checks.jobs.job": detect(
        HOST_CLIENT,
        "each job's own id, read out of the same definition",
    ),
    "host.checks.jobs.command_root": ask(
        "Which command root does this job's mirrored command run in?",
    ),
    "host.checks.jobs.parts": ask(
        "Which commands does this job's mirrored command run, each of which its run "
        "also answers for when run on its own?",
    ),
    "host.checks.jobs.not_locally": ask(
        "Can this job's command not be run on a session's own machine, and why? Leave it out "
        "where it can.",
    ),
    "host.checks.jobs.paths": ask(
        "Which paths does this job of the workflow run for?",
    ),
    "host.run_checks_locally": ask(
        "Does a session run the checks a push would start on its own machine first, and push "
        "only once none fails? `true` is proposed, and is what holds where nothing is stated: a "
        "failure the machine can show then never reaches anybody as a failed run. The cost: "
        "every push waits for a whole pass over the checks its change starts, which takes that "
        "machine's processor and time. `false` suits a project whose checks are too slow or too "
        "heavy for it.",
    ),
    "host.local_environment": ask(
        "Which command prepares what these checks run with on a session's machine, and prints "
        "the directory its programs are in? Leave it out where the machine already has every "
        "tool and language version the checks need. A check whose tool is missing is named as "
        "not run, so the failures it would have shown still arrive from the host.",
    ),
    "host.runner.label": ask(
        "What does a job have to name to reach this project's own runner?",
    ),
    "host.runner.budget_minutes": ask(
        "What is the minute budget a job here is held to?",
    ),
    "host.runner.concurrent_jobs": ask(
        "How many jobs can run at once on this runner?",
    ),
    # ⛔ Keyed on the mapping form's leaf, `supersedes` itself being a block once
    # the surface declares that form -- and the one question offers both forms,
    # as `host.checks.paths.excluding` is the question for its key's two shapes.
    "host.runner.supersedes.per": ask(
        "Does a newer run retire an older one, and in which group: `per: pull_request` "
        "(one group per workflow and pull request, a manual run its own), a named "
        "group written as `supersedes` itself and shared by every workflow written "
        "with it, or none (omit `supersedes`)?",
    ),
    "host.pull_request_title.reference": ask(
        "What does a change's title open with, to name the work item it carries?",
    ),
    "host.pull_request_title.repeated": ask(
        "How does a title name more than one item?",
    ),
    "host.pull_request_title.into": ask(
        "Which base branches is that title form required for?",
    ),
    "host.runs.kind": detect(
        GIT_REMOTE,
        "the host kind above, where that host's runs are a port this toolkit "
        "implements; a host whose runs nothing here can ask about is `none`",
    ),

    # --- § 3. Tracker port -------------------------------------------------
    "tracker.kind": ask(
        "Which tracker holds this project's work items? ⛔ Asked rather than "
        "detected even where the code host is known: the same host carries plain "
        "issues and a board, and the two are different trackers.",
    ),
    "tracker.project.owner": ask(
        "Who owns the board this project's items sit on?",
    ),
    "tracker.project.number": ask(
        "Which number does that board have?",
    ),
    "tracker.site": ask(
        "Which site does this tracker live at?",
    ),
    "tracker.project_key": ask(
        "Which project key do this project's items carry?",
    ),
    "tracker.board": ask(
        "Which board do this project's items sit on?",
    ),
    "tracker.status_field.name": detect(
        TRACKER_VOCABULARY,
        "the field the tracker's own status vocabulary is read from, where this "
        "tracker carries status in a field rather than in a state",
    ),
    "tracker.status_field.resolve": ask(
        "How is that field resolved -- by its name, or by an id this project states?",
    ),
    "tracker.lists.resolve": ask(
        "How are this tracker's lists resolved -- by name, or by id?",
    ),
    "tracker.transitions.resolve": ask(
        "How is a transition resolved -- by the status it reaches, or by its own id?",
    ),
    "tracker.transitions.fields.status": ask(
        "Which statuses does this tracker refuse to move an item into without a "
        "field set as part of the move -- a resolution, for instance?",
    ),
    "tracker.transitions.fields.field": ask(
        "Which field does a move to that status need, by the name the site gives it?",
    ),
    "tracker.transitions.fields.value": ask(
        "What value does every move to that status send in that field?",
    ),
    "tracker.create_fields.field": ask(
        "Which fields does this tracker refuse to create an item without, beyond "
        "its project, type, title and body?",
    ),
    "tracker.create_fields.value": ask(
        "What value does every filing send in that field, where one value suits "
        "them all?",
    ),
    "tracker.relations.*.type": ask(
        "Which relations that block nothing does this project link, and which of "
        "the tracker's link types is each written as? None is an answer: every "
        "relation then stays prose in the body.",
    ),
    "tracker.relations.*.side": ask(
        "Where that link type is worded differently each way, which wording does "
        "the item named first read -- outward or inward?",
    ),
    "tracker.search.texts": ask(
        "Which texts should a duplicate search match its terms in -- the title, the "
        "body, or both? Leave it unstated to keep what this tracker searches today.",
    ),
    "tracker.search.fields": ask(
        "Which fields record an item's area well enough that a duplicate search "
        "should be able to filter on them?",
    ),
    "tracker.policy.forbid_on_item": ask(
        "Which classes of content may not be written onto an item here?",
    ),
    "tracker.duplicate": ask(
        "When a request turns out to duplicate an open item, should that item's body be "
        "rewritten to what the work now is, or kept exactly as it is with the new "
        "material added in a dated section after it -- because somebody outside the "
        "build has already accepted its text?",
    ),

    # --- § 4. Work-item facets ---------------------------------------------
    "work_item.type.carrier": detect(
        TRACKER_VOCABULARY,
        "whether this tracker carries a native type, a prefixed label, or "
        "neither -- which is read off the tracker rather than asked (§ 4.1)",
    ),
    "work_item.type.values": detect(
        TRACKER_VOCABULARY, "the type vocabulary the tracker itself states",
    ),
    "work_item.type.label_prefix": detect(
        TRACKER_VOCABULARY,
        "the prefix the tracker's own type labels share, where the carrier is a "
        "label",
    ),
    "type_branch_prefix.*": ask(
        "What does a branch for an item of this type start with?",
    ),
    "work_item.type.statuses_by_type.*": ask(
        "Does this item type run a status workflow of its own -- states another type does not "
        "have, or moves nobody else makes? ⛔ Only such a type is stated: every other one "
        "keeps `statuses` (§ 4.2).",
    ),
    "work_item.estimate.carrier": ask(
        "How is an estimate carried on an item here? ⛔ Asked and not detected: a "
        "tracker's custom fields do not say which of them is the estimate, and a "
        "project that estimates nothing is an ordinary configuration (§ 4.3).",
    ),
    "work_item.estimate.label_prefix": detect(
        TRACKER_VOCABULARY,
        "the prefix this tracker's estimate labels share, where the carrier is a "
        "label",
    ),
    "work_item.estimate.unit": ask(
        "Is an estimate here in points or in hours?",
    ),
    "work_item.estimate.values": detect(
        TRACKER_VOCABULARY,
        "the values the tracker's own estimate labels or field options state",
    ),
    "work_item.estimate.band": ask(
        "Above which value is an item too big to take as one piece?",
    ),
    "work_item.estimate.writer": ask(
        "Who writes the estimate? Leave it unstated to have whoever moves an item "
        "into the committed status write it; state `procedure` to have the gate "
        "write it even where a person makes that move (§ 4.2).",
    ),
    "work_item.due_date.carrier": ask(
        "How is the date a gate writes carried on an item here?",
    ),
    "work_item.due_date.writer": ask(
        "Who writes the committed date? Leave it unstated to have whoever moves an "
        "item into the committed status write it; state `procedure` to have the "
        "gate write it even where a person makes that move (§ 4.2).",
    ),
    "work_item.due_date.field": skip(
        "the field's name is this facet's own carrier question answered: that "
        "question offers the tracker's field list as its menu, so naming the "
        "field *is* saying the carrier is a field, and a question of its own "
        "would let a project state one without the other",
    ),
    "work_item.priority.carrier": ask(
        "How is priority carried on an item here?",
    ),
    "work_item.priority.field": skip(
        "the field's name is this facet's own carrier question answered: that "
        "question offers the tracker's field list as its menu, so naming the "
        "field *is* saying the carrier is a field, and a question of its own "
        "would let a project state one without the other",
    ),
    "work_item.priority.label_prefix": detect(
        TRACKER_VOCABULARY,
        "the prefix this tracker's priority labels share, where the carrier is a "
        "label",
    ),
    "work_item.priority.values": detect(
        TRACKER_VOCABULARY,
        "the priority vocabulary the tracker states, most takeable first",
    ),
    "work_item.priority.writer": ask(
        "Who is allowed to set an item's priority? ⛔ The writer question, which "
        "no tracker records and which is therefore a person's to answer (§ 4.2).",
    ),
    "work_item.classification.carrier": ask(
        "Does a filing classify each item with labels from a closed list this "
        "project keeps -- a component, an area -- rather than from whatever the "
        "repository's label set holds? Leave it unstated to file as before; "
        "state `none` with the reason where labels classify nothing here (§ 4.9).",
    ),
    "work_item.classification.name": ask(
        "What is that classification called -- the word a report uses for it?",
    ),
    "work_item.classification.values": detect(
        TRACKER_VOCABULARY,
        "the labels a filing may classify an item with, picked from the "
        "repository's own label list",
    ),
    "work_item.classification.at_least": ask(
        "How many of those labels must one item carry at least? Leave it unstated "
        "for one.",
    ),
    "work_item.classification.at_most": ask(
        "How many of them may one item carry at most? Leave it unstated for no "
        "upper bound.",
    ),
    "work_item.grouping.carrier": ask(
        "How is the grouping above an item carried -- the iteration, sprint, "
        "version or milestone it belongs to?",
    ),
    "work_item.grouping.kind": ask(
        "Which of those is it: an iteration, a version, or a milestone?",
    ),
    "work_item.grouping.field": skip(
        "the field's name is this facet's own carrier question answered: that "
        "question offers the tracker's field list as its menu, so naming the "
        "field *is* saying the carrier is a field, and a question of its own "
        "would let a project state one without the other",
    ),
    "work_item.grouping.label_prefix": detect(
        TRACKER_VOCABULARY,
        "the prefix this tracker's grouping labels share, where the carrier is a "
        "label",
    ),
    "work_item.grouping.current": ask(
        "Can the current grouping be discovered from the tracker, or does this "
        "project state which one it is?",
    ),
    "work_item.grouping.has_own_acceptance": ask(
        "Does a grouping here carry an acceptance condition of its own?",
    ),
    "work_item.grouping.closes_items": ask(
        "Does closing a grouping close the items in it?",
    ),
    "work_item.grouping.closed_by": ask(
        "Who closes a grouping?",
    ),
    "work_item.grouping.ref_prefix": ask(
        "What does a ref claiming a whole grouping start with?",
    ),
    "work_item.grouping.ref_absent": ask(
        "Where a value has no branch of that name on the remote -- the next version, "
        "worked on the default branch -- is its claim refused, or cut from the "
        "default branch?",
    ),
    "work_item.grouping.default_from": ask(
        "Where the grouping is named on each request, does another facet decide "
        "its usual value -- the priority or the type, say? Leave it unstated to "
        "keep asking for the grouping on every item.",
    ),
    "work_item.grouping.default_map": ask(
        "For each value of that facet, which grouping does an item carrying it go "
        "into? A value you leave out is asked for.",
    ),
    "work_item.grouping.default_by": ask(
        "Does each of those name a grouping, or a position among the open ones "
        "(first, second ... last) counted in the tracker's own order when the item "
        "is filed? A position keeps meaning the nearest unreleased one after every "
        "release.",
    ),
    "work_item.template.carrier": ask(
        "Where does the body a new item is written to come from?",
    ),
    "work_item.template.dir": ask(
        "Which directory holds those templates?",
    ),
    "work_item.template.by_type": ask(
        "Which template does each item type use?",
    ),
    "work_item.template.sections.outcome": ask(
        "Which heading does a body state its outcome under?",
    ),
    "work_item.template.sections.acceptance": ask(
        "Which heading does a body state its acceptance check under?",
    ),
    "work_item.template.sections.reproduction": ask(
        "Which heading does a body state a reproduction under?",
    ),
    "work_item.template.sections.addendum": ask(
        "Which heading does a duplicate's dated section go under, with {date} where the "
        "date is written?",
    ),
    "work_item.template.declared.name": ask(
        "Which section must an item carry beyond the outcome, the acceptance check "
        "and the reproduction -- an implementation plan, say -- and what is it called?",
    ),
    "work_item.template.declared.heading": ask(
        "Which heading does a body state it under?",
    ),
    "work_item.template.declared.fills": ask(
        "What goes under it?",
    ),
    "work_item.template.declared.source": ask(
        "Is it written from the request, or from reading the code?",
    ),
    "work_item.template.declared.required": ask(
        "Must every item carry it, or only where it applies?",
    ),
    "work_item.code_root.carrier": ask(
        "How does an item say which code repository it belongs to? ⛔ Asked "
        "whatever the tracker answers: the carrier is a convention this project "
        "keeps, and a tracker with one field free reads the same either way.",
    ),
    "work_item.code_root.field": skip(
        "the field's name is this facet's own carrier question answered: that "
        "question offers the tracker's field list as its menu, so naming the "
        "field *is* saying the carrier is a field, and a question of its own "
        "would let a project state one without the other",
    ),
    "work_item.code_root.label_prefix": detect(
        TRACKER_VOCABULARY,
        "the prefix this tracker's repository labels share, where the carrier is "
        "a label",
    ),
    "work_item.code_root.roots.*": ask(
        "Which code root does this carrier value name?",
    ),

    # --- § 4.2 / § 5 / § 13 -- the lists and their entries -----------------
    "statuses": detect(
        TRACKER_VOCABULARY,
        "the state vocabulary the tracker itself states, in its own order",
    ),
    "role": ask(
        "Which role on the route does this status play? ⛔ The one list a tracker "
        "cannot be asked for: the words are the tracker's and what each of them "
        "*means* to the route is this project's (§ 4.2).",
    ),
    "writer": ask(
        "Who is allowed to move an item into this status? ⛔ The writer question "
        "again, and the reason § 4.2 gives for it: nothing in any tracker records "
        "who may set a status. ⚠️ Where it is a different party for a different "
        "class of item, the status states `writers` in place of this key: each "
        "party with the paths of its class, and at most one taking the rest.",
    ),
    "readiness": ask(
        "Which of the shared predicates gate an item into committed work here? "
        "⛔ A menu off the surface's own `check` vocabulary, never a free-text "
        "field: a predicate this toolkit does not implement is one nothing runs.",
    ),
    "check": skip(
        "the predicate's own name is the readiness question's answer: that "
        "question's menu is this key's alternation, so answering it states the "
        "check",
    ),
    "on_fail": ask(
        "Does a failure of this predicate flag the item, or stop quietly? ⚠️ The "
        "second is for a predicate whose failure is not a defect -- an item that "
        "is correct and merely early has nothing for its author to fix.",
    ),
    "yields": ask(
        "Does this label stop an item only while another item in its grouping is takeable? "
        "⚠️ For a label marking work the person would rather write themselves, and would "
        "still rather a session took than nothing; `never` keeps it stopping whatever else "
        "is (§ 5).",
    ),
    "done.check": ask(
        "Which checks say a change here is done? ⛔ A menu off the surface's own "
        "vocabulary, for the reason the readiness list is one.",
    ),
    "done.answered_by": ask(
        "Who answers that check -- the procedure, or a person?",
    ),
    "reversals.trigger": ask(
        "Which backwards moves does this project perform, and on what?",
    ),
    "reversals.to_role": ask(
        "Which role does that move send the item back to?",
    ),
    "reversals.writer": ask(
        "Who makes that backwards move?",
    ),
    "recorded_answer.question": skip(
        "the vocabulary a recorded answer is keyed by is § 7's own closed list "
        "and no project states it: a role writes a record under one of those "
        "names, and a project that could add a name would be writing a record no "
        "guard resolves",
    ),

    "recorded_answer.verdict": skip(
        "the verdicts a merge answer is recorded under are § 7's own closed list "
        "and no project states them: the guard allows a merge on `approved` alone, "
        "and passes `waived` for one check on the person's own pick, so a project "
        "that could add a word would be adding one that holds every merge",
    ),

    # --- § 6. Commit behaviour ---------------------------------------------
    "commit.staging.session": ask(
        "Does the bookkeeping role stage what it commits explicitly, or take the "
        "whole tree?",
    ),
    "commit.staging.finish": ask(
        "And the finishing role?",
    ),
    "commit.staging.review": ask(
        "And the reviewing role?",
    ),
    "commit.trailer": ask(
        "What trailer does a commit here carry, if any?",
    ),
    "commit.branch_rules.branches": ask(
        "Is there a branch a commit may carry only some paths onto -- a release "
        "branch that takes documents and no code, say? None is the answer for a "
        "project where every branch takes what a commit stages.",
    ),
    "commit.branch_rules.paths": ask(
        "Which paths may a commit on those branches carry?",
    ),
    "commit.branch_rules.otherwise": ask(
        "And a commit carrying any other path -- does it stop, leave that path "
        "out and commit the rest, or commit it after the rest and not push it?",
    ),
    "commit.branch_rules.push": ask(
        "Is there a branch commits are made on and never pushed? Absent, every "
        "commit is pushed as it is today.",
    ),

    # --- § 7. Carrier ------------------------------------------------------
    "carriers.*": ask(
        "Which roles of the loop does this project map, and what carries each "
        "one -- a skill, a command, or a hook? ⚠️ An absent role is a legitimate "
        "configuration rather than a partial install (§ 7).",
    ),
    "carrier_routes.label": ask(
        "Is there a label whose items this project works through a carrier of "
        "its own, or that the person writes by hand, rather than the loop's "
        "implementing leg?",
    ),
    "carrier_routes.type": ask(
        "Or a type whose items go to a carrier of its own -- one of the types "
        "this project states?",
    ),
    "carrier_routes.carrier": ask(
        "Which carrier takes those items, by its own invocation name? None "
        "where the person writes them by hand.",
    ),
    "carrier_routes.kind": ask(
        "Is that carrier a skill or a command -- or the person, by hand?",
    ),

    # --- § 8. Language, register, audience ---------------------------------
    "language.work_item": ask(
        "Which language are this project's work items written in?",
    ),
    "language.repo": ask(
        "And the repository -- its commits, branches and change descriptions?",
    ),
    "language.prose_width": ask(
        "Which column does prose in this repository's own files wrap at?",
    ),
    "language.artifacts.day_log": ask(
        "Which language, register and audience does the day log carry?",
    ),
    # ⛔ Three keys and not one, because § 8 states three. One question covering
    # them would be the merge the surface names those roles apart to prevent: a
    # project moving one of these readers and not the others has nothing to move.
    "language.artifacts.session_summary": ask(
        "And a summary of one session, for a reader outside the build?",
    ),
    "language.artifacts.billing_report": ask(
        "And a billing period's line items, for whoever pays the invoice?",
    ),
    "language.artifacts.hours_breakdown": ask(
        "And a period's hours broken down over the work it shipped -- and is a "
        "duration there counted in hundredths of an hour, written as decimals, or "
        "in minutes, written as hours and minutes in which unit words?",
    ),
    "language.artifacts.work_item": ask(
        "And a work item's own sections -- which register and audience are they "
        "written for, and which sections, such as a plan read off the code, are not?",
    ),

    # --- § 9. Day log ------------------------------------------------------
    "day_log.day_start": ask(
        "At what hour does a working day start here? ⚠️ Marked with a default on "
        "the surface, so the question offers that and takes silence as it.",
    ),
    "day_log.round_to": ask(
        "What fraction of an hour is a day's figure rounded to?",
    ),
    "day_log.round_ties": ask(
        "And a tie -- down or up?",
    ),
    "day_log.enforce_grid": ask(
        "Must every figure sit on that grid?",
    ),
    "day_log.streams": ask(
        "Which streams is a day measured from? ⛔ A menu off the surface's own "
        "list, each member being a stream this toolkit can read.",
    ),
    "day_log.exclusions": ask(
        "Which classes of work are deducted from a day's figure? ⛔ A menu off "
        "the surface's own shared list.",
    ),
    "day_log.extra_exclusions": ask(
        "And any class of this project's own, beyond that list?",
    ),
    "day_log.ritual_retired": ask(
        "Which commands did this project used to run that no longer count as "
        "work?",
    ),
    "day_log.sections": ask(
        "Does the entry carry the billed work alone, or both halves?",
    ),
    "day_log.attribute_to": ask(
        "Whose day is this log? ⛔ Marked `# private` on the surface, so the "
        "answer is routed to § 28's own file and never written into the tracked "
        "configuration.",
    ),
    "day_log.destination.kind": ask(
        "Where is a day's entry recorded?",
    ),
    "day_log.destination.out_dir": ask(
        "Which directory does that destination write into?",
    ),
    "day_log.destination.sheet": ask(
        "Which spreadsheet holds the entries? ⛔ Marked `# private` on the "
        "surface, so the answer is routed to § 28's own file and never written "
        "into the tracked configuration.",
    ),
    "day_log.destination.tab": ask(
        "Which tab of it is an entry one row of?",
    ),
    # ⚠️ One question per role rather than one about the mapping. The surface
    # states the three roles and the project supplies a word for each, so a
    # single question would be one answer a project has to shape itself — and
    # § 26 makes the sheet's own layout the thing being read, which is three
    # separate readings off one header row.
    "day_log.destination.columns.date": ask(
        "Which header word in that tab is over the column carrying the day? "
        "⚠️ The sheet's own word, read off its header row — § 26 makes the "
        "layout the project's rather than this toolkit's.",
    ),
    "day_log.destination.columns.hours": ask(
        "And the word over the column carrying the hours?",
    ),
    "day_log.destination.columns.description": ask(
        "And the word over the column carrying the description?",
    ),
    "day_log.evidence.chat.kind": ask(
        "Is a chat archive evidence for a day here, and in which form?",
    ),
    "day_log.evidence.chat.path": ask(
        "Where is that archive? ⛔ Private, so it is routed as the attribution "
        "above is.",
    ),
    "day_log.evidence.chat.patterns": ask(
        "Which threads in it are this project's? ⛔ Private.",
    ),
    "day_log.evidence.chat.exclude": ask(
        "And which are excluded outright? ⛔ Private.",
    ),
    "day_log.evidence.chat.mixed": ask(
        "Which threads carry more than one project's work? ⛔ Private.",
    ),
    "day_log.evidence.calendars": ask(
        "Which calendars are evidence for a day here? ⛔ Private.",
    ),

    # --- § 10. Branch model ------------------------------------------------
    "branch_model.kind": ask(
        "Does work here happen in a tree of its own per item, or in place?",
    ),
    "branch_model.work_in_shared_checkout": ask(
        "May a session work in the shared checkout?",
    ),
    "branch_model.parallel_trees": ask(
        "May more than one tree stand at once?",
    ),
    "branch_model.tree_dir": ask(
        "Which directory do those trees sit under?",
    ),
    "branch_model.mechanics": ask(
        "What brings a new tree up and takes it down -- the project's own setup, "
        "named rather than described?",
    ),
    "branch_model.teardown": ask(
        "Which command stops what a tree started, before that tree is removed? "
        "Unstated, nothing is run.",
    ),
    "branch_model.resource_up": ask(
        "Which command prints what a tree started that is still up, and nothing where "
        "nothing is? Unstated, no removal asks.",
    ),
    "branch_model.resources_running": ask(
        "Which command lists every running resource with the tree it belongs to, one per "
        "line as the tree's path, a tab, and the resource? Unstated, a resource whose tree "
        "is gone is found by nothing.",
    ),
    "branch_model.resource_stop": ask(
        "Which command stops a resource whose tree is gone? Unstated, the sweep names it "
        "and stops nothing.",
    ),
    "branch_model.resource_left": ask(
        "Which command prints what a tree's stack left on the machine once it is stopped, one "
        "per line, and nothing where nothing is left? Unstated, the release does not ask.",
    ),
    "branch_model.resource_remove": ask(
        "Which command removes one of those? Unstated, the release names each and removes "
        "nothing.",
    ),
    "branch_model.resource_kept": ask(
        "Which of those does this project keep by choice, each as an expression found in the "
        "printed line and the reason the release gives for keeping it? Unstated, none is kept "
        "by choice.",
    ),
    "branch_model.prune_on_merge": ask(
        "Should a tree also be cleaned up right after a merge the session makes with a "
        "bare command, once the host confirms it? Unstated, the next session's sweep "
        "does it.",
    ),
    "branch_model.stop_on_merge": ask(
        "Should what a change's tree started be stopped right after a merge the session "
        "makes, once the host confirms it, keeping the tree? Unstated, it runs until the "
        "tree is released or swept.",
    ),
    "branch_model.prune_on_open": ask(
        "Should the sweep as a session opens remove landed trees, or only say which it "
        "would remove? Unstated, it removes them.",
    ),
    "branch_model.regenerable": ask(
        "Which ignored paths does a rebuild write again? ⚠️ A new tree carries "
        "none of them, so they are read out before any removal.",
    ),
    "branch_model.exclusive_resources.name": ask(
        "Which resource here may only be held by so many at once?",
    ),
    "branch_model.exclusive_resources.cap": ask(
        "How many may hold it?",
    ),
    "branch_model.exclusive_resources.subject": ask(
        "Is a place held by a tree, or by one call?",
    ),
    # The list form of § 10's `claimed_by` and `never_claims`, one entry per
    # command. ⚠️ The one-pattern form is not asked for: the surface keeps it so a
    # project stating it is read as stated, and the list is what does not
    # over-match.
    "branch_model.exclusive_resources.claimed_by.command": ask(
        "Which commands claim a place on it -- each one word, at a command position?",
    ),
    "branch_model.exclusive_resources.claimed_by.args_match": ask(
        "For each, what do its arguments have to match for it to claim? ⚠️ "
        "Unstated, the command alone decides.",
    ),
    "branch_model.exclusive_resources.never_claims.command": ask(
        "Which of those commands have a form that claims nothing? ⚠️ Unstated, every "
        "call one of them names does.",
    ),
    "branch_model.exclusive_resources.never_claims.args_match": ask(
        "For each, what do the arguments of that form match?",
    ),
    "branch_model.exclusive_resources.probe": ask(
        "Can the resource be asked how many are held? ⚠️ A resource that cannot "
        "is not a resource whose count is zero.",
    ),
    "branch_model.exclusive_resources.probe_prints": ask(
        "Does that command print a count, or one line naming each holder? ⚠️ Only named "
        "holders let a refusal say what holds a place rather than how many.",
    ),
    "branch_model.exclusive_resources.standing": ask(
        "Which of those holders never free by themselves -- a stack kept up on purpose? "
        "⚠️ Unstated, a wait infers one only where no session's lease stands behind it.",
    ),
    "branch_model.exclusive_resources.grace": ask(
        "How many seconds after a launch does the resource's own count include it? ⚠️ "
        "Unstated, every live lease is added to that count.",
    ),
    "branch_model.exclusive_resources.wait_up_to": ask(
        "How many seconds may a role wait for a place that is not free? ⚠️ Unstated, a "
        "call over the cap is refused and nothing waits.",
    ),
    "branch_model.exclusive_resources.wait_holds_for": ask(
        "Should waits for it be served in arrival order, each ending holding the place -- "
        "and for how many seconds is a waiter's place kept with nobody asking for it? ⚠️ "
        "Unstated, a wait holds nothing and whoever calls first after a place frees takes it.",
    ),
    "branch_model.exclusive_resources.probe_timeout": ask(
        "How many seconds may asking the resource take?",
    ),
    "branch_model.exclusive_resources.room": ask(
        "Which command prints `room` or `no room` for one more holder of it? ⚠️ Unstated, "
        "the number held is all that decides, whatever the machine has left.",
    ),
    "branch_model.exclusive_resources.room_grace": ask(
        "How many seconds after a launch does that command's answer show what the new "
        "holder uses? ⚠️ Until then nobody else is admitted on it.",
    ),
    "branch_model.exclusive_resources.room_timeout": ask(
        "How many seconds may that command take?",
    ),
    "branch_model.exclusive_resources.background_end": ask(
        "What shows that work put in the background has ended -- its process, a command "
        "of the project's own, or only its place expiring?",
    ),
    "branch_model.exclusive_resources.background_probe": ask(
        "Which command prints `running` or `ended` for one backgrounded call's work?",
    ),
    "branch_model.exclusive_resources.background_grace": ask(
        "How many seconds after a launch is that command's answer believed?",
    ),
    "branch_model.exclusive_resources.shared_as": ask(
        "Do other projects on this machine use the same thing, and under which name do they "
        "all state it? ⚠️ Unstated, each project admits its own full number.",
    ),
    "branch_model.exclusive_resources.probe_reaches": ask(
        "Does the command counting holders see every project's, or this project's only? ⚠️ "
        "Asked where the resource is shared: a partial count is never taken for the machine's.",
    ),
    "branch_model.exclusive_resources.ttl": ask(
        "How long does a place live before it is handed back? ⚠️ A long value is "
        "the unsafe direction here, which is the opposite of how a timeout reads.",
    ),

    # --- § 11 / § 12 -------------------------------------------------------
    "ordering.carrier": ask(
        "Does this project state what is takeable next by a command of its own?",
    ),
    "ordering.command": ask(
        "Which command is it? ⚠️ Stated whole: the procedure supplies no "
        "interpreter in front of it.",
    ),

    # --- § 40. The record the ordering is kept in --------------------------
    "ordering.record.carrier": ask(
        "Where is that order *kept* — in one of this tracker's own groupings, or "
        "in a document outside every tree? ⚠️ A different question from the one "
        "above: that says how the order is read, and this says what the "
        "closing-out role edits.",
    ),
    "ordering.record.grouping": ask(
        "Which grouping? ⚠️ The grouping's own key, not which one is current.",
    ),
    "ordering.record.dir": ask(
        "Which directory does the baseline a pass measures drift against sit in — "
        "and the document with it, where the record is one? ⚠️ Outside every "
        "tree, or a teardown takes the plan for work nobody has started. ⛔ Not a "
        "folder the agent harness derived from a checkout's path (§ 40).",
    ),
    "ordering.record.document": ask(
        "And which document inside it?",
    ),
    "ordering.record.order": ask(
        "Where the record is a grouping: are the groupings taken in sequence, and where "
        "is that order kept — the tracker's own (a milestone's due date, a version "
        "list's position), a sequence written here, or nowhere? ⚠️ Never a sort of the "
        "names (§ 40).",
    ),
    "ordering.record.sequence": ask(
        "Which grouping values, earliest first? ⚠️ The tracker's own order still wins "
        "wherever it places every open grouping, and a disagreement is reported.",
    ),

    # --- § 11. Session context ---------------------------------------------
    "context.artifacts.carrier": ask(
        "Where does a save artifact live: what a compaction, a landing or a session's end with no "
        "item in hand leaves for the next pass?",
    ),
    "context.artifacts.dir": ask(
        "Which directory, if any? Left unset, the store is kept in the clone's common git "
        "directory beside the records, which outlives a reboot and every tree; a directory under "
        "the system temporary folder is emptied by a reboot (§ 11).",
    ),
    "context.artifacts.committed": ask(
        "Is it committed?",
    ),
    "context.artifacts.max_age_minutes": ask(
        "After how many minutes does a save artifact stop covering work no item holds? ⚠️ "
        "Unanswered, no stop is read at all, so a landed item with no save is not told either. "
        "An item in work is asked for no save, whatever the figure (§ 11).",
    ),
    "context.window.save_at": ask(
        "Past how many tokens in its window is a session told to save? ⚠️ Unanswered, no "
        "hook reads how full a window is, so sessions grow until the harness compacts them "
        "and nobody is told to save first. A figure at or above the size the harness compacts "
        "at is never crossed, so a project whose models have a smaller window than the "
        "suggestion fits answers below that size. The session saves and goes on working, so each "
        "person sets how soon after it the window is compacted with the harness's own "
        "`/autocompact`, at a size above this one. A project that wants no threshold answers "
        "`context.window.absent_reason` with why, in place of this key (§ 11).",
    ),

    "context.review.every_days": ask(
        "How many days pass before Mjolnir reviews its own records of this project again, at a "
        "start? Unanswered, 7. The review runs once this and the landings below have both passed. "
        "A project that wants no review answers `context.review.absent_reason` with why, in place "
        "of both (§ 61).",
    ),
    "context.review.every_landings": ask(
        "And how many landed changes? Unanswered, 10 (§ 61).",
    ),

    # --- § 14. What a role holds -------------------------------------------
    "environment.inherits": ask(
        "Which environment variables does a role here inherit? ⛔ A list of names "
        "and never a value: a variable the project has not named is either a "
        "credential to take out of the shell or a name to add here.",
    ),

    # --- § 15. End-to-end coverage -----------------------------------------
    "e2e_register.carrier": ask(
        "Is there an end-to-end register here, recording a row per scenario?",
    ),
    "e2e_register.register": ask(
        "Which file carries it?",
    ),
    "e2e_register.heading": ask(
        "Under which heading?",
    ),
    "e2e_register.suite": ask(
        "Which suite are its rows held against?",
    ),
    "e2e_register.cases": ask(
        "Which cases of that suite?",
    ),
    "e2e_register.judged": ask(
        "Which trees is a change judged over?",
    ),
    "e2e_register.exemptions": ask(
        "Which scenarios are exempt, and why each?",
    ),
    "e2e_register.covers": ask(
        "Does the register's table carry a column naming the trees each row covers, "
        "and under which header?",
    ),

    # --- § 16. What a run executed -----------------------------------------
    "executed.carrier": ask(
        "Can a run here be asked what it actually executed?",
    ),
    "executed.reports": ask(
        "Which command reports that count?",
    ),
    "executed.declares": ask(
        "And where does the tree declare what it should be?",
    ),
    "executed.min": ask(
        "Is there a floor below which a run counts as not having run?",
    ),
    "executed.requires": ask(
        "Which preconditions do those cases need that the run does not check?",
    ),

    # --- § 17. The local verdict -------------------------------------------
    "checks_local.command": ask(
        "Which command produces a verdict here that no run of the host mirrors?",
    ),
    "checks_local.proves": ask(
        "What does this local check's verdict prove?",
    ),
    "checks_local.command_root": ask(
        "Which command root does it run in?",
    ),
    "checks_local.counts_when": ask(
        "Under which conditions does its verdict count?",
    ),
    "checks_local.invalidate": ask(
        "What invalidates it -- which cached pass must not read as work done?",
    ),
    "checks_local.requires": ask(
        "Which preconditions does it need that it does not check itself?",
    ),

    # --- § 18. The guard on a command already run --------------------------
    "already_run.never_guard": ask(
        "Which commands does that guard never refuse, whatever the host has run?",
    ),
    "already_run.operational_when": ask(
        "Under which conditions is a re-run operational rather than wasted?",
    ),
    "already_run.escape": ask(
        "Which variable lets a person run one anyway?",
    ),
    "already_run.unguarded_when_set": ask(
        "Which variables, set by a call, make it a different run from the host's -- "
        "a database or an account of this project's own?",
    ),

    # --- § 19. A command that spends ---------------------------------------
    "spend_guard.deny.command": ask(
        "Which commands here spend money?",
    ),
    "spend_guard.deny.args_match": ask(
        "Which commands here spend money, matched on their own arguments?",
    ),
    "spend_guard.deny.reason": ask(
        "What does each one spend, said so that the refusal can name it?",
    ),
    "spend_guard.approval": ask(
        "Is a spend approved per invocation, or denied outright?",
    ),
    "spend_guard.resume_bar_usd": ask(
        "Above which figure does a resumed run stop to ask again?",
    ),
    "command_position.launchers.command": ask(
        "Which commands here run what they are handed as a command?",
    ),
    "command_position.launchers.string_flags": ask(
        "Which flags of that command take a command text as their value?",
    ),
    "command_position.launchers.valued_flags": ask(
        "Which flags of that command take some other separate word as their value?",
    ),
    "command_position.launchers.operands": ask(
        "Are that command's plain words a command, a command text, or neither?",
    ),

    # --- § 20. The sections a body must carry ------------------------------
    "body_sections.heading": ask(
        "Which section must a change's body carry, beyond the shared three?",
    ),
    "body_sections.when": ask(
        "Is it required before the change opens, or after?",
    ),
    "body_sections.answered_by": ask(
        "Who answers it -- the procedure, or a person?",
    ),
    "body_sections.read_by": ask(
        "Who reads it?",
    ),
    "body_sections.nothing_needed": ask(
        "What does it say where there is nothing to say?",
    ),

    # --- § 21. A command that could open a live session --------------------
    "live_guard.session_tools.command": ask(
        "Which commands here could open a session on a machine that is not this "
        "one?",
    ),
    "live_guard.session_tools.valued_flags": ask(
        "Which flags of that command take their value as a separate word?",
    ),
    "live_guard.local_names": ask(
        "Which names are reached without leaving this machine?",
    ),
    "live_guard.allowlist": ask(
        "Which machines may a session be opened on?",
    ),

    # --- § 22. What enters the window --------------------------------------
    "context_guard.unbounded.command": ask(
        "Which commands here produce output nothing bounds?",
    ),
    "context_guard.never_bound.command": ask(
        "And which must never be bounded, their whole output being the answer?",
    ),
    "context_guard.unbounded.args_match": ask(
        "Which commands here produce output nothing bounds?",
    ),
    "context_guard.unbounded.bound": ask(
        "What bounds each one?",
    ),
    "context_guard.unbounded.instead": ask(
        "What is run in its place?",
    ),
    "context_guard.unbounded.reason": ask(
        "Why, said so that the rewrite can name it?",
    ),
    "context_guard.never_bound.args_match": ask(
        "And which commands must never be bounded, their whole output being the "
        "answer?",
    ),
    "context_guard.reread": ask(
        "Is a second read of one file in a session refused, or allowed?",
    ),
    "context_guard.result_limit_chars": ask(
        "Above how many characters is a result replaced by a path and a head?",
    ),
    "context_guard.sidecar_dir": ask(
        "Which directory holds what a bounded result was written to?",
    ),

    # --- § 23 / § 24 / § 25 -- the session's own facets --------------------
    "session.parts": ask(
        "Which thirds does the bookkeeping role run here? ⛔ A menu off the "
        "surface's own list.",
    ),
    "memory.carrier": ask(
        "Where does this session's memory store live -- a path this project "
        "states, the harness's own, or nowhere?",
    ),
    "memory.store": ask(
        "Which directory holds it? ⛔ Not a folder the agent harness derived from "
        "a checkout's path (§ 40).",
    ),
    "memory.index": ask(
        "And which file indexes it?",
    ),
    "memory.write_from": ask(
        "May a save standing in a work tree refresh it, or the shared checkout "
        "alone?",
    ),

    # --- § 26's destination is asked with § 9's log; § 27 ------------------
    "people.carrier": ask(
        "Does this project map a role to the person who holds it? ⛔ Asked and "
        "never resolved from whoever is running: a map answered that way is an "
        "assignee the gate is configured to reject (§ 27).",
    ),
    "people.source": ask(
        "Which file carries that map?",
    ),
    "people.key": ask(
        "How does an item name a person -- a handle, a field, or a label?",
    ),
    "people.field": ask(
        "Which field?",
    ),
    "people.label_prefix": ask(
        "Which prefix do those labels share?",
    ),

    # --- § 28. A value a repository may not hold ---------------------------
    "private.carrier": detect(
        GIT_TREE,
        "whether any answer handed back sits at a key the surface marks "
        "`# private`: a project with one has a private layer and a project with "
        "none states `none`, which is the carrier rather than a question",
    ),
    "private.source": ask(
        "Which file outside this repository holds those values?",
    ),
    "private.keys": detect(
        GIT_TREE,
        "the private-marked keys the answers actually carry a value for, which is "
        "what makes the list a statement of this project rather than of the "
        "surface",
    ),
    "private.blocks.block": ask(
        "Does a rule of this repository bar a whole block from it, although every "
        "key in it is a rule -- the day log's own facet, say? Which block? ⛔ Only "
        "one the surface marks `# private_block` (§ 28).",
    ),
    "private.blocks.reason": ask(
        "And why may this repository not hold it? ⛔ Stated in the tracked file, so "
        "a reviewer reads what they are not being shown (§ 28).",
    ),

    # --- § 29's runs are asked with § 2's host; § 30 -----------------------
    "loop_exempt.classes.name": ask(
        "What is this class of change called?",
    ),
    "loop_exempt.classes.kinds": ask(
        "Which classes of change here do not go through the loop? ⛔ A menu off "
        "the surface's own list.",
    ),
    "loop_exempt.classes.paths": ask(
        "Which paths does each class reach?",
    ),
    "loop_exempt.borderline": ask(
        "A change that could be in one of those classes and could not -- is that "
        "asked, or decided by the session?",
    ),
    "loop_exempt.destination": ask(
        "Where does an exempt change land?",
    ),

    # --- § 31. Test tiers --------------------------------------------------
    "test_tiers.carrier": ask(
        "Does this project state its test tiers?",
    ),
    "test_tiers.tier": skip(
        "the tier's own name is the carrier question's answer: its alternation is "
        "that question's menu, so each tier is stated by choosing one",
    ),
    "test_tiers.needs": skip(
        "the vocabulary a tier's needs are drawn from is the surface's own list, "
        "offered as the menu of the per-tier question below rather than asked for "
        "itself",
    ),
    "test_tiers.started": skip(
        "the vocabulary is the per-tier question's menu, as the needs list is",
    ),
    "test_tiers.stood_up_by": skip(
        "the vocabulary is the per-tier question's menu, as the needs list is",
    ),
    "test_tiers.tiers.tier": ask(
        "Which tier is this -- unit, integration, end-to-end, or acceptance?",
    ),
    "test_tiers.tiers.needs": ask(
        "What does this tier need stood up before it can run at all?",
    ),
    "test_tiers.tiers.started": ask(
        "Is it started automatically, or asked for?",
    ),
    "test_tiers.tiers.stood_up_by": ask(
        "Who stands that dependency up -- the run, or the host?",
    ),
    "test_tiers.tiers.selects": ask(
        "Which cases does this tier select?",
    ),
    "test_tiers.tiers.selection_held_by": ask(
        "What holds that selection to what it claims?",
    ),
    "test_tiers.tiers.command": ask(
        "Which command runs it?",
    ),
    "test_tiers.tiers.workflow": ask(
        "Which of the host's workflows runs it?",
    ),
    "test_tiers.tiers.refused_on": ask(
        "Which targets is this tier never run against?",
    ),
    "test_tiers.at_release.full_suite.workflow": ask(
        "Which of the host's workflows runs one of this project's test suites (§ 56)? No release "
        "is cut until every suite listed has passed on the commit being released, so list each "
        "one, wherever it runs.",
    ),
    "test_tiers.at_release.full_suite.command": ask(
        "Which local command runs one of this project's test suites (§ 56)? List it here where no "
        "workflow of the host runs it.",
    ),
    "test_tiers.at_release.full_suite.tier": ask(
        "Which tier's suites are all part of this project's full test suite (§ 56)? One entry "
        "stands for every suite the tier holds.",
    ),
    "test_tiers.at_release.no_tests": ask(
        "Why does this project have no tests (§ 56)? State it in place of the list of suites, and "
        "every release repeats the reason. Leave it out where there is any test.",
    ),
    "test_tiers.at_release.smoke": ask(
        "Which tier does a release run before its other suites, so a broken build stops early "
        "(§ 56)? It stands for no suite of the list. Leave it out where the order does not matter.",
    ),
    "test_tiers.at_release.item_tests": ask(
        "Does a release also run each carried item's named tests at its head, to say which item a "
        "failing test belongs to (§ 56)?",
    ),
    "test_tiers.tiers.named.cases": ask(
        "Which files hold this suite's cases, so an item can name one of its tests (§ 55)? "
        "A glob from the repository's top; leave `named` out where no item names its tests.",
    ),
    "test_tiers.tiers.named.command": ask(
        "Which command runs exactly the test ids handed to it, printing § 16's report?",
    ),
    "test_tiers.tiers.affected.command": ask(
        "Which command runs only the tests a change affects, for this suite (§ 31)? A session runs "
        "it on its own machine before the change is opened. It is told the base in "
        "`$MJOLNIR_BASE` and the changed files in the file `$MJOLNIR_CHANGED_FILES` names, and "
        "prints § 16's report, or `affects no test`. Leave it out and a unit suite is run whole "
        "there instead.",
    ),
    "test_tiers.tiers.affected.command_root": ask(
        "Which package root does the affected-tests command run in? Leave it out where that is "
        "the code root.",
    ),
    "test_tiers.full_suite_locally": ask(
        "Does a session run a covered suite whole on its own machine before a change is opened "
        "(§ 31)? Left `false`, only the tests the change affects run there, or the whole unit "
        "suite where no affected-tests command is stated. Where the checks a push starts run "
        "there first (`host.run_checks_locally`), it decides nothing for a suite a workflow runs.",
    ),
    "test_tiers.remote_end_to_end": ask(
        "Do the end-to-end scenarios of a change run remotely (§ 31)? Left `false`, they run on "
        "the session's own machine, against a copy started from the item's tree, before the "
        "change is opened. `true` runs them in the host workflow or on the target the suite "
        "names, and a workflow then has to start on a push or by hand.",
    ),
    "test_tiers.tiers.starts_copy": ask(
        "Does this end-to-end suite's own command start the running system, from the tree it is "
        "run in (§ 31)? Leave it out where `try_it.target` names what starts a copy, and on "
        "every other tier.",
    ),
    "test_tiers.tiers.smoke_scenarios": ask(
        "Which few scenarios of this end-to-end suite cover the main paths (§ 31)? Where the "
        "project reads how much a change can break (`levels.radius.mode: read`), a change of a "
        "medium radius runs them beside its own before it is opened. Leave it out and such a "
        "change runs its own scenarios alone, and says that no smoke set is stated.",
    ),
    "test_tiers.tiers.establish.*": ask(
        "For this need, how is it established before the suite starts? For "
        "`deploy`, the target whose `verify.identity` command prints the commit "
        "it serves; for any other need, a preflight command whose exit status "
        "answers. Leave a need out and it is reported unestablished (§ 31).",
    ),

    # --- § 33. Deploy targets ----------------------------------------------
    "deploy.name": ask(
        "Which deploy targets does this project have?",
    ),
    "deploy.invoke": ask(
        "How is this target reached -- a command, a dispatch, or by hand? Or is "
        "it named and not implemented yet?",
    ),
    "deploy.reason": ask(
        "Why does nothing reach this target yet? A deploy of it stops with this.",
    ),
    "deploy.command": ask(
        "Which command?",
    ),
    # ⛔ Asked rather than inferred, because a wrong guess here is quiet: the
    # deploying role resolves this entry's command first, a command root is
    # stated per repository, so a target naming the wrong one of two resolves a
    # command in a repository its act never reaches (§ 33).
    "deploy.code_root": ask(
        "Which of this project's repositories is this target's act performed in?",
    ),
    "deploy.command_root": ask(
        "Which command root does it run in?",
    ),
    "deploy.workflow": ask(
        "Which workflow is dispatched?",
    ),
    "deploy.ref": ask(
        "Which ref does the dispatch carry?",
    ),
    "deploy.inputs": ask(
        "Which inputs?",
    ),
    "deploy.choices.name": ask(
        "Which inputs may a run of this target choose for itself? ⚠️ None is an "
        "answer: the key is then omitted (§ 33).",
    ),
    "deploy.choices.values": ask(
        "Which values may that input take?",
    ),
    "deploy.choices.default": ask(
        "Which of them does a run take when it chooses nothing?",
    ),
    "deploy.choices.joined_by": ask(
        "May a run choose several of them at once, and what joins them?",
    ),
    "deploy.choices.warnings": ask(
        "Is there a value a person should be warned about before they approve it?",
    ),
    "deploy.tree.condition": ask(
        "Must the tree this target's command runs from be anything -- clean, on a "
        "given branch, at its remote tip, the primary checkout, or at the commit the "
        "invocation names? ⚠️ Nothing is an answer: the key is then omitted (§ 33).",
    ),
    "deploy.tree.holds": ask(
        "Where that condition is not met, what does it stop -- the deploy, the "
        "advance of its items, or both?",
    ),
    "deploy.tree.branch": ask(
        "Which branch must the tree be on?",
    ),
    "deploy.background.log": ask(
        "Is this target's command run in the background, and where is its log written? "
        "⚠️ Run in the foreground is an answer: the key is then omitted (§ 33).",
    ),
    "deploy.requires": ask(
        "Which preconditions does it need that it does not check itself?",
    ),
    "deploy.requires_role": ask(
        "Which role must an item already stand in to go out on this target?",
    ),
    "deploy.excludes.labels": ask(
        "Which labels mark an item this target leaves out of its sets — the release's own "
        "tracking items, say? ⚠️ None is an answer: the key is then omitted (§ 33).",
    ),
    "deploy.excludes.types": ask(
        "And which item types does it leave out the same way?",
    ),
    "deploy.advances": ask(
        "Which role does a deploy move its items to?",
    ),
    "deploy.publishes": ask(
        "Does reaching this target publish what it carries? ⛔ The question a "
        "wrong guess is quiet about: a live target answered as not live is a "
        "publish nobody was asked about (§ 33).",
    ),
    "deploy.not_live": ask(
        "And where it is not live, what says so?",
    ),
    "deploy.batch": ask(
        "Which command narrows the batch this target carries?",
    ),
    "deploy.grouping": ask(
        "Which grouping does a release on this target mark?",
    ),
    "deploy.advance_requires.tier": ask(
        "Which test tiers must have passed over this deploy before its items "
        "move? ⛔ Asked because what an omitted list holds the advance on is "
        "§ 33's default, and a skipped tier is not among it.",
    ),
    "deploy.advance_requires.reading": ask(
        "And which of the project's own readings must agree -- an exact served "
        "commit, every service's image?",
    ),
    "deploy.after_verified.name": ask(
        "Does anything run once this target's deploy is verified -- a tag, a "
        "fast-forward, a rebase of the next branch? Name each step. ⚠️ Nothing is "
        "an answer: the key is then omitted and nothing runs after it (§ 33).",
    ),
    "deploy.after_verified.command": ask(
        "Which whole command is that step? It may place the deployed commit and "
        "this target's choices (§ 33).",
    ),
    "deploy.after_verified.performed_by": ask(
        "Does the procedure run it, or does a person perform it and say so?",
    ),
    "deploy.figures.check": ask(
        "Does a check this target's verification runs report figures -- case "
        "counts, scores -- that the deploy's reply should carry? Which check? "
        "⚠️ Nothing is an answer: the key is then omitted and no figure is read "
        "(§ 33).",
    ),
    "deploy.figures.reads": ask(
        "Which command prints that check's figures, one `<name> <number>` per line?",
    ),
    "deploy.figures.names": ask(
        "Which figures is it expected to print? A named figure it does not print is "
        "reported as unread.",
    ),
    "deploy.figures.bounds.figure": ask(
        "Should any of those figures decide whether the check passed? ⛔ Asked "
        "because no figure decides anything unless it is bounded here (§ 33).",
    ),
    "deploy.figures.bounds.min": ask(
        "What is the least value that keeps the check's outcome?",
    ),
    "deploy.figures.bounds.max": ask(
        "And the greatest?",
    ),

    # --- § 34. The files that carry a version ------------------------------
    "release.carrier": ask(
        "Does any file here carry a version a release writes?",
    ),
    "release.files.path": ask(
        "Which file?",
    ),
    "release.files.kind": ask(
        "Is it a pattern to replace, or a changelog to insert an entry into?",
    ),
    "release.files.pattern": ask(
        "Which pattern matches the version in it?",
    ),
    "release.files.replace": ask(
        "What replaces it?",
    ),
    "release.files.optional": ask(
        "Is the file allowed to be missing?",
    ),
    "release.changelog_ci_owned": ask(
        "Does CI own the changelog here?",
    ),
    "release.publishes_packages": ask(
        "Does cutting a release publish a package? ⛔ Asked because a version "
        "spent on a registry is spent for ever, and the go is the person's.",
    ),
    "release.development.suffix": ask(
        "After a cut, should the files move on to a development version, so code "
        "developed after the release does not report itself as that release? "
        "What suffix marks one -- `-dev`, `-SNAPSHOT`? ⚠️ This block may be left "
        "out: leaving it out and answering no are the same answer, and a cut then "
        "writes the version cut and nothing after it. ⛔ Each pattern's `version` "
        "capture must then accept the suffix (§ 34).",
    ),
    "release.development.next": ask(
        "And where does the next version come from: handed in on every cut "
        "(`given`), or the released version with its major, minor or patch part "
        "incremented? A version handed in is written whatever this says (§ 34).",
    ),
    "release.announce.tag": ask(
        "Should a release also update what a visitor sees: a \"What's new\" section in the "
        "readme, fresh images, a release page? If so, how is the release's tag written, with "
        "`{version}` where the version goes? ⚠️ This block may be left out: leaving it out and "
        "answering no are the same answer, and a release then asks and writes nothing more (§ 34).",
    ),
    "release.announce.readme": ask(
        "Which file carries the \"What's new\" section? Leave it out for no section. ⛔ The file "
        "needs the pair of marker lines § 34 shows, where the section should stand.",
    ),
    "release.announce.images.command": ask(
        "Which command makes images of the released version, from a demo project or made-up data? "
        "Leave it out for no images. It writes them to `MJOLNIR_OUT` and prints "
        "`captured: <version>` (§ 34).",
    ),
    "release.announce.images.dir": ask(
        "And which directory are the images kept in?",
    ),
    "release.announce.page": ask(
        "Should a release page be published on the code host? ⛔ Nothing is made public before "
        "the person has seen the text and the images.",
    ),
    "release.announce.changelog": ask(
        "Which file is the changelog, where no file above is one -- as where CI writes it?",
    ),

    # --- § 35. The live data step a deploy performs ------------------------
    "deploy.live_data_step.backup.run": ask(
        "Which command dumps this target's live store -- or does this step take "
        "no backup at all? ⛔ Where it takes none, the answer is why, written as "
        "`backup.absent_reason` in place of both commands: the reason is quoted "
        "to whoever gives the go, and a go on that write has to say there is no "
        "backup (§ 35).",
    ),
    "deploy.live_data_step.backup.verify": ask(
        "And which command reads that dump back? ⛔ Asked as a key of its own "
        "because a dump nothing read is a backup on the strength of an exit "
        "status alone, and nothing says it can be restored (§ 35).",
    ),
    "deploy.live_data_step.preview.run": ask(
        "Is there a read-only command that prints the writes this deploy would "
        "make? ⚠️ Its output is shown in the go before the write, and it is never "
        "reported as a rehearsal: it runs nothing against the store (§ 35).",
    ),
    "deploy.live_data_step.preview.at": ask(
        "Does that command write its preview to a file rather than print it? "
        "Where it does, the go names that path rather than carrying the listing "
        "whole (§ 35).",
    ),
    "deploy.live_data_step.preview.nothing_pending_exit": ask(
        "Does that command exit with a status of its own, from 3 to 125, when "
        "nothing is pending? Where it does, that step's go is not asked when it "
        "exits so, and the write is recorded as a no-op. ⛔ A status and never a "
        "word of its output, which nothing reads, and never one a failure also "
        "exits with (§ 35).",
    ),
    "deploy.live_data_step.preview.nothing_pending_run": ask(
        "Or is there a command whose exit zero says nothing is pending, asked after "
        "the preview succeeds? Stated in place of the status above, never beside "
        "it. Any other exit reads as writes pending, and the go is asked (§ 35).",
    ),
    "deploy.live_data_step.rehearse": ask(
        "Does the write have a dry variant? ⚠️ An omitted one is reported as no "
        "rehearsal rather than as a clean one, so it is asked rather than left "
        "to the apply command's own flags.",
    ),
    "deploy.live_data_step.apply": ask(
        "Which command writes to the live store?",
    ),
    "deploy.live_data_step.apply_by": ask(
        "Who performs that write -- the procedure, or a person? ⛔ The project's "
        "own ruling about an act that cannot be undone, never inferred from the "
        "command's shape.",
    ),
    "deploy.live_data_step.name": ask(
        "Does this target perform more than one live data write? ⚠️ Where it "
        "does, each is a step of its own with a name -- the go, the reading and "
        "the report address one step by it -- and a target with one step names "
        "none (§ 35).",
    ),
    "deploy.live_data_step.order": ask(
        "Does the write happen before this target is invoked, or after it?",
    ),
    "deploy.live_data_step.sides.backup": ask(
        "Does the dump fall on a different side of the invocation from the "
        "write? ⛔ Never after it: a write is not reached before its own "
        "verified backup, and a placement that would is refused (§ 35).",
    ),
    "deploy.live_data_step.sides.preview": ask(
        "Does the preview fall on a different side of the invocation from the "
        "write? ⛔ Never after it, the go showing its output (§ 35).",
    ),
    "deploy.live_data_step.sides.rehearse": ask(
        "Does the rehearsal fall on a different side of the invocation from the "
        "write? ⛔ Never after it, the go being given on its output (§ 35).",
    ),
    "deploy.live_data_step.sides.apply": ask(
        "Does the write fall on a different side of the invocation from the "
        "dump? ⚠️ Omitted, it falls where the order above says (§ 35).",
    ),
    "deploy.live_data_step.record": ask(
        "Which command prints what has already been applied to this store, one "
        "path per line?",
    ),

    # --- § 37. The projects a billing period is assembled from -------------
    "billing.carrier": ask(
        "Is anybody invoiced for a period of hours assembled here? ⚠️ Asked "
        "apart from the day log above, which measures and records the hours: a "
        "project can record every day and bill nobody (§ 37).",
    ),
    "billing.projects": ask(
        "Which projects is a period assembled from -- the skills root of each, "
        "written absolutely? ⛔ Stated whole, this project's own root included "
        "where its hours are billed: § 37 implies nothing, and a root left out "
        "is hours nobody is charged for.",
    ),
    "billing.rates": ask(
        "And the rate per client? ⛔ Marked `# private` on the surface, so the "
        "question routes the value to § 28's untracked file and the tracked "
        "configuration states only that the key is answered there -- a rate and "
        "a client's name being the two values this toolkit holds nowhere.",
    ),

    # --- § 38. The documents a project holds to a checkable property --------
    "documents.carrier": ask(
        "Are this project's prose documents held to anything a machine can "
        "check? ⚠️ Answering no is a configuration rather than a gap: there is "
        "then no graph, and a reader asked what holds a document says nothing "
        "is stated rather than that the documents agree (§ 38).",
    ),
    "documents.files": ask(
        "Which files are the governed set, as globs from the code root? ⛔ A "
        "tracked file one of them matches and no row declares is a stop rather "
        "than a skip, so the globs are what decides how much new prose has to "
        "be placed deliberately. ⚠️ `*` stops at a separator here and `**` "
        "crosses one (§ 38).",
    ),
    "documents.entry_points": ask(
        "And which of them does a reader -- or a mechanism -- arrive at without "
        "any document naming it? ⛔ A list rather than one root, because a "
        "carrier a harness loads by name is named by no document; every other "
        "governed file has to be reachable from one of these (§ 38).",
    ),
    "documents.graph.document": ask(
        "One row per governed document: which document is this row about? ⛔ "
        "Every governed file needs one, and a document with no row sits outside "
        "the graph and is held by nothing (§ 38).",
    ),
    "documents.graph.named_as": ask(
        "And how does prose here name it -- by its path, or by something else? "
        "⚠️ Asked because the commonest answer is *something else*: a project "
        "that refers to its role carriers by slug has every edge in its graph "
        "read as dropped until it says so. Omit the key where the path is what "
        "gets written (§ 38).",
    ),
    "documents.graph.may_name": ask(
        "Which documents may this one's text name? ⛔ Held in **both** "
        "directions -- it may name only these and must name all of them -- and "
        "the three answers are different: a list, `[]` for a document that may "
        "name no other at all, and `null` for an edge this project does not "
        "enforce here (§ 38).",
    ),
    "documents.graph.derived_from": ask(
        "And which documents did its content flow in from? ⚠️ Recorded rather "
        "than enforced: this edge obliges no citation and is never compared with "
        "the text. What is held is that the record is complete and stays "
        "acyclic (§ 38).",
    ),
    "documents.forbidden.pattern": ask(
        "Which name or pattern may appear in none of them -- a module this "
        "project deleted, a word its own rules ban? ⚠️ Each entry states what "
        "keeps the forbidden thing stable, since a forbidding check is sound "
        "exactly there and nowhere else (§ 38).",
    ),
    "documents.forbidden.reason": ask(
        "What would its appearance mean? ⛔ Stated, because a refusal whose "
        "reason nobody wrote down is one nobody can tell a false refusal from "
        "(§ 38).",
    ),
    "documents.forbidden.stable_because": ask(
        "And what keeps that thing from being reworded into something else? ⛔ "
        "This is the whole soundness condition of the forbidding kind: a name "
        "that was renamed rather than removed still refers to something, and "
        "the check then refuses correct prose (§ 38).",
    ),
    "documents.forbidden.covers": ask(
        "Does it hold only some of the governed documents? Name them as globs, "
        "or omit the key and it holds every one. ⛔ A glob matching no governed "
        "document is a red, not a scope that holds nothing (§ 38).",
    ),
    "documents.forbidden.exempt.glob": ask(
        "Is any document allowed to carry it -- the one that defines the ban, "
        "say? Name it as a glob, or omit `exempt` where none is (§ 38).",
    ),
    "documents.forbidden.exempt.reason": ask(
        "And why may that document carry it? ⛔ Stated, because an exemption "
        "with no reason cannot be told from a check somebody switched off "
        "(§ 38).",
    ),
    "documents.quoted.sentence": ask(
        "Is any sentence quoted back at the document it came from? ⛔ This is "
        "the kind that does not work and it is admitted with a warning rather "
        "than refused: it goes red on an innocent reword and green when the "
        "claim is reworded into its opposite, so its green says nothing about "
        "the claim. Derive the property instead, where you can (§ 38).",
    ),
    "documents.quoted.document": ask(
        "And which document is it quoted against? ⛔ One the graph declares: a "
        "sentence quoted at a document outside the governed set is a check over "
        "a file nothing else here reads (§ 38).",
    ),
    "documents.exempt_targets": ask(
        "Does any document link to a file the build writes rather than the "
        "repository holds -- generated reference pages, a rendered site? ⛔ Every "
        "other relative link is held to a file the index carries and a heading "
        "that file has. Omit the key where there is none: omitted, nothing is "
        "exempt (§ 38).",
    ),
    "documents.copied_words": ask(
        "Should the run report sentences copied word for word between governed "
        "documents, and from how many words on? ⚠️ It is a report and refuses "
        "nothing: each run of at least that many shared words is printed with both "
        "places. Omit the key to turn it off (§ 38).",
    ),
    "documents.box_diagrams.held": ask(
        "Should diagrams drawn in box characters be held to their own alignment "
        "-- every corner, tee and cross meeting a line that reaches back, columns "
        "counted by display width? ⚠️ This block may be left out: leaving it out "
        "and answering no are the same answer, and either holds no diagram "
        "(§ 38).",
    ),
    "documents.box_diagrams.exempt.document": ask(
        "Is any diagram drawn this way on purpose -- reproducing a terminal's own "
        "output, say? Which document is it in? ⛔ One the graph declares (§ 38).",
    ),
    "documents.box_diagrams.exempt.block": ask(
        "Which block is it, as an expression its own text matches? ⛔ Never a line "
        "number, which every edit above the block moves; and an expression that "
        "matches no block is a red, since an exemption outliving its diagram "
        "covers whatever is drawn there next (§ 38).",
    ),
    "documents.box_diagrams.exempt.reason": ask(
        "And why is it exempt? ⛔ Stated, because an exemption whose reason nobody "
        "wrote down cannot be told from a misaligned diagram somebody silenced "
        "(§ 38).",
    ),
    "documents.budget.chars_per_token": ask(
        "Sizes are read against a budget and recommended, never refused: the "
        "always-loaded total always, and, where documents are governed, each skill, "
        "document or section above what you state. How many characters does one "
        "estimated token stand for? Four "
        "is the usual estimate for English prose (§ 38).",
    ),
    "documents.budget.classes.name": ask(
        "Which kinds of file are held to a size -- skill bodies, agent files, "
        "documents? Name each as a class: what is it called? ⛔ Unique: the run "
        "matches a class to its base by its name (§ 38).",
    ),
    "documents.budget.classes.files": ask(
        "Which tracked files does it hold, as globs relative to the code root? ⛔ A "
        "file two classes match is refused (§ 38).",
    ),
    "documents.budget.classes.lines": ask(
        "What is a whole file's target in lines, frontmatter excluded? Omit it where "
        "only the sections are held (§ 38).",
    ),
    "documents.budget.classes.tokens": ask(
        "And in estimated tokens? Omit it where only the sections are held (§ 38).",
    ),
    "documents.budget.classes.unit_lines": ask(
        "What is any one `##` or `###` section's target in lines, counting its own "
        "text down to the next heading at that depth or above? Omit it where no "
        "section is held (§ 38).",
    ),
    "documents.budget.classes.unit_tokens": ask(
        "And in estimated tokens? Omit it where no section is held (§ 38).",
    ),
    "documents.budget.baseline.file": ask(
        "Which files and sections are over their target today? Each is listed with a "
        "recommended ceiling at its size, which the run reports progress against and "
        "never refuses; `[]` where none is. Which file is over its target, relative to "
        "the code root (§ 38)?",
    ),
    "documents.budget.baseline.unit": ask(
        "Is it one section of that file rather than the whole of it? Name the "
        "section by its heading's anchor, without the `#`; omit it for the file "
        "(§ 38).",
    ),
    "documents.budget.baseline.lines": ask(
        "What is its ceiling in lines? Its size today (§ 38).",
    ),
    "documents.budget.baseline.tokens": ask(
        "And its ceiling in estimated tokens? Its size today (§ 38).",
    ),
    "documents.budget.reseed": skip(
        "Retired: a budget is a recommendation and nothing refuses a size, so there is "
        "nothing to re-seed. A stated value is still accepted and read by nothing (§ 38); "
        "setup writes none.",
    ),
    "documents.budget.always_loaded.frontmatter": ask(
        "The text every session is handed before any work is held to a total -- a "
        "`CLAUDE.md`, skill and agent descriptions, what a SessionStart hook prints -- "
        "and a configuration stating no ceiling for it is not written. "
        "`configure.py measure-always-loaded` proposes the whole block at the measured "
        "total. Which files' leading frontmatter is every session handed, as globs "
        "(§ 38)?",
    ),
    "documents.budget.always_loaded.rules": ask(
        "Which rules files does the harness load whole into every session -- `CLAUDE.md`, "
        "`AGENTS.md`, each `.claude/rules/` file with no `paths` frontmatter -- as globs? "
        "Each counts by its whole text, a file it `@`-imports included; `[]` where none "
        "is (§ 38).",
    ),
    "documents.budget.always_loaded.commands.command": ask(
        "Which commands print what every session is handed -- a hook run on a "
        "session's start? `[]` where none does. The command, run from the code "
        "root (§ 38).",
    ),
    "documents.budget.always_loaded.commands.input": ask(
        "What does it read on standard input -- the payload the harness hands a "
        "hook? Omit it where it reads nothing (§ 38).",
    ),
    "documents.budget.always_loaded.tokens": ask(
        "What is its ceiling in estimated tokens? The total today. A total above it "
        "is recommended and never refused (§ 38).",
    ),
    "documents.budget.always_loaded.target": ask(
        "And the total you are aiming for? It is printed beside the total and never "
        "refused (§ 38).",
    ),
    "documents.rules_files.ceiling": ask(
        "How many characters may one rules file hold -- a `CLAUDE.md`, an `AGENTS.md` -- with "
        "what it `@`-imports counted? Over it, no item is started until the file is split into "
        "files read on demand with no text lost. The harness's own limit follows the model's "
        "context window: it warns from 40,000 characters a file on a 200K window and from "
        "150,000 on a 1M one, so state the lower figure where sessions run on the smaller "
        "window. The size a file has today is no reason to raise it (§ 38).",
    ),
    "documents.rules_files.on_demand": ask(
        "And one rule scoped by `paths`, or one `CLAUDE.md` in a subdirectory, which the "
        "harness loads once a matching file is read? It cuts a longer one, so the session gets "
        "its start alone. A split of a rules file is held to it (§ 38).",
    ),

    # --- § 39. The specification corpus, and which copy of it governs -------
    "spec_corpus.carrier": ask(
        "Is this project's specification a tree in this repository, with a copy "
        "per version on each version's own branch? ⚠️ Answering no is a "
        "configuration rather than a gap, and a specification kept in a wiki or "
        "a document store is that no: it would be a port rather than a ref "
        "read. ⛔ The filing role then files normally and says that no corpus is "
        "configured — never that nothing contradicts the request (§ 39).",
    ),
    "spec_corpus.files": ask(
        "Which files are the corpus, as globs from the code root? ⚠️ `*` stops "
        "at a separator here and `**` crosses one, the same semantics the "
        "governed set above carries. ⛔ There is no root key: one would make "
        "every glob relative to a second thing, and the two spellings of a path "
        "would be free to disagree (§ 39).",
    ),
    "spec_corpus.load_bearing": ask(
        "And which of them are read **whole**? ⛔ The rest is matched on "
        "keywords from the request, so this is the part a reading may not miss. "
        "⚠️ `[]` is a real answer and means every document is reached by "
        "keyword — unlike the corpus itself, which may not be empty (§ 39).",
    ),
    "spec_corpus.grouping": ask(
        "Which of this project's groupings names the ref the corpus is read at? "
        "⛔ Asked only where several are carried: the one above resolves to a "
        "single entry, and the ref is that grouping's `ref_prefix` joined onto "
        "the value the item carries — no second key states a branch-naming "
        "scheme (§ 39, § 4.8).",
    ),
    "spec_corpus.while_working.roles": ask(
        "Besides the filing role, which always reads it, should the starting "
        "or implementing role read the copy that governs the item they hold? "
        "⚠️ Leaving both out is a real answer and keeps the corpus a filing "
        "read. ⛔ Where the starting role reads it, a contradiction between the "
        "item and the specification stops the start (§ 39).",
    ),
    "spec_corpus.while_working.files": ask(
        "Should those roles load less than the whole corpus, so the window is "
        "not filled? ⛔ A document is loaded only where it matches both these "
        "globs and the corpus's own, so this can narrow and never widen; "
        "leaving it out loads the whole corpus (§ 39).",
    ),

    # --- § 42. Whether the work is already built ---------------------------
    "built_check.points": ask(
        "Where should a role read the code to see whether an item's work is already "
        "built — when filing, when starting, when implementing? Unstated, it reads at "
        "none of them, which is how every role behaves today (§ 42).",
    ),
    "built_check.on_finding": ask(
        "When that reading finds the work built or partly built, should the role report "
        "it and carry on, or stop and ask you? Unstated, it reports. It never closes, "
        "reopens or rewrites an item itself (§ 42).",
    ),
    "approach_ask.asked": ask(
        "Should the implementing leg show you how it read the item and what it plans to "
        "change, and wait for your go, before it writes its first edit? Unstated, it asks "
        "nothing and starts writing once the item is claimed (§ 43).",
    ),
    "fit_check.runs": ask(
        "Before an item is filed, should the filing role judge the request against your "
        "design documents and the code, and ask you before filing one that conflicts with "
        "a decision you made? Unstated, it judges nothing and files as asked (§ 52).",
    ),
    "fit_check.sources": ask(
        "Which documents hold the project's design — rulings, a decision log, the "
        "specification it is built to — written as globs from the code root? "
        "Unstated, the step reads no document (§ 52).",
    ),
    "fit_check.corpus": ask(
        "Should that judgement also read the specification corpus, where you keep one? "
        "Unstated, it does not (§ 52).",
    ),
    "try_it.target": ask(
        "Which of your deploy targets that is not live stands a change up from its own tree? "
        "The review drives its plan against it, and before you are asked to verify a change by "
        "hand the procedure runs the steps on it and hands you them with what it saw. Name the "
        "target, or say none. Unstated, nothing is stood up: the review runs no plan item that "
        "needs a running change, and the ask says no target is configured (§ 53).",
    ),
    "try_it.services.name": ask(
        "Which services does that target stand up, and at what address does each answer, so "
        "the ask can say where the change is running? Where each tree runs its stack on ports "
        "of its own, name the services alone: the next question asks for the command that "
        "reads their addresses per tree (§ 53).",
    ),
    "try_it.services.address": skip(
        "Asked with `try_it.services.name`: the address is the second half of the same answer.",
    ),
    "try_it.steps.name": ask(
        "Are there steps every run should include whatever the change, such as a health "
        "check? Each has a name, a kind (read, write, refusal or edge), the command and what "
        "it should answer. Unstated, only the change's own steps run (§ 53).",
    ),
    "try_it.steps.kind": skip(
        "Asked with `try_it.steps.name`, whose answer gives each step's kind.",
    ),
    "try_it.steps.command": skip(
        "Asked with `try_it.steps.name`, whose answer gives each step's command.",
    ),
    "try_it.steps.expected": skip(
        "Asked with `try_it.steps.name`, whose answer gives what each step should answer.",
    ),
    "try_it.addresses": ask(
        "Does each tree run its stack on ports of its own? If so, which command prints, for the "
        "tree named in MJOLNIR_TREE, each service's name, a tab and the address it answers on "
        "there? Stated, it is the one source of every address and each service is named alone. "
        "Unstated, each service's address is read as you wrote it, whatever tree runs (§ 53).",
    ),

    # --- § 58. The batch a person is asked to QA ---------------------------
    "qa_batch.asked": ask(
        "Once enough work has landed, should you be asked to QA it as a batch, with a "
        "checklist built from the items and your verdict recorded on each? Unstated, nobody "
        "is asked and landed work is looked at per item or not at all (§ 58).",
    ),
    "qa_batch.since": ask(
        "From which commit or tag should landed work be counted? Nothing at or before it is "
        "ever in a batch, so you are not asked about history (§ 58).",
    ),
    "qa_batch.closes_alone.labels": ask(
        "Which kinds of item are a batch on their own, such as a feature? Name the labels. "
        "Unstated, no kind closes a batch by itself (§ 58).",
    ),
    "qa_batch.closes_alone.changed_lines": ask(
        "How large does one item's change have to be, in lines added plus lines deleted, to "
        "be a batch on its own? Unstated, no size does (§ 58).",
    ),
    "qa_batch.bound.items": ask(
        "How many smaller landed items make a batch? Unstated, no count closes one (§ 58).",
    ),
    "qa_batch.bound.changed_lines": ask(
        "What total size of landed changes, in lines added plus lines deleted, makes a "
        "batch? Unstated, no total closes one (§ 58).",
    ),

    "performance.targets.name": ask(
        "Is there a figure a change must not push past a limit, such as a response time, memory, "
        "a start-up time or a size? For each: what you call it, the command that prints it as "
        "`<figure> <number>`, the lowest or highest value that meets it, which files make a "
        "change its business, and whether a miss is only shown at the merge or holds it. The "
        "limit is yours: none is proposed. Unstated, no figure is held (§ 60).",
    ),
    "performance.targets.command": skip(
        "Asked with `performance.targets.name`, whose answer gives the command that prints the figure.",
    ),
    "performance.targets.figure": skip(
        "Asked with `performance.targets.name`, whose answer gives the word the figure is printed under.",
    ),
    "performance.targets.min": skip(
        "Asked with `performance.targets.name`, whose answer gives the lowest value that meets the target, or none.",
    ),
    "performance.targets.max": skip(
        "Asked with `performance.targets.name`, whose answer gives the highest value that meets the target, or none.",
    ),
    "performance.targets.paths": skip(
        "Asked with `performance.targets.name`, whose answer says which files make a change this target's business, or none.",
    ),
    "performance.targets.on_miss": skip(
        "Asked with `performance.targets.name`, whose answer says whether a miss is only shown or holds the merge.",
    ),
    "performance.targets.timeout_minutes": skip(
        "Asked with `performance.targets.name`, whose answer says how long one run may take, where 10 minutes is not enough.",
    ),
    "performance.targets.workflow": skip(
        "Asked with `performance.targets.name`, whose answer names the host run that measures it, where one does.",
    ),
    "performance.targets.against": skip(
        "Asked with `performance.targets.name`, whose answer names the running environment the command needs, where it needs one.",
    ),
    "performance.targets.code_root": skip(
        "Asked with `performance.targets.name`, whose answer names the repository it is measured in, where there are several.",
    ),

    "product_documents.files": ask(
        "Which documents say what this project does now, such as its README and its guides, as "
        "globs from the code root? A change that makes one of them wrong corrects it before its "
        "pull request is opened, and the review reads them again. Leave out records of past "
        "decisions and changelogs. With no list, each change searches the project for them (§ 62).",
    ),

    # --- § 54. The static type check ---------------------------------------
    "type_check.carrier": ask(
        "Is the code mjolnir runs here (your commands' scripts, skills and hooks) held "
        "to a static type checker? ⛔ Wherever your configuration calls Python, leaving "
        "this unstated is refused. Saying no is an opt-out you give a reason for (§ 54).",
    ),
    "type_check.checkers.language": ask(
        "Which language does this checker cover? One entry per language (§ 54).",
    ),
    "type_check.checkers.command": ask(
        "Which command checks it? It runs at the code root, its exit status is the "
        "verdict, and it changes nothing (§ 54).",
    ),
    "type_check.checkers.paths": ask(
        "Which paths does that command cover, relative to the code root (§ 54)?",
    ),
    "type_check.baseline": ask(
        "Should the files the checker fails on today be baselined, so the check can be "
        "turned on before they are fixed? A baselined file may keep failing and nothing "
        "else may start to; the list only shrinks, and the key goes once it is empty. "
        "`type_check.py seed` proposes the list from the checker's own run (§ 54).",
    ),
    "practices.sources": ask(
        "Which documents say how this project's software is written — conventions, an "
        "architecture record, a style decision log — written as globs from the code "
        "root? The implementing role reads them before its first edit and the review "
        "reads the design against them. Unstated, it reads none (§ 59).",
    ),
    "practices.record": ask(
        "Which file in the repository should your preferences on how things are built, "
        "your design corrections and the practices a lookup established be written into, "
        "so the next item reads them? Unstated, the project keeps no record, and a "
        "preference or a correction is only reported (§ 59).",
    ),
    "practices.lookup": ask(
        "Where your documents state no practice for what an item touches, should the "
        "role look the established practice up on the web, as a general question that "
        "names nothing of the item or the project? Unstated, it does; `never` turns "
        "it off (§ 59).",
    ),

    # --- § 57. The level a role runs at ------------------------------------
    "levels.composing.model": ask(
        "Which model should items and specifications be composed on? Unstated, "
        "`opus`: where the session is on a lower model family, the role first asks your "
        "go for that higher family, then drafts the bodies in an agent it dispatches on "
        "`opus`, and never asks you to switch. "
        "⚠️ That default costs more per run than the session's own setting may. "
        "`strongest` dispatches on the top model family instead, a higher price class, "
        "and `inherit` composes at the session's level (§ 57).",
    ),
    "levels.composing.effort": ask(
        "At which reasoning effort should items and specifications be composed? "
        "Unstated, `high`: a session below it drafts in an agent dispatched at `high`. "
        "`inherit` composes at the session's level (§ 57).",
    ),
    "levels.stated.role": ask(
        "Should any other role, or any agent the toolkit ships, run at a model or an "
        "effort of its own, higher or lower than the session's? Each entry names one "
        "role or one agent and the level. Unstated, a role runs at the session's and "
        "each shipped agent at its default row, which the proposal writes out (§ 57).",
    ),
    "levels.stated.agent": skip(
        "Asked with `levels.stated.role`: an entry names a role or an agent.",
    ),
    "levels.stated.model": skip(
        "Asked with `levels.stated.role`, whose answer gives each entry's model.",
    ),
    "levels.stated.effort": skip(
        "Asked with `levels.stated.role`, whose answer gives each entry's effort.",
    ),
    "levels.stated.part": skip(
        "Asked with `levels.stated.role`: an entry for implement's edits names the part.",
    ),
    "levels.stated.fixed": skip(
        "Asked with `levels.stated.role`: an entry for the planner or the critic is marked "
        "fixed where no change's radius should move it.",
    ),
    "levels.radius.mode": ask(
        "Should the effort of planning and review follow how much a change can break? With "
        "`read`, a change few files depend on is planned one effort step lower, and one that "
        "touches a path you name, or a file many others name, is planned and reviewed one step "
        "higher, with at least two reviewing agents on its diff. Where the project has an "
        "end-to-end suite, a larger change also runs more of its scenarios before its pull "
        "request opens, up to all of them, and a paid run is still asked about first. That costs "
        "less on small changes and more on risky ones. With `none`, or a stated reason, every change is "
        "planned and reviewed at the same level (§ 57).",
    ),
    "levels.radius.guarded": ask(
        "Which paths does a mistake let something through on — a login, a permission, a "
        "payment check, a merge guard — written as globs from the repository's top? A change "
        "touching one is always read as large. `[]` where there is none (§ 57).",
    ),
    "levels.radius.irreversible": ask(
        "Which paths do something that cannot be taken back once it runs — a release, a "
        "migration, a write to live data — written as globs from the repository's top? A change "
        "touching one is always read as large. `[]` where there is none (§ 57).",
    ),
    "levels.radius.uncounted": ask(
        "Which files name others and are named by them with nothing running on it, such as a "
        "changelog or an index of documents? They are no file's dependents, and what names them "
        "is not read. Unstated, every tracked file is counted (§ 57).",
    ),
    "levels.radius.dependents.small": ask(
        "At how many files naming it, at most, is a changed file still small? Unstated, 5 "
        "(§ 57).",
    ),
    "levels.radius.dependents.large": ask(
        "From how many files naming it is a changed file large? Unstated, 20 (§ 57).",
    ),

    # --- § 46. The settings a verified loop reads --------------------------
    "contract.scope": ask(
        "Should criteria be written before the work begins — for each item, or for "
        "a whole sprint, milestone or version as well? Unstated, none are: the item's "
        "own acceptance condition is the only statement of what done means. With "
        "`item`, each item's criteria ledger is opened from its acceptance condition "
        "before its first edit; with `grouping`, each value of the grouping also keeps "
        "criteria you agree to before its items are filed (§ 46, § 51).",
    ),
    "contract.grouping": ask(
        "Which of this project's groupings are those criteria written for? ⛔ Asked "
        "only where the scope is a grouping; the single form is named `grouping` "
        "(§ 46, § 4.8).",
    ),
    "critics": ask(
        "How many reviewing agents should read each change's diff, side by side? Unstated, "
        "one. Each one more costs another whole reading (§ 45).",
    ),
    "qa_passes": ask(
        "How many QA critic passes may refuse on one commit before the reviewing role "
        "stops and asks you whether to keep going or to carry the open findings to the "
        "merge ask? Unstated, three (§ 46, § 48).",
    ),
    "goal.source": ask(
        "What is the goal a failed reading is counted against: the item's acceptance "
        "condition alone, or a figure a command prints beside it? Unstated, the "
        "condition (§ 46).",
    ),
    "goal.metric": ask(
        "Which command prints that figure, exiting zero once it meets its target and "
        "non-zero while it is short? ⛔ Asked only where the goal is a metric (§ 46).",
    ),
    "goal.budget": ask(
        "How many times may a failed reading send the work back to be implemented "
        "again before it stops for you? Unstated, three. The count survives a new "
        "session, so it bounds the item and not one window (§ 46, § The loop).",
    ),
    "goal.on_spent": ask(
        "When that budget is spent, should the route stop and report, or ask you "
        "what to do with the options named? Unstated, it stops. "
        + UNREAD_NOTE,
    ),
    "orchestration.research": ask(
        "Should an item's research — the duplicate search, the specification, the "
        "built check, the code reading — be handed to read-only workers, for large "
        "items or for every item? Unstated, it runs in the role's own window. A web "
        "reader for an item's research runs only when you ask for one on an invocation "
        "(§ 47); the practice lookup is `practices.lookup`'s (§ 59).",
    ),
    "orchestration.item": ask(
        "Should the session holding an item run its legs end to end as one "
        "pipeline, through subagents or a workflow, stopping at the merge ask? "
        "Unstated, each leg enters the next in the session holding the item. A "
        "workflow needs the optional second plugin, mjolnir-orchestration, installed "
        "beside this one (§ 50).",
    ),
    "orchestration.attempts": ask(
        "Where a pipeline runs, how many implementations of an item should it run side "
        "by side, graded by the item's criteria ledger, the best one kept? Each one "
        "spends a whole implementing leg. Unstated, one. An item keeping no ledger runs "
        "one whatever is stated (§ 50).",
    ),
    "orchestration.milestone": ask(
        "Should a grouping's items be run together as a set, through a chain of "
        "workflows that stops at every ask? Unstated, items are started one at a "
        "time from the ordering. `workflow` needs the optional second plugin, "
        "mjolnir-orchestration, and a grouping this project carries; deploys, "
        "releases and acceptance stay yours either way (§ 51).",
    ),
    "orchestration.width": ask(
        "Where a grouping runs as a set, how many item pipelines should run side by "
        "side? Each one is a session's worth of host requests, and several at once "
        "have drained the hourly limit before. Unstated, one (§ 51).",
    ),
    "merge.mode": ask(
        "Who merges a change? Unstated (`ask`), the session merges once you say go. "
        "`auto_when_proven` merges without asking once the checks are green, the end-to-end "
        "scenarios have passed where the project has them, and an independent critic has read "
        "the evidence; anything short of that is asked about (§ 49). It needs a criteria ledger "
        "per item (`contract.scope: item` or `grouping`), and a project keeping none is asked "
        "about each merge. `person_on_host` leaves every merge to "
        "you on the code host: the session waits for your merge up to a stated bound, and "
        "once the host reports it merged the tree is released (§ The loop → A merge a "
        "person makes on the host).",
    ),
    "merge.tiers.name": ask(
        "Should only some changes be allowed to merge without the ask, by path and size? If "
        "so, what is each such tier called? The name is what the record of such a merge "
        "carries. ⛔ An optional limit, asked only where merges are admitted without the ask: "
        "with no tier, any proven change is admitted (§ 49).",
    ),
    "merge.tiers.paths": ask(
        "Which globs must every path a change in that tier touches match, read from the "
        "repository's top? `*` stays within a directory and `**` crosses them (§ 49).",
    ),
    "merge.tiers.max_changed_lines": ask(
        "How many lines may a change in that tier add and delete together (§ 49)?",
    ),
    "merge.tiers.max_deleted_lines": ask(
        "How many lines may a change in that tier delete, a removed file's counting "
        "(§ 49)?",
    ),

    # --- § 5. An item filed with its questions open ------------------------
    "open_questions.mode": ask(
        "When a request leaves a question open that only its author can answer, "
        "should the filing role ask and file nothing until it is answered, or file "
        "the item at once carrying the questions and the gate's `label_absent` "
        "mark? Unstated, it asks. ⛔ Filing marked needs exactly one "
        "`label_absent` check in the readiness list, whose label is the mark (§ 5).",
    ),
    "open_questions.written_on": ask(
        "Where on the item should those questions be written: in a comment after "
        "it is created, or in its body under a heading of its own? Unstated, a "
        "comment (§ 5).",
    ),
    "open_questions.heading": ask(
        "Which heading should the open questions sit under in the body, in the "
        "item's own language? ⛔ Asked only where they go in the body, and refused "
        "where they go in a comment (§ 5).",
    ),

    # --- § 41. What a deployed item is judged against ----------------------
    "verify.carrier": ask(
        "Does anybody judge a deployed item against its own criteria here? ⚠️ "
        "Asked apart from the deploy above: a project can deploy every day and "
        "judge nothing through the procedure, and ⛔ a ladder with no accepted "
        "state in it has nowhere for a verdict to go (§ 41).",
    ),
    "verify.identity.*": ask(
        "For this target, which command prints the commit it serves? ⛔ Read off "
        "a file inside the running target -- never an artefact digest, which a "
        "reproducible build makes identical from another commit, and never the "
        "integration branch, which runs ahead of every target (§ 41).",
    ),
    "verify.baseline.ref": ask(
        "Which ref does the comparison call `before`?",
    ),
    "verify.baseline.harness": ask(
        "And which path are both sides built under? ⛔ A durable one: a "
        "comparison whose two sides are gone cannot be re-read when somebody "
        "disputes it, and the dispute is the only reason it was built (§ 41).",
    ),
    "verify.breakpoints": ask(
        "Which widths may a handover name? ⛔ Widths and never device-class "
        "names -- a name reads like one and is not one. `[]` is the answer for a "
        "project whose handover says nothing about geometry (§ 41).",
    ),
    "verify.browser.*.launch": ask(
        "For this target, which command drives a browser and writes one "
        "screenshot? It is handed MJOLNIR_ORIGIN, MJOLNIR_WIDTH and MJOLNIR_OUT "
        "through its environment, and answers the target's gate itself (§ 41). "
        "Left unstated, the target has no browser reading.",
    ),
    "verify.browser.*.origin": ask(
        "Which origin are its readings taken on? ⚠️ Where the platform gives the "
        "frontend several hostnames, the one the target allows (§ 41).",
    ),
    "verify.browser.*.allowed": ask(
        "Which command prints the origins the target itself allows, one per "
        "line? ⛔ Read off the running target's own configuration: an origin it "
        "does not allow is refused before any reading is taken (§ 41).",
    ),
    "verify.browser.*.gate.credential": ask(
        "Where the target has a gate, which environment variable holds its "
        "credential? ⛔ The variable's name and never its value (§ 14, § 41).",
    ),
}


# --- the key inventory, derived ---------------------------------------------


def normalized(path: str) -> str:
    """One declared path with each project-chosen segment replaced by `*`.

    ⛔ Applied to the path's own *prefix* at each segment rather than to the
    whole: `roots.code.app.command_roots.api-service.path` has two chosen names
    at different depths, and a pattern matched against the full path could only
    reach the outermost.
    """
    out: list[str] = []
    for segment in path.split("."):
        prefix = ".".join(out)
        out.append(
            "*" if any(fnmatch.fnmatch(prefix, known) for known in COLLECTIONS)
            else segment
        )
    return ".".join(out)


# A list entry's own opening key, which the reader beside this module
# deliberately does not yield: `_walk_keys` skips a `- ` line because an entry is
# not a key. ⛔ Read here rather than there, and that is a **new** reading rather
# than a second copy of one -- the reader's rule is about what a *project* must
# write, and these keys are written once per entry rather than once per file.
#
# ⚠️ Measured, which is why it is here at all: nine keys of the surface are
# written this way -- `host.checks.workflow` and `test_tiers.tiers.tier` among
# them -- and every one of them was invisible to a coverage walk taken off
# `declared` alone. A question set that missed them would be a question set a
# project could answer in full and still have an unwritable configuration.
ENTRY_LINE = re.compile(r"^(?P<indent>\s*)-\s+(?P<key>[A-Za-z_][\w-]*):")
KEY_LINE = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z_][\w-]*):")


def walk(surface_text: str) -> Iterator[tuple[str, str]]:
    """Yield `(the normalized path, the section it is stated under)` in file order.

    The walk is the reader's own -- indentation is the nesting -- and the one
    difference is which lines yield a path: a `- key:` line names the first key
    of an entry of whatever list it sits in, so its path is the enclosing keys
    plus its own, and a plain `key:` line yields its own path as the reader
    already reads it.

    ⛔ **One pass over both shapes**, rather than two walks joined afterwards.
    Document order is what the question set is put in, and two walks concatenated
    would put every entry's opening key after every other question -- so a
    project would be asked which command a check mirrors before being asked
    whether it has any checks at all.
    """
    for heading, block in config._fences(surface_text):
        stack: list[tuple[int, str]] = []
        for line in block.splitlines():
            entry = ENTRY_LINE.match(line)
            if entry:
                indent = len(entry.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                path = ".".join([key for _, key in stack] + [entry.group("key")])
                yield normalized(path), heading
                continue
            key = KEY_LINE.match(line)
            if key:
                indent = len(key.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                stack.append((indent, key.group("key")))
                yield normalized(".".join(name for _, name in stack)), heading


def entry_keys(surface_text: str) -> dict[str, str]:
    """`the entry's opening key path -> the section it is stated under`."""
    found: dict[str, str] = {}
    for heading, block in config._fences(surface_text):
        stack: list[tuple[int, str]] = []
        for line in block.splitlines():
            entry = ENTRY_LINE.match(line)
            if entry:
                indent = len(entry.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                path = ".".join([key for _, key in stack] + [entry.group("key")])
                found.setdefault(normalized(path), heading)
                continue
            key = KEY_LINE.match(line)
            if key:
                indent = len(key.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                stack.append((indent, key.group("key")))
    return found


# A top-level key of a configuration: a `key:` line at the very start of a
# fenced line. ⛔ The **unindented** ones alone, and that is not a shortcut. The
# surface shows several facets in a fence that opens at an indent -- § 4.1's
# branch prefixes, § 4.2's status fields, § 5's predicate -- so a walk reading
# those as top-level keys would ask a project for a `check:` block at the head of
# its file, which no configuration has and the reader refuses.
#
# ⚠️ The same derivation the single-source gate takes over the configurations it
# holds, so the set this module writes and the set that gate requires are read
# off one statement rather than two.
TOP_LEVEL = re.compile(r"^(?P<key>[a-z_][a-z0-9_]*):")


def blocks(surface_text: str) -> list[str]:
    """Every top-level key a configuration carries, in the surface's own order."""
    seen: list[str] = []
    for _heading, block in config._fences(surface_text):
        for line in block.splitlines():
            found = TOP_LEVEL.match(line)
            if found and found.group("key") not in seen:
                seen.append(found.group("key"))
    return seen


def inventory(surface_text: str) -> dict[str, str]:
    """Every key the surface declares that a project writes a value for.

    ⛔ Derived whole, and the two things taken out of it are rules rather than a
    list: a path with declared children is a **block** and carries no value of
    its own, and a facet's own absence record is covered by its `carrier`
    question. ⚠️ `the normalized path -> the section it is stated under`, so a
    question can cite the section the key is stated in without this module
    carrying a section list.
    """
    sections: dict[str, str] = {}
    for path, heading in walk(surface_text):
        sections.setdefault(path, heading)
    children = {path.rsplit(".", 1)[0] for path in sections if "." in path}
    return {
        path: heading
        for path, heading in sections.items()
        if path not in children and path.rsplit(".", 1)[-1] not in RECORD_LEAVES
    }


def coverage(surface_text: str) -> list[str]:
    """What this module's table and the surface disagree about.

    ⛔ Both directions, and the second is not decoration: a key the table names
    and the surface no longer declares is a question about a facet that is gone,
    and the project it is put to answers it into a configuration the reader
    refuses. Measured while this module was being written -- one such entry,
    carrying a question nobody could act on.
    """
    declared = inventory(surface_text)
    problems = []
    for path in sorted(set(declared) - set(ANSWERED_BY)):
        problems.append(
            f"{path}: the surface declares it under § {declared[path]} and this "
            "module places it in none of detected, asked or deliberately not "
            "asked. A facet the surface states and `setup` never reaches is a bug "
            "here rather than a facet a project hand-writes."
        )
    for path in sorted(set(ANSWERED_BY) - set(declared)):
        problems.append(
            f"{path}: this module answers it and the surface declares no such "
            "key. A question about a facet that is gone is one a project cannot "
            "answer into a configuration the reader accepts."
        )
    return problems


# --- the other direction: what a configuration carries and nothing declares --
#
# `coverage` holds this module's questions to the surface; `undeclared` holds a
# project's configuration to it, which is the same comparison run against what a
# file carries. ⛔ Read off the fences as YAML rather than by line, because the
# surface states most entries in flow form -- `- { check: …, stop: … }` -- whose
# keys no line walk reaches, and a key the walk cannot see is a key every project
# writing it would be reported for.

# A segment the surface writes as a placeholder, `<the client an invocation
# names>`: the project chooses the key, so it is matched as `*`.
CHOSEN_SEGMENT = re.compile(r"^<.*>$")


def _collection_patterns() -> set[str]:
    """`COLLECTIONS`, each also at the path a configuration writes it at."""
    return set(COLLECTIONS) | {absolute(known) for known in COLLECTIONS}


def _shape(parts: Sequence[str], patterns: set[str]) -> str:
    """A path with every project-chosen segment written as `*`."""
    out: list[str] = []
    for segment in parts:
        prefix = ".".join(out)
        chosen = CHOSEN_SEGMENT.match(segment) or any(
            fnmatch.fnmatch(prefix, known) for known in patterns
        )
        out.append("*" if chosen else segment)
    return ".".join(out)


def _mapping_paths(node: Value, keys: tuple[str, ...] = ()) -> Iterator[tuple[str, ...]]:
    """Every key path a parsed block states, a list's entries read as one entry."""
    if isinstance(node, dict):
        for key, value in node.items():
            here = keys + (str(key),)
            yield here
            yield from _mapping_paths(value, here)
    elif isinstance(node, list):
        for item in node:
            yield from _mapping_paths(item, keys)


# What `declared_shapes` and `scopes` read, kept per surface text: each is read
# once per question and the surface does not change within a run. ⚠️ Bounded, as
# the cache it replaces was, so a suite planting surfaces does not keep them all.
_REMEMBERED = 4
_T = TypeVar("_T")
_SHAPES: dict[str, tuple[frozenset[str], frozenset[str]]] = {}
_SCOPES: dict[str, dict[str, list[tuple[str, str] | None]]] = {}


def _remember(cache: dict[str, _T], key: str, value: _T) -> _T:
    """`value`, kept in `cache` under `key`, the oldest entry dropped past the bound."""
    while len(cache) >= _REMEMBERED:
        del cache[next(iter(cache))]
    cache[key] = value
    return value


def declared_shapes(surface_text: str) -> tuple[frozenset[str], frozenset[str]]:
    """(the paths the surface declares from a configuration's head, the paths it
    declares relative to a block it does not name).

    ⛔ A fence that opens at an indent shows one facet of a larger key, and
    nothing in it says which. Its paths are therefore kept apart and matched as
    the *tail* of a configured path whose head is itself declared, which is the
    half a check written against the absolute set alone reports as a stray. ⚠️
    Where `ANCHORS` does name the block, the path is placed there as well.
    """
    if surface_text in _SHAPES:
        return _SHAPES[surface_text]
    patterns = _collection_patterns()
    head: set[str] = set()
    tail: set[str] = set()
    for _heading, block in config._fences(surface_text):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        try:
            node = _loaded(textwrap.dedent(block))
        except yaml.YAMLError:
            node = None
        if isinstance(node, (dict, list)):
            found = {_shape(path, patterns) for path in _mapping_paths(node)}
        else:
            # A fence YAML cannot read still declares what its lines state.
            found = {
                _shape(path.split("."), patterns)
                for path, _ in walk(f"```yaml\n{block}\n```")
            }
        if lines[0][:1].isspace():
            tail |= found
            head |= {absolute(path) for path in found if path.split(".")[0] in ANCHORS}
        else:
            head |= found
    return _remember(_SHAPES, surface_text, (frozenset(head), frozenset(tail)))


def undeclared(surface_text: str, data: Value, facts: Facts | None = None) -> list[str]:
    """Every key `data` carries that the surface declares nowhere, at any depth.

    ⛔ Reported, never refused, and what answers for a key no fence states at its
    own path is that section's table -- performed by `known` below and stated
    nowhere else. The paths come back in the configuration's own spelling, a list
    entry by its index, so the report names the key a person would edit.
    """
    facts = facts if facts is not None else config.surface_facts(surface_text)
    head, tail = declared_shapes(surface_text)
    patterns = _collection_patterns()
    per_root = set(facts.get("per_root") or ())
    single_grouping = set(config._grouping_keys(facts))
    # Whether § 4.8's facet is the collection is the reader's own test, and
    # only then is a block under it a named grouping: in the single form a
    # block whose keys merely match the single form's is a stray.
    try:
        named_groupings = isinstance(data, dict) and config._groupings(data, facts)[1]
    except ConfigError:
        named_groupings = False

    answered: dict[tuple[str, ...], bool] = {}

    def known(parts: tuple[str, ...]) -> bool:
        if parts not in answered:
            answered[parts] = reads_as_known(parts)
        return answered[parts]

    def reads_as_known(parts: tuple[str, ...]) -> bool:
        shape = _shape(parts, patterns)
        if shape in head:
            return True
        if len(parts) > 3 and parts[:2] == ("roots", "code") and parts[3] in per_root:
            return known(parts[3:])
        # ⛔ And the other way: a per-root block written at the top level is the
        # single form's own spelling of it, which the reader resolves as that
        # root's -- so a block the surface shows only inside § 1's entry is
        # declared here too. Without this the report called `command_roots` and
        # `code_root_runs_nothing` undeclared beside the single form while the
        # reader was resolving every command through them.
        if parts[0] in per_root and _shape(("roots", "code", "*") + parts, patterns) in head:
            return True
        if (named_groupings and len(parts) > 3 and parts[:2] == ("work_item", "grouping")
                and parts[2] not in single_grouping):
            return known(parts[:2] + parts[3:])
        # An entry of a collection the surface declares, where it shows the
        # collection with no entry at all -- `rates: {}`, or a placeholder.
        if (len(parts) > 1 and shape.endswith(".*")
                and any(fnmatch.fnmatch(".".join(shape.split(".")[:-1]), known_)
                        for known_ in patterns)
                and known(parts[:-1])):
            return True
        if parts[-1] in RECORD_LEAVES and len(parts) > 1 and known(parts[:-1]):
            return True
        return any(
            _shape(parts[at:], patterns) in tail and known(parts[:at])
            for at in range(1, len(parts))
        )

    found: list[str] = []

    def visit(node: Value, parts: tuple[str, ...], spelled: str) -> None:
        if isinstance(node, list):
            for index, item in enumerate(node):
                visit(item, parts, f"{spelled}[{index}]")
            return
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            here = parts + (str(key),)
            said = f"{spelled}.{key}" if spelled else str(key)
            named_grouping = (
                named_groupings and here[:2] == ("work_item", "grouping") and len(here) == 3
                and here[2] not in single_grouping and isinstance(value, dict)
            )
            if not (named_grouping or known(here)):
                found.append(said)
                continue
            visit(value, here, said)

    visit(data, (), "")
    return found


# --- the shapes this module answers in --------------------------------------


class Question(TypedDict):
    """One question `questions` puts, carrying what the surface states about its key."""

    key: str
    section: str
    question: str
    detected_by: str | None
    menu: Value | Sequence[Value]
    menu_from: str | None
    default: Value
    has_default: bool
    offered: Value
    required: bool
    required_when: list[str]
    private: bool
    absent_case: str | None


class _ReadingBase(TypedDict):
    reading: str
    answer: str
    because: str


class Reading(_ReadingBase, total=False):
    """One reading the interrogation took, and what it answered."""

    workflows: list[Block]
    vocabularies: Value


class Interrogation(TypedDict):
    """What `interrogate` read: the detected values kept apart from the menus."""

    code_root: str
    detected: dict[str, Value]
    menus: dict[str, Value]
    report: list[Reading]


class _WrittenBase(TypedDict):
    skills_root: str
    configuration: str
    holds: bool
    written: list[str]
    changed: list[str]
    report: list[str]


class Written(_WrittenBase, total=False):
    """What `write` did, and every reason it did not."""

    unanswered: bool


class Unmarked(TypedDict):
    """What `unmark` did."""

    holds: bool
    report: list[str]


class State(TypedDict):
    """The state this project is in, as `state` reports it."""

    skills_root: str
    configured: bool
    marked: bool
    code_root: str
    interrogation: list[Reading]
    detected: dict[str, Value]
    questions_standing: int
    keys_in_the_surface: int
    coverage: list[str]
    shortfall: list[str]
    report: list[str]


# --- the question set -------------------------------------------------------


def _at(data: Value, path: str) -> Value:
    """The value a nested answers block states at a dotted path, or `None`.

    ⚠️ A collection's `*` matches whatever key the project chose, so a path
    through one answers *whether any entry states it* rather than which: the
    question is asked per entry and what this reports is whether the entry's
    question has been reached at all.
    """
    if not isinstance(data, dict):
        return None
    head, _, rest = path.partition(".")
    if head == "*":
        for value in data.values():
            found = _at(value, rest) if rest else value
            if found is not None:
                return found
        return None
    if isinstance(data, list):  # pragma: no cover -- guarded by the caller
        return None
    found = data.get(head)
    if not rest:
        return found
    if isinstance(found, list):
        for member in found:
            reached = _at(member, rest)
            if reached is not None:
                return reached
        return None
    return _at(found, rest)


def questions(
    surface_text: str,
    answers: Block | None = None,
    detected: dict[str, Value] | None = None,
    menus: dict[str, Value] | None = None,
) -> list[Question]:
    """Every question this project is asked, in the surface's own order.

    Each carries what the surface states about the key and nothing this module
    decided: the menu where the surface states a closed set, the default where it
    marks one, whether the key is required and under which condition, and whether
    its value is one a repository may not hold.

    ⛔ A question whose key the interrogation answered is **dropped** rather than
    put with a suggestion, and a question whose key an answers block already
    carries is dropped too: *detect what is detectable, ask the rest* is the rule,
    and a run that re-asked what it had just read would be asking a person to
    confirm a reading they have no way to check.
    """
    facts = config.surface_facts(surface_text)
    declared = inventory(surface_text)
    detected = detected or {}
    menus = menus or {}
    repo = detected.get("host.repo") or _at(answers or {}, "host.repo")
    suggested = {normalized(key): value for key, value in facts["suggested"].items()}
    out: list[Question] = []
    for path in _in_surface_order(surface_text, declared):
        answer = ANSWERED_BY[path]
        if answer.how == NOT_ASKED:
            continue
        if answer.how == DETECTED and path in detected:
            continue
        if answers is not None and _at(answers, path) is not None:
            continue
        if answers is not None and _decided(surface_text, facts, answers, path):
            continue
        # ⛔ **A key a configured project left unset has been answered**, and the
        # answer is that it states none. The surface's own rule -- a key carrying
        # neither requiredness marker is legitimately unset -- so a re-run that
        # put the question again would ask a project to re-decide every optional
        # key in the file it already wrote. ⚠️ Read off the block the key sits in
        # rather than off the key: a project that wrote `day_log:` and no
        # `extra_exclusions` has addressed that facet, while one that wrote no
        # `host.runner` at all has not been asked about a runner yet.
        # ⛔ **Except a block that states its carrier and nothing else**, which
        # has answered *which* carrier and none of what that carrier reads: a
        # priority answered `label` still owes the prefix its labels carry, and
        # reading the bare discriminator as the facet addressed is how those
        # keys never reached a question at all.
        if answers is not None and not _owed(facts, answers, path):
            parent = path.rpartition(".")[0]
            if (
                parent and _at(answers, parent) is not None
                and not _names_its_carrier_alone(_at(answers, parent))
            ):
                continue
        condition = sorted(
            f"{on} = {value}"
            for (key, on, value) in facts["required_when"]
            if normalized(key) == path
        )
        out.append({
            "key": path,
            "section": declared[path],
            "question": laid_out(answer),
            "detected_by": answer.by,
            # ⛔ The tracker's own vocabulary wins over the surface's where both
            # answer, and it is the **menu** rather than the value: a project's
            # status words are its tracker's, so a question offering this
            # surface's alternation there would offer a vocabulary no tracker
            # holds. ⚠️ The surface's own set is what a key the tracker publishes
            # nothing for still gets, which is every key that is about the
            # procedure rather than about a tracker.
            "menu": (
                menus.get(path)
                or facts["enums"].get(path)
                or facts["lists"].get(path)
                or None
            ),
            "menu_from": (
                "the tracker" if menus.get(path)
                else "the surface" if path in facts["enums"] or path in facts["lists"]
                else None
            ),
            "default": facts["defaults"].get(path, None),
            "has_default": path in facts["defaults"],
            # § 40's directories and the value the surface marks `# suggested`: an offer and
            # not a default, so silence does not take it.
            "offered": (
                config.offered_directory(path, repo if isinstance(repo, str) else None)
                if path in config.OFFERED_LEAF else suggested.get(path)
            ),
            "required": path in {normalized(k) for k in facts["required"]},
            "required_when": condition,
            "private": path in {normalized(k) for k in facts["private"]},
            "absent_case": _absent_facet(facts, path),
        })
    return out


# A literal discriminator: the one value a fence shows for a block's `kind` or
# `carrier`, rather than the alternation the facet's own statement carries.
DISCRIMINATORS = ("kind", "carrier")


def _names_its_carrier_alone(value: Value) -> bool:
    """Whether a block states which carrier it has and none of that carrier's keys.

    ⚠️ The absence record beside a carrier is part of naming it, so a block
    carrying only those is still one that says nothing about what is carried.
    """
    return (
        isinstance(value, dict)
        and any(name in value for name in DISCRIMINATORS)
        # An absent carrier reads nothing, so there is nothing beside it to owe.
        and not any(value.get(name) == ABSENT for name in DISCRIMINATORS)
        and all(name in DISCRIMINATORS or name in RECORD_LEAVES for name in value)
    )
LITERAL = re.compile(r"^[A-Za-z][\w-]*$")


def scopes(surface_text: str) -> dict[str, list[tuple[str, str] | None]]:
    """`path -> the discriminator each fence declaring it is shown under`.

    ⛔ Read off the surface's own fences rather than listed: a fence that shows a
    block's `kind` (or `carrier`) as **one** value -- `tracker:` with
    `kind: jira`, `day_log.destination` with `kind: google-sheet` -- states what
    that kind's block carries, so every other key it shows under the block is
    that kind's. A fence showing the alternation, or none, declares the key for
    every kind, and that is written as `None`.

    ⚠️ Per declaration rather than per key, because one key may be shown in both
    shapes: it is scoped only where **every** fence declaring it is scoped, and
    a key one unscoped fence declares stands whatever the kind.
    """
    if surface_text in _SCOPES:
        return _SCOPES[surface_text]
    found: dict[str, list[tuple[str, str] | None]] = {}
    for _heading, block in config._fences(surface_text):
        stack: list[tuple[int, str]] = []
        shown: list[str] = []
        fixed: dict[str, tuple[str, str]] = {}
        for line in block.splitlines():
            entry = ENTRY_LINE.match(line) or KEY_LINE.match(line)
            if not entry:
                continue
            indent = len(entry.group("indent"))
            while stack and stack[-1][0] >= indent:
                stack.pop()
            path = ".".join([key for _, key in stack] + [entry.group("key")])
            if not ENTRY_LINE.match(line):
                stack.append((indent, entry.group("key")))
            shown.append(normalized(path))
            parent, _, leaf = normalized(path).rpartition(".")
            value = line.split(":", 1)[1].split("#", 1)[0].strip().strip("\"'")
            if parent and leaf in DISCRIMINATORS and LITERAL.match(value):
                fixed.setdefault(parent, (f"{parent}.{leaf}", value))
        for path in shown:
            scope = next(
                (on for block_path, on in fixed.items()
                 if path.startswith(f"{block_path}.") and path != on[0]),
                None,
            )
            found.setdefault(path, []).append(scope)
    return _remember(_SCOPES, surface_text, found)


# Where a key the surface shows **relatively** sits in a configuration. ⛔
# Grammar, for `COLLECTIONS`' reason: § 4.1, § 4.2 and § 5 show their keys in a
# fence that opens at an indent, so the walk yields `role` where a project writes
# `statuses[].role`, and nothing in the fence says which block it is inside. A
# reading that guessed by suffix would answer § 4.2's `writer` with § 4.6's
# `work_item.priority.writer`, which is a different key.
ANCHORS = {
    "type_branch_prefix": "work_item",
    "role": "statuses",
    "writer": "statuses",
    "check": "readiness",
    "on_fail": "readiness",
    "yields": "readiness",
}


def absolute(path: str) -> str:
    """The path a configuration writes this declared key at."""
    head = path.split(".", 1)[0]
    return f"{ANCHORS[head]}.{path}" if head in ANCHORS else path


# The facets whose keys no stated block of their own rules out, because what
# makes them unreachable is **another** facet's answer. ⛔ Each is a decision the
# surface states in prose and no fence carries, which is why the reason sits
# beside it -- the same placement `COLLECTIONS` above has for its grammar.
UNREACHABLE: dict[str, tuple[str, Callable[[Block, Facts], bool]]] = {
    "work_item.code_root": (
        "§ 4.7 answers which of several repositories an item belongs to, and the "
        "reader refuses the facet where `roots.code` carries one root",
        lambda answers, facts: _one_root(answers, facts),
    ),
    "language.artifacts.billing_report": (
        "the billing report is written by § 37's role alone, which a project "
        "answering `billing.carrier: none` never runs",
        lambda answers, facts: _at(answers, "billing.carrier") == ABSENT,
    ),
    "language.artifacts.hours_breakdown": (
        "a period's hours are broken down by § 37's role alone, which a project "
        "answering `billing.carrier: none` never runs",
        lambda answers, facts: _at(answers, "billing.carrier") == ABSENT,
    ),
    "language.artifacts.day_log": (
        "the day log is written by the role `carriers.day_log` maps, and a "
        "project whose `carriers` maps none keeps no day log",
        lambda answers, facts: _maps_no_day_log(answers),
    ),
}


def _maps_no_day_log(answers: Block) -> bool:
    """Whether the answers state a `carriers` block mapping no day log role."""
    carriers = _at(answers, "carriers")
    return isinstance(carriers, dict) and "day_log" not in carriers


def _one_root(answers: Block, facts: Facts) -> bool:
    """Whether the answers state exactly one code root, read as the reader reads it."""
    if _at(answers, "roots.code") is None:
        return False
    try:
        roots, _collection = config._code_roots(answers, facts)
    except ConfigError:
        return False
    return len(roots) < 2


def _decided(surface_text: str, facts: Facts, answers: Block, path: str) -> str | None:
    """Why the answers already rule this key out, or `None` where it stands.

    ⛔ Each reading is about what the answers **state**, or what the surface's own
    default states for them -- never about a block they merely leave out: a key
    whose block nothing has addressed yet is still a question, which is the line
    `questions` draws for an optional key too.

    - **A key the surface shows relatively** (`role` under § 4.2's statuses,
      `on_fail` under § 5's predicates) is read at the path `ANCHORS` places it,
      and every reading below is taken there.
    - **A key under a list** is answered by the list's entries, and under `[]`
      by the statement that there are none.
    - **A key under a value** -- `roots.code: "."` -- addresses a shape the
      project did not choose.
    - **A key under `carrier: none`** is unreachable: the absence decided it.
    - **A key under a block every named root states for itself** is answered
      per root, so the project-level question has nothing left to ask.
    - **A key marked `# suggested`** is declined by its own block's
      `absent_reason`, which stands in its place.
    - **A key every fence shows under one kind** stands only where the answers
      state that kind, and the answers state another -- or leave it to the
      surface's own default, which is then the kind they state. A key marked
      `# required` with no condition is never scoped this way.

    ⚠️ And a key `private.keys` names, whose value lives in § 28's source
    rather than here, plus the cross-facet cases `UNREACHABLE` carries.
    """
    private = _at(answers, "private.keys")
    if isinstance(private, list) and path in {normalized(str(k)) for k in private}:
        return "its value lives in `private.source` (§ 28)"

    declared_at, path = path, absolute(path)
    if path != declared_at and _at(answers, path) is not None:
        return "the entries the answers state carry it"

    segments = path.split(".")
    for depth in range(1, len(segments)):
        prefix = ".".join(segments[:depth])
        value = _at(answers, prefix)
        if isinstance(value, list):
            return f"`{prefix}` is answered as a list, whose entries carry it"
        if value is not None and not isinstance(value, (dict, list)):
            return f"`{prefix}` is answered as a value, which has no keys under it"
        if isinstance(value, dict) and value.get("carrier") == ABSENT:
            return f"`{prefix}.carrier` is answered `{ABSENT}`"

    declined = config.declined_by(path)
    if (path in {normalized(k) for k in facts["suggested"]}
            and _at(answers, declined) is not None):
        return f"`{declined}` is answered, which declines it"

    named = _at(answers, "roots.code")
    head = path.split(".", 1)[0]
    if (
        isinstance(named, dict) and named
        and head in (facts.get("per_root") or ())
        and all(isinstance(e, dict) and e.get(head) is not None for e in named.values())
    ):
        return f"every root in `roots.code` states its own `{head}` (§ 1)"

    # ⛔ A key the surface marks `# required` with no condition is every kind's,
    # whatever kind the fences happen to show it under: `host.repo` is shown only
    # beside `kind: github`, and scoping it there would stop asking a project on
    # another host for a key the write then refuses as missing.
    declared = scopes(surface_text).get(declared_at) or [None]
    required = declared_at in {normalized(k) for k in facts["required"]}
    scoped = [one for one in declared if one is not None]
    if len(scoped) == len(declared) and not required:
        stated = {
            on: _at(answers, on) if _at(answers, on) is not None
            else facts["defaults"].get(on)
            for on, _value in scoped
        }
        if all(v is not None for v in stated.values()) and not any(
            str(stated[on]) == value for on, value in scoped
        ):
            on = scoped[0][0]
            return f"every fence shows it under another `{on}` than `{stated[on]}`"

    for block, (reason, applies) in UNREACHABLE.items():
        if (path == block or path.startswith(f"{block}.")) and applies(answers, facts):
            return reason
    return None


def _owed(facts: Facts, answers: Block, path: str) -> bool:
    """Whether the surface requires this key of *these* answers.

    ⛔ Both markers, and the condition read against what the answers state: a key
    required only under another key's value is owed exactly where that value is
    the one they carry.
    """
    if path in {normalized(key) for key in facts["required"]}:
        return True
    return any(
        normalized(key) == path and str(_at(answers, on)) == value
        for (key, on, value) in facts["required_when"]
    )


def _absent_facet(facts: Facts, path: str) -> str | None:
    """The facet this key's `carrier` governs, where the facet may be absent.

    ⛔ Read off the surface's own `# absent_reason` mark rather than listed: a
    `carrier` question whose facet has a real absent case has to carry the
    reason and its trigger with the answer, and a facet marked after this module
    was written gets that without an edit here.
    """
    if not path.endswith(".carrier"):
        return None
    facet = path[: -len(".carrier")]
    return facet if facet in {normalized(k) for k in facts["absent_reason"]} else None


def _in_surface_order(surface_text: str, declared: dict[str, str]) -> list[str]:
    """The declared keys in the order the surface states them.

    ⚠️ The order is the reader's experience of the file and is not a rule: a
    question set in dictionary order would walk `already_run` before `roots`,
    which asks a project about a guard before it has said where its code is.
    """
    seen: list[str] = []
    for path, _heading in walk(surface_text):
        if path in declared and path not in seen:
            seen.append(path)
    return seen


# --- the interrogation ------------------------------------------------------
#
# ⛔ Every reading here is a **read**. Nothing is changed while questions are put:
# the configuration is written once they are answered, and what it needs outside
# its own file is the preparation's, below, on the person's one confirmation.
#
# ⛔ And a reading that did not answer is reported as unestablished with the
# reason, never as the thing it was looking for being absent -- § 2's rule that
# absence of signal is not an answer, arriving where a quiet guess would be
# cheapest. A reading that failed turns into a question.

READ = tracker_port.VOCABULARY_READ
NONE_STATED = tracker_port.VOCABULARY_NONE
UNESTABLISHED = tracker_port.VOCABULARY_UNESTABLISHED

# The port operation a tracker's own vocabularies are read through. ⛔ The name
# is § 3's and the row there states what it answers and what its absence does;
# this is the string an adapter registers it under, exactly as every other
# operation's name is a string at its registration.
READ_VOCABULARY = "read_vocabulary"

# The word every absent-capable facet's `carrier` states for its absent case.
# ⛔ One spelling, and the suite holds it against **every** such facet's own
# alternation on the surface: a second word here would make this module ask for a
# reason on the facets it happened to know about and accept a bare `none` on the
# rest.
ABSENT = "none"

# Which of the tracker's own vocabularies answers which question. ⛔ This
# module's own content and not the port's: an adapter publishes what its tracker
# states, and which key that answers is a question about *this* surface. ⚠️ A
# vocabulary an adapter does not publish leaves its keys asked, which is the
# fallback § 3 states for the operation rather than a hole here.
VOCABULARY_FOR = {
    "statuses": "statuses",
    "work_item.type.carrier": "types",
    "work_item.type.values": "types",
    "work_item.type.label_prefix": "labels",
    "work_item.estimate.label_prefix": "labels",
    "work_item.estimate.values": "labels",
    "work_item.priority.label_prefix": "labels",
    "work_item.priority.values": "labels",
    "work_item.grouping.label_prefix": "labels",
    "work_item.code_root.label_prefix": "labels",
    "work_item.classification.values": "labels",
    "tracker.status_field.name": "status_fields",
}


def _reading(answer: str, values: Value = None, because: str = "") -> Block:
    return {"answer": answer, "values": values, "because": because}


def _git(root: str, *args: str) -> str | None:
    """What git says, or `None` where it could not be asked.

    ⛔ `None` for every failure rather than an exception, and the caller turns it
    into an unestablished reading with the key named: a project whose code root
    is not a repository yet is an ordinary thing to run this step in, and a
    traceback there would read as the step being broken.
    """
    try:
        done = subprocess.run(
            ["git", "-C", root, *args],
            capture_output=True, text=True, timeout=30, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() or None


# What a remote's path leaves once the host's own decoration is off it. ⛔ Both
# shapes a host publishes, and nothing beyond them: a remote this does not match
# is reported unestablished and the slug is asked, which is the direction a wrong
# guess cannot survive -- a mistyped slug addresses somebody else's repository
# and every call after it is about that one.
REMOTE = re.compile(
    r"^(?:(?:https?|ssh|git)://(?:[^@/]+@)?(?P<domain>[^/:]+)(?::\d+)?/"
    r"|(?:[^@]+@)?(?P<host>[^:/]+):)(?P<path>.+?)(?:\.git)?/?$"
)


def _slug(remote: str) -> tuple[str | None, str | None]:
    """`(the host's domain, the owner and name)` from one remote, or `(None, None)`."""
    found = REMOTE.match(remote)
    if not found:
        return None, None
    domain = found.group("domain") or found.group("host")
    return domain, found.group("path")


def _kind_from(domain: str) -> str:
    """The host kind a domain names.

    ⛔ The domain's own label and never a table of hosts: § 2 states no
    alternation for `host.kind`, so a list here would be this module deciding
    which hosts exist. What comes back is what the remote says, and the question
    set offers it as the detected value for a person to see rather than as a fact
    nothing can check.
    """
    label = domain.split(":")[0].rsplit(".", 2)
    return label[-2] if len(label) > 1 else domain


def interrogate(skills_root: str, answers: Block | None = None) -> Interrogation:
    """What the host and the tracker answer, and what could not be established.

    ⛔ Two phases rather than one, and the order is the rule: the code host can
    be read from a tree alone, while a tracker cannot be reached until the keys
    that **address** it have been answered. A single-phase interrogation would
    report every tracker vocabulary unestablished on a project that had simply
    not been asked yet.
    """
    answers = answers or {}
    detected: dict[str, Value] = {}
    # ⛔ A menu is not a detected value, and the two are kept apart. A tracker
    # publishes a **candidate set** -- its status words, its labels, its types --
    # and which members of it this project means is the question, so a vocabulary
    # folded into `detected` would drop the question and write the tracker's whole
    # label list as this project's answer.
    menus: dict[str, Value] = {}
    report: list[Reading] = []

    code_root = os.path.abspath(skills_root)
    top = _git(code_root, "rev-parse", "--show-toplevel")
    if top is None:
        report.append({
            "reading": GIT_TREE,
            "answer": UNESTABLISHED,
            "because":
                f"{code_root} is not inside a git work tree, so where this "
                "project's code sits cannot be read and is asked. ⛔ Not read as "
                "`.`: a root guessed here is the root every later call addresses.",
        })
    else:
        # ⛔ Both sides resolved before they are compared, which is not tidiness:
        # git answers with the path symlinks resolve to, while a skills root
        # handed in keeps whatever the caller wrote -- and on a system whose
        # temporary directory is a symlink the two differ for the **same**
        # directory. Measured: the relative path came back as six `..` segments
        # and an absolute tail, which would have been written into a project's
        # own `roots.code` as the path every later call addresses.
        relative = os.path.relpath(
            os.path.realpath(top), os.path.realpath(code_root)
        )
        detected["roots.code.*.path"] = "." if relative == "." else relative
        report.append({
            "reading": GIT_TREE,
            "answer": READ,
            "because":
                f"the work tree git reports is {top}, which is "
                f"{'the skills root itself' if relative == '.' else relative} "
                "from here",
        })

    remote = _git(code_root, "remote", "get-url", "origin") if top else None
    domain, slug = _slug(remote) if remote else (None, None)
    if slug and domain is not None:
        detected["host.kind"] = _kind_from(domain)
        detected["host.repo"] = slug
        report.append({
            "reading": GIT_REMOTE,
            "answer": READ,
            "because": f"the remote is {remote}, naming {domain} and {slug}",
        })
    else:
        report.append({
            "reading": GIT_REMOTE,
            "answer": UNESTABLISHED,
            "because": (
                "this root publishes no remote, so the host and the slug are asked"
                if remote is None else
                f"the remote {remote} is in no shape this module reads, so the "
                "host and the slug are asked rather than parsed out of it"
            ),
        })

    report.append(_definitions(skills_root, detected))
    report.append(_vocabularies(answers, menus, detected))
    return {
        "code_root": code_root,
        "detected": detected,
        "menus": menus,
        "report": report,
    }


def _definitions(skills_root: str, detected: dict[str, Value]) -> Reading:
    """The host's own workflow definitions, read where this toolkit can open them.

    ⛔ Where a host keeps them is read from the one statement of it in this
    toolkit -- the check that holds `host.checks` to those same files -- rather
    than spelled again here. A second directory here would read definitions the
    check never looks at, and the facet would then be generated against files
    nothing holds it to.
    """
    import check_host_checks

    kind = detected.get("host.kind")
    where = check_host_checks.DEFINITIONS.get(kind) if isinstance(kind, str) else None
    if where is None:
        return {
            "reading": HOST_CLIENT,
            "answer": UNESTABLISHED,
            "because": (
                "the host kind is not established yet, so there is no directory "
                "to read definitions from" if kind is None else
                f"`{kind}` keeps its workflow definitions somewhere this toolkit "
                f"cannot open -- the kinds it can are "
                f"{', '.join(sorted(check_host_checks.DEFINITIONS))} -- so every "
                "check is asked rather than read"
            ),
        }
    directory = os.path.join(skills_root, where.directory)
    if not os.path.isdir(directory):
        return {
            "reading": HOST_CLIENT,
            "answer": NONE_STATED,
            "because":
                f"{where.directory} is not in this tree, so this project defines "
                "no workflow of its own yet and `host.checks` is an empty list "
                "rather than a reading that failed",
        }
    found: list[Block] = []
    workflows: list[Value] = []
    triggers_of: Block = {}
    jobs_of: Block = {}
    for name in sorted(os.listdir(directory)):
        if not name.endswith(where.extensions):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, encoding="utf-8") as handle:
                text: str | Exception = handle.read()
        except OSError as error:  # pragma: no cover -- a permission, not logic
            text = error
        definition = check_host_checks.read_definition(text, path)
        # ⚠️ Each field is the value the file states or `UNKNOWN`, which is
        # what the narrowing below reads: a name is a string, the triggers and
        # the jobs a set.
        workflow: object = definition.name
        if workflow is check_host_checks.UNKNOWN or not isinstance(workflow, str):
            continue
        stated_triggers: object = definition.triggers
        stated_jobs: object = definition.jobs
        triggers: Value = None
        if isinstance(stated_triggers, (set, frozenset)):
            shown: list[Value] = [check_host_checks.shown(one) for one in stated_triggers]
            triggers = shown
        jobs: Value = None
        if isinstance(stated_jobs, (set, frozenset)):
            jobs = [job for job in sorted(str(one) for one in _members(stated_jobs))]
        found.append({
            "workflow": workflow,
            "triggers": triggers,
            "jobs": jobs,
            "definition": os.path.relpath(path, skills_root),
        })
        workflows.append(workflow)
        triggers_of[workflow] = triggers
        jobs_of[workflow] = jobs
    if found:
        detected["host.checks.workflow"] = workflows
        detected["host.checks.triggers"] = triggers_of
        detected["host.checks.jobs.job"] = jobs_of
    return {
        "reading": HOST_CLIENT,
        "answer": READ if found else NONE_STATED,
        "because": (
            f"{len(found)} workflow definition(s) under {where.directory}, each "
            "naming itself and its own triggers; what command each one runs is "
            "asked, nothing here holding the facet to a step"
            if found else
            f"{where.directory} holds no definition this reader can name, so "
            "`host.checks` is asked"
        ),
        "workflows": found,
    }


def _members(stated: object) -> list[object]:
    """The members of a set a definition states, each an `object` to be narrowed."""
    if isinstance(stated, (set, frozenset)):
        members: list[object] = list(stated)
        return members
    return []


class _Provisional(config.Config):
    """The answers so far, read the way a configuration is read.

    ⛔ A dotted-path getter and nothing else. The port binds a configuration to
    an adapter before every call, and what an adapter asks it for is the handful
    of keys that address the tracker -- so answering those is the whole of what a
    tracker can be interrogated through before a configuration exists.

    ⚠️ **Deliberately not a `Config`.** A real one is refused until every
    required key is written, which is exactly the state this step is in: a
    provisional view that went through the reader would be refused for want of
    the answers the interrogation is trying to make unnecessary. It is a
    `Config` by type alone, so the port takes it: its constructor resolves
    nothing, and the getter below is the only accessor it answers.

    ⛔ **What the first pass detected answers a key the answers do not.** A
    detected value is never put back as a question, so a view built from the
    answers alone would hide from the tracker the one address it was read for --
    `host.repo` being the whole address of a tracker that is the code host's own.
    An answer still wins over a detection, since it is the person's statement.
    """

    def __init__(self, answers: Block, detected: dict[str, Value] | None = None):
        self._answers = answers
        self._detected = detected or {}

    def get(self, path: str, default: Value = None) -> Value:
        found = _at(self._answers, path)
        if found is None:
            found = self._detected.get(path)
        return default if found is None else found


def _vocabularies(
    answers: Block, menus: dict[str, Value], detected: dict[str, Value] | None = None,
) -> Reading:
    """The vocabularies the tracker itself states, through the port.

    ⛔ Through the port and never around it: the operation is the one seam a
    tracker is reached by, so a setup step that called a client directly would be
    a second implementation of every tracker this toolkit supports -- and one no
    capability query could report the absence of.
    """
    kind = _at(answers, "tracker.kind")
    if not kind:
        return {
            "reading": TRACKER_VOCABULARY,
            "answer": UNESTABLISHED,
            "because":
                "which tracker this project uses has not been answered yet, so "
                "there is nothing to interrogate. ⚠️ Not a failure: the tracker's "
                "own vocabularies are read once that question is answered, and "
                "this step is run again with it in hand",
        }
    try:
        tracker = tracker_port.Port(_Provisional(answers, detected))
        if not tracker.implements(READ_VOCABULARY):
            return {
                "reading": TRACKER_VOCABULARY,
                "answer": UNESTABLISHED,
                "because":
                    f"`{kind}` does not implement `{READ_VOCABULARY}`, so "
                    f"{tracker.fallback(READ_VOCABULARY)}",
            }
        outcome = tracker.invoke(READ_VOCABULARY)
    except ConfigError as refused:
        return {
            "reading": TRACKER_VOCABULARY,
            "answer": UNESTABLISHED,
            "because":
                f"the tracker could not be addressed with the answers in hand: "
                f"{refused}",
        }
    if not outcome.performed:
        return {
            "reading": TRACKER_VOCABULARY,
            "answer": UNESTABLISHED,
            "because": outcome.detail,
        }
    published = config.as_block(config.as_value(outcome.result))
    for key, vocabulary in VOCABULARY_FOR.items():
        reading = published.get(vocabulary)
        if isinstance(reading, dict) and reading.get("answer") == READ:
            menus[key] = reading["values"]
    # ⛔ A reading in which no vocabulary was established is unestablished, each
    # part's reason named: a board that could not be addressed answers every part
    # unestablished, and `read` there would say the tracker was interrogated when
    # none of it was. ⚠️ Not *any* part unestablished -- a tracker may state one
    # unestablished by design (a site-wide label set), and that reading still
    # read what it could, which the parts beside it carry.
    established = [
        one for one in published.values()
        if isinstance(one, dict)
        and one.get("answer") != tracker_port.VOCABULARY_UNESTABLISHED
    ]
    if published and not established:
        return {
            "reading": TRACKER_VOCABULARY,
            "answer": UNESTABLISHED,
            "because":
                f"`{kind}` could not establish any vocabulary: "
                + "; ".join(
                    f"{name}: {one.get('because')}"
                    for name, one in sorted(published.items())
                    if isinstance(one, dict)
                ),
            "vocabularies": published,
        }
    return {
        "reading": TRACKER_VOCABULARY,
        "answer": READ,
        "because":
            f"`{kind}` published "
            + ", ".join(
                f"{name} ({config.as_block(one).get('answer')})"
                for name, one in sorted(published.items())
            ),
        "vocabularies": published,
    }


# --- what the answers have to carry before anything is written --------------


def _answered_in(facts: Facts, answers: Block) -> Callable[[str], bool]:
    """Whether one required key is answered, in either of the two places § 1 allows.

    ⛔ **Two places rather than one, and neither is this module's invention.** A
    project whose code is one repository answers a key absolutely; a project
    carrying a collection of roots answers the per-root blocks § 1 names *under
    every entry*, and there is then no absolute answer to find. A check that
    looked only at the top would report a correctly-stated two-repository project
    as short of the keys it states twice.

    ⛔ **And a key the project names in § 28's own list is answered from outside
    the repository**, so its absence here is the facet working rather than a
    question nobody answered. Read off `private.keys` rather than off the
    surface's marks: the mark says a key *may* be resolved that way and the list
    says this project does.
    """
    per_root = facts["per_root"]
    roots = _at(answers, "roots.code")
    resolved_elsewhere = set(config.as_texts(_at(answers, "private.keys")))
    # ⛔ And every key under a block § 28's `blocks` names, which the private
    # file supplies whole -- the block's absence here is the facet working too.
    blocks = _named_blocks(answers)

    def answered(path: str) -> bool:
        if path in resolved_elsewhere:
            return True
        if any(path == block or path.startswith(f"{block}.") for block in blocks):
            return True
        if _at(answers, path) is not None:
            return True
        if path.split(".")[0] in per_root and isinstance(roots, dict) and roots:
            return all(_at(entry, path) is not None for entry in roots.values())
        return False

    return answered


def shortfall(surface_text: str, answers: Block) -> list[str]:
    """Every reason these answers cannot be written yet, each naming its key.

    ⛔ **All of them, then the refusal** -- the readiness gate's own discipline
    one role over: a project with four unanswered keys hears about all four
    rather than being sent back once per round trip.

    ⛔ **And a key the reader marks required is checked here as well as there.**
    Not a second statement of requiredness: the marker is read off the surface
    both times, and what this adds is that the refusal names the *question* that
    was not answered rather than the configuration that would not load.
    """
    facts = config.surface_facts(surface_text)
    problems = []

    for key in blocks(surface_text):
        if key not in answers:
            problems.append(
                f"{key}: the surface declares this block and the answers carry no "
                "statement of it. Every block is stated, an absent facet by its "
                "`carrier` and a stated reason -- an absence is a configuration "
                "rather than a gap."
            )

    answered = _answered_in(facts, answers)

    for path, heading in sorted(facts["required"].items()):
        if not answered(path):
            problems.append(
                f"{path}: marked `# required` under § {heading}, and no answer "
                "carries it."
            )

    for (path, on, value), heading in sorted(facts["required_when"].items()):
        if str(_at(answers, on)) != value:
            continue
        if not answered(path):
            problems.append(
                f"{path}: marked `# required_when: {on} = {value}` under "
                f"§ {heading}, this project states that value, and no answer "
                "carries it."
            )

    for facet in sorted(facts["absent_reason"]):
        if _at(answers, f"{facet}.carrier") != ABSENT:
            continue
        if _at(answers, f"{facet}.absent_reason") is None:
            problems.append(
                f"{facet}.absent_reason: the facet is stated absent and carries no "
                "reason. An absence is a stated decision here, never an unset "
                "value, so the carrier and the reason are answered together."
            )
    return problems


# --- the routing: a value a repository may not hold -------------------------


# A stand-in rather than somebody's own fact. ⛔ **Stated here and held to the
# sweep's own spelling by the suite rather than imported from it.** The sweep
# that forbids a committed private value lives with this repository's tools and
# not in the plugin, so an import would be a plugin reaching for a file no
# adopter has -- while two spellings free to disagree would mean this step
# routing a value that sweep reddens on, or leaving one it does not. What closes
# that is an arm of the suite below, which runs where both files exist.
A_PLACEHOLDER = re.compile(r"^(?:<.*>|[^\n]*[<…][^\n]*)$")


def _all_placeholders(value: Value) -> bool:
    """Whether a whole answer is a statement of shape, at any depth.

    ⛔ **An empty container is not a statement of shape.** It names nothing, so
    it is neither a stand-in nor a value and is left where the project wrote it
    — which is the arm the three-shape form already had and this walk keeps.

    ⚠️ **Both halves of a mapping entry are read**, a client's name being as
    much the value as the rate beside it, and ⛔ **the recursion is the point**:
    a mapping of lists of stand-ins is a statement of shape exactly as a flat
    one is, and the shape test is what decides whether a value leaves the file
    whose job is to carry the shape.
    """
    if isinstance(value, dict):
        return bool(value) and all(
            _all_placeholders(key) and _all_placeholders(entry)
            for key, entry in value.items()
        )
    if isinstance(value, list):
        return bool(value) and all(map(_all_placeholders, value))
    return _a_placeholder(value)


def _a_placeholder(value: Value) -> bool:
    """Whether this value is a stand-in rather than somebody's own fact."""
    return isinstance(value, str) and bool(A_PLACEHOLDER.match(value.strip()))


def routed(surface_text: str, answers: Block) -> tuple[Block, Block]:
    """`(what the tracked file carries, what § 28's own file carries)`.

    ⛔ Read off the surface's own `# private` mark rather than a list here, so a
    key marked after this module was written is routed without an edit. ⚠️ The
    tracked file still states the key's **shape** where the facet has one -- what
    moves is the value alone, which is § 28's own division.
    """
    facts = config.surface_facts(surface_text)
    copied: object = json.loads(json.dumps(answers))  # a deep copy through plain data
    tracked = config.as_block(config.as_value(copied))
    private: Block = {}
    blocks = _named_blocks(answers)
    for path in sorted(facts["private"]):
        # ⛔ A marked key inside a named block travels with the block, below, and
        # never as an entry of its own: two entries would state one fact twice.
        if any(path.startswith(f"{block}.") for block in blocks):
            continue
        value = _at(answers, path)
        # ⛔ A key **stated empty** is not a key carrying a value, and it stays in
        # the tracked file. The surface's own rule -- a value stated empty is a
        # project's stated fact rather than a missing one -- and the sweep that
        # holds this half reads the same way: what it forbids is a *value* under
        # a private-marked key, and an empty list carries none. Routed out, the
        # project's statement that it reads no calendars at all would move into a
        # file nobody reviews.
        if value is None or value == [] or value == {} or value == "":
            continue
        # ⚠️ And a placeholder is not a value either, by the same reading the
        # sweep takes: a shape stating `<the exported archive>` is naming the key
        # rather than somebody's own archive, and routing it would move a
        # statement of shape out of the file whose job is to carry the shape.
        #
        # ⛔ **Three shapes and not two.** A mapping is here because § 37's
        # `rates` is the first private-marked key whose shape is one, and the
        # two-shape form routed it: both halves of its entries are stand-ins, so
        # a project illustrating the shape had its illustration moved into a file
        # nobody reviews -- and the write then refused for want of a layer that
        # project deliberately states none of. ⚠️ **Both halves are read**,
        # because a client's name is as much the value as the rate beside it.
        # ⚠️ **Read by shape rather than by depth.** The two-shape form, and the
        # three-shape one that replaced it, each tested one level: a list of
        # stand-ins and a mapping whose halves are stand-ins were read, and a
        # value one level further down was not -- so a nested illustration was
        # routed out, which is the same failure the three-shape form was written
        # to fix, reproduced one level down. ⛔ The walk below reaches any depth
        # and answers the same thing at every one of them.
        if _all_placeholders(value):
            continue
        private[path] = value
        _unset(tracked, path)
    # ⛔ A block § 28's `blocks` names moves whole, keyed by its own path, and
    # nothing at or under it stays in the tracked file -- the reader refuses a
    # block stated in both halves.
    for block in blocks:
        value = _at(answers, block)
        if value is None:
            continue
        private[block] = value
        _unset(tracked, block)
    return tracked, private


def _named_blocks(answers: Block) -> list[str]:
    """The block paths § 28's `blocks` names in these answers, as written."""
    rows = _at(answers, "private.blocks") or []
    return [
        str(row.get("block")).strip()
        for row in rows if isinstance(row, dict) and row.get("block")
    ] if isinstance(rows, list) else []


def _unset(data: Value, path: str) -> None:
    """Take one dotted path out of a nested block, pruning nothing else.

    ⚠️ The block the key sat in is left in place even where it empties: a project
    that states `evidence: {}` has said something, and a writer that pruned it
    would be deciding that an empty block means the same as an absent one.
    """
    head, _, rest = path.partition(".")
    if not isinstance(data, dict) or head not in data:
        return
    if not rest:
        del data[head]
        return
    _unset(data[head], rest)


# --- the write --------------------------------------------------------------
#
# ⛔ An **edit** of a file that is there and a **render** of one that is not, and
# the split is the rule rather than an optimisation. A project's own comments
# about its own facts are part of its configuration, as is the line terminator it
# is written with, and a round trip through a parser takes every one of them out
# with nothing reporting the loss.


def render(surface_text: str, answers: Block, *, mark: bool = True) -> str:
    """A configuration this project has never had, in the surface's block order.

    ⚠️ The order is the surface's own and is not alphabetical: a file a person
    then reads follows the document they read the keys in. ⛔ The marker goes at
    the head where this module wrote the file, and `mark=False` is for the one
    caller that is composing a comparison rather than a file.
    """
    order = [path.split(".")[0] for path in _in_surface_order(surface_text, inventory(surface_text))]
    seen: list[str] = []
    for key in order:
        if key not in seen:
            seen.append(key)
    blocks = [key for key in seen if key in answers]
    blocks += [key for key in answers if key not in blocks]
    body = "".join(_dumped({key: answers[key]}) for key in blocks)
    return ("\n".join(HEAD) + "\n" + body) if mark else body


def edited(text: str, answers: Block) -> tuple[str, list[str], list[str]]:
    """`(the new text, the paths that changed, the paths that could not be placed)`.

    ⛔ **Only the keys whose value differs are touched**, which is what makes a
    second run leave the tree byte-identical and a run on a configured project
    change nothing it was not asked to. Everything else -- comments, blank lines,
    key order, the terminator -- is the file's own and is not rewritten.

    ⛔ **A key the file does not state yet is inserted where it is verifiably
    absent, and reported where it is not.** `_inserted` places it inside the
    deepest block the file already has, or at the end of the file where even
    its top-level block is absent. A key whose block is written in a shape
    this editor does not reach -- flow style, a scalar, a list -- is a key a
    blind append would state **twice**, and a reader resolving the first copy
    would then read a configuration nobody wrote. ⚠️ Which is why the caller
    reads the edit back: a file that loads and does not carry the change is
    the second condition, and it exists because this one cannot be made total.
    """
    current = _loaded(text) or {}
    changed: list[str] = []
    unplaced: list[str] = []
    lines = text.splitlines(keepends=True)
    for path in _value_paths(answers):
        wanted = _at(answers, path)
        if _at(current, path) == wanted:
            continue
        at = _line_of(lines, path)
        if at is None:
            grown = _inserted(lines, path, wanted)
            if grown is None:
                unplaced.append(path)
            else:
                lines = grown
                changed.append(path)
            continue
        indent = len(lines[at]) - len(lines[at].lstrip())
        ends = "\r\n" if lines[at].endswith("\r\n") else "\n"
        rendered = _dumped({path.rpartition(".")[2]: wanted}).rstrip("\n")
        block = "".join(
            " " * indent + one + ends for one in rendered.splitlines()
        )
        lines[at:_end_of(lines, at, indent)] = [block]
        changed.append(path)
    return "".join(lines), changed, unplaced


def _value_paths(data: Value, prefix: str = "") -> Iterator[str]:
    """Every dotted path in an answers block that carries a value rather than a block.

    ⚠️ A list is a value here even where its members are blocks: a list is edited
    whole, because an entry's position carries meaning the facets state -- the
    ordering of `statuses`, `readiness` and `done` each do -- and an editor that
    reached inside one would be choosing which entry a path names.
    """
    if not isinstance(data, dict):
        return
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict) and value:
            yield from _value_paths(value, f"{path}.")
        else:
            yield path


def _line_of(lines: list[str], path: str) -> int | None:
    """The index of the line stating this path, or `None` where it is not there.

    ⛔ **A child is looked for strictly inside its parent's own block**, which
    means both of two bounds rather than one: the search stops at the next line
    indented no deeper than the parent, and it skips any line not indented deeper
    than it. Without the first, a search for a key the parent does not have runs
    on into whatever block comes next and edits a key of the same name there --
    which depends on nothing but the order a project happened to write its blocks
    in, and is therefore the kind of defect that holds on one file and not on the
    next.
    """
    matched, found = _deepest(lines, path)
    return found if matched == len(path.split(".")) else None


def _deepest(lines: list[str], path: str) -> tuple[int, int | None]:
    """`(how many leading segments of the path the file states, the line of the last)`.

    The second is `None` where not even the first segment is stated. The bounds
    are `_line_of`'s, which this is the whole of.
    """
    want = path.split(".")
    found = None
    at, outer = 0, -1
    for depth, segment in enumerate(want):
        here = None
        for index in range(at, len(lines)):
            match = KEY_LINE.match(lines[index])
            if not match:
                continue
            indent = len(match.group("indent"))
            key: str = match.group("key")
            if depth and indent <= outer:
                break
            if depth and indent > outer and key == segment:
                here, outer = index, indent
                break
            if not depth and indent == 0 and key == segment:
                here, outer = index, indent
                break
        if here is None:
            return depth, found
        found, at = here, here + 1
    return len(want), found


def _inserted(lines: list[str], path: str, wanted: Value) -> list[str] | None:
    """The lines with this path added, or `None` where adding it could state a key twice.

    ⛔ **Placed only where the absence is verifiable on both readings of the
    file**: the text states the parent and not the child, the parsed file holds
    a mapping at the parent and no such child in it, and the parent's own line
    opens a block -- nothing after its colon but a comment. A parent in flow
    style (`host: {kind: github}`) parses as a mapping and fails the third, so
    it stays reported. The child goes at the end of the parent's block, at the
    indent its existing children use; a parent with no children to read that
    indent from is reported rather than given one.

    ⚠️ A top-level block absent from the file is appended at its end, which is
    where a block nothing states can go without splitting another.

    ⛔ **And the insertion is held to what it was for before it is returned**:
    the new text has to parse to the old document with this one path added and
    nothing else moved. The caller's read-back compares only the keys it
    changed, so a sibling the placement disturbed -- a keep-chomped block
    scalar losing its trailing lines, a block landing after a document's end
    marker -- would otherwise pass in silence or fail as the wrong refusal.
    """
    want = path.split(".")
    matched, parent = _deepest(lines, path)
    if matched == len(want):  # pragma: no cover -- the caller found the line
        return None
    now = _loaded("".join(lines)) or {}
    held: Value = now
    for segment in want[:matched]:
        held = held.get(segment) if isinstance(held, dict) else None
    if not isinstance(held, dict) or want[matched] in held:
        return None

    value = wanted
    for segment in reversed(want[matched + 1:]):
        value = {segment: value}
    rendered = _dumped({want[matched]: value}).rstrip("\n").splitlines()
    sample = lines[parent] if parent is not None else (lines[0] if lines else "\n")
    ends = "\r\n" if sample.endswith("\r\n") else "\n"
    grown = list(lines)

    expected = copy.deepcopy(now)
    # ⚠️ Every block down the path is a mapping: the parsed file holds one at
    # each segment `_deepest` matched, and each segment past them is created.
    place = config.as_block(expected)
    for segment in want[:-1]:
        place = config.as_block(place.setdefault(segment, {}))
    place[want[-1]] = wanted

    def held_to(candidate: list[str]) -> list[str] | None:
        try:
            return candidate if _loaded("".join(candidate)) == expected else None
        except yaml.YAMLError:
            return None

    if parent is None:
        if grown and not grown[-1].endswith("\n"):
            grown[-1] += ends
        return held_to(grown + [one + ends for one in rendered])

    opener = KEY_LINE.match(grown[parent])
    if opener is None:  # pragma: no cover -- `_deepest` matched this line as a key
        return None
    after = grown[parent][opener.end():].strip()
    if after and not after.startswith("#"):
        return None
    outer = len(opener.group("indent"))
    ends_at = _end_of(grown, parent, outer)
    indent = None
    for index in range(parent + 1, ends_at):
        stripped = grown[index].strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("-"):
            return None
        indent = len(grown[index]) - len(grown[index].lstrip())
        break
    if indent is None:
        return None
    while ends_at > parent + 1 and not grown[ends_at - 1].strip():
        ends_at -= 1
    if not grown[ends_at - 1].endswith("\n"):
        grown[ends_at - 1] += ends
    grown[ends_at:ends_at] = [" " * indent + one + ends for one in rendered]
    return held_to(grown)


def _end_of(lines: list[str], at: int, indent: int) -> int:
    """One past the last line belonging to the key stated at `at`.

    ⛔ **A sequence entry at the key's own indent belongs to the key**, and that
    is the shape `render` itself writes: `yaml.safe_dump` puts a block
    sequence's `- ` at its parent key's column. Judged by indent alone, the block
    of such a list is its key line and nothing else, so an edit replaced that one
    line and left the old entries under it for the reader to append to the new
    ones -- every top-level list in a file this module rendered then refused its
    own second run. ⚠️ No other line at that column can continue the key, since
    a mapping's next key there is a sibling and a `- ` there under a scalar is
    not YAML.

    ⚠️ **A comment at or left of that column is the block's only where an entry
    follows it**: one written between two entries is inside the list, and one
    written after the last is about whatever key comes next, so it ends the
    block and stays where it was.
    """
    ended = None
    for index in range(at + 1, len(lines)):
        stripped = lines[index].strip()
        if not stripped:
            continue
        column = len(lines[index]) - len(lines[index].lstrip())
        if column == indent and (stripped == "-" or stripped.startswith("- ")):
            ended = None
            continue
        if column <= indent and stripped.startswith("#"):
            ended = index if ended is None else ended
            continue
        if column <= indent:
            return index if ended is None else ended
        ended = None
    return len(lines) if ended is None else ended


# The key a configuration this step writes must state, the reader's own name for it.
ALWAYS_LOADED_CEILING = config.ALWAYS_LOADED_CEILING


_NO_CEILING = (
    f"`{ALWAYS_LOADED_CEILING}` is not stated, so nothing holds the text every session is "
    "handed before any work -- a rules file such as `CLAUDE.md` among it. "
    "`configure.py measure-always-loaded` proposes the block at the measured total (§ 38). "
    "Nothing was written."
)


_NO_SUITE = (
    f"This project cuts releases and states neither `{config.FULL_SUITE}` nor "
    f"`{config.NO_TESTS}`, so every release would be refused. State the list of every test suite "
    "it has, or why it has none (§ 56). Nothing was written."
)


# What stays unread while a key the surface marks `# suggested` is undecided, by key. ⛔ The
# suite holds this to the surface's marks, so a key marked later is refused with its own words.
UNREAD_WITHOUT: dict[str, str] = {
    config.WINDOW_THRESHOLD:
        "nothing would read how full a session's window is, and nobody would be told to save "
        "before it compacts (§ 11)",
    config.RADIUS_MODE:
        "every change would be planned and reviewed at the same level, whatever it can break "
        "(§ 57)",
}


def _superseded(facts: Facts, stated: Block, answers: Block) -> list[tuple[str, str]]:
    """`(the key the answers state, the one it replaces)`, for each `# suggested` key.

    ⛔ The key and the `absent_reason` that declines it are one decision, and the reader refuses
    both at once: an answer giving one of them takes the other's place where it is stated.
    """
    out: list[tuple[str, str]] = []
    for key in sorted(facts["suggested"]):
        declined = config.declined_by(key)
        for given, other in ((key, declined), (declined, key)):
            if (_at(answers, given) is not None and _at(answers, other) is None
                    and _at(stated, other) is not None):
                out.append((given, other))
    return out


def _replaced(text: str, given: str, other: str, value: Value) -> str | None:
    """The text with `other`'s lines replaced by `given`'s, or `None` where they cannot be.

    ⛔ Held to what it was for before it is returned, as `_inserted` is: the result parses to the
    old document with that one key exchanged and nothing else moved.
    """
    lines = text.splitlines(keepends=True)
    at = _line_of(lines, other)
    if at is None:
        return None
    indent = len(lines[at]) - len(lines[at].lstrip())
    ends = "\r\n" if lines[at].endswith("\r\n") else "\n"
    expected = config.as_block(copy.deepcopy(_loaded(text) or {}))
    _unset(expected, other)
    # A file already stating both keeps the line it has for `given`, which `edited` then reads.
    put = [] if _line_of(lines, given) is not None else [
        " " * indent + one + ends
        for one in _dumped({given.rpartition(".")[2]: value}).rstrip("\n").splitlines()]
    lines[at:_end_of(lines, at, indent)] = put
    composed = "".join(lines)
    if put:
        _put(expected, given, value)
    try:
        return composed if _loaded(composed) == expected else None
    except yaml.YAMLError:
        return None


def _left_open(resolved: config.Config) -> list[str]:
    """Why a configuration is not written although the reader loads it: what it leaves open.

    ⛔ The person's ruling on issue 787, and § What a project is asked's for a suggested key: each
    is refused here and never in the reader every role runs.
    """
    said = [_NO_CEILING] if resolved.get(ALWAYS_LOADED_CEILING) is None else []
    answered = config.as_block(resolved.get(config.AT_RELEASE))
    if (resolved.get("release.carrier") == "list"
            and not {config.FULL_SUITE, config.NO_TESTS} & {
                f"{config.AT_RELEASE}.{key}" for key in answered}):
        said.append(_NO_SUITE)
    return said + [
        f"`{key}` is not stated and `{config.declined_by(key)}` does not decline it, so "
        f"{UNREAD_WITHOUT.get(key, 'what reads it reads nothing')}. State one of the two. "
        "Nothing was written."
        for key in resolved.undecided()
    ]


def _left_open_in(text: str, skills_root: str, private: Block, tracked: Block) -> list[str]:
    """What a configuration's text, as the reader resolves it, leaves open."""
    try:
        resolved = config.load_text(text, skills_root, check_paths=False,
                                    private_layer=private if _named_blocks(tracked) else None)
    except (ConfigError, OSError):
        return []
    return _left_open(resolved)


def _rules_files_over(skills_root: str, proposal: Block) -> list[str]:
    """What setup says of each rules file already over the ceiling it proposes (§ 38).

    ⛔ The ceiling is never raised to the size measured, as the recommended total is: a start is
    refused on it, so a ceiling at today's size would stop the project at the next line it adds
    and hold nothing until then.
    """
    import documents  # noqa: PLC0415 -- only a proposal reads the tree's rules files
    import rules_files  # noqa: PLC0415

    with config.open_surface(config.surface_for(skills_root)) as handle:
        default = config.surface_facts(handle.read())["defaults"].get(rules_files.CEILING_KEY)
    stated = _at(proposal, rules_files.CEILING_KEY)
    ceiling = default if stated is None else stated
    code = _at(proposal, "roots.code")
    root = os.path.join(skills_root, code) if isinstance(code, str) else skills_root
    if isinstance(ceiling, bool) or not isinstance(ceiling, int):
        return []
    try:
        sizes = rules_files.measure(
            rules_files.Tree(root), config.as_texts(documents.PROPOSED_ALWAYS_LOADED["rules"]))
    except documents.Unreadable as unread:
        return [f"The rules files went unread, so whether one is over `{rules_files.CEILING_KEY}` "
                f"is unknown: {unread} (§ 38)."]
    return [
        f"`{size.path}` holds {size.characters} characters, over the {ceiling} "
        f"`{rules_files.CEILING_KEY}` is proposed at. The proposal stays there: once this "
        "configuration is written, the next start of an item is refused until the file is split "
        "into files read on demand (§ 38)."
        for size in sizes if size.over(ceiling)]


def _merge_policy_needs(proposal: Block) -> list[str]:
    if _at(proposal, "merge.mode") != "auto_when_proven":
        return []
    if _at(proposal, "contract.scope") not in (None, "none"):
        return []
    return ["`merge.mode: auto_when_proven` reads its evidence from a criteria ledger, and this "
            "proposal keeps none (`contract.scope: none`), so every merge would still be asked "
            "about. `contract.scope: item` keeps one per item (§ 49)."]


def measure_always_loaded(skills_root: str) -> Block:
    """The always-loaded total the project's tree holds, with the block setup proposes.

    ⛔ Read through the documents carrier's own count, so the ceiling proposed is the total the
    run will hold; a `CLAUDE.md` above the code root is reported beside it and never held.
    The stated budget is read where a configuration loads, and the proposed globs otherwise.
    """
    import documents

    code_root, budget = skills_root, None
    try:
        loaded = config.load(skills_root)
    except (ConfigError, OSError):
        loaded = None
    if loaded is not None:
        code_root = loaded.code_root
        stated = loaded.get("documents.budget")
        budget = config.as_block(stated) if stated is not None else None
    measured = documents.measure_always_loaded(code_root, budget)
    measured["code_root"] = os.path.abspath(code_root)
    measured["key"] = ALWAYS_LOADED_CEILING
    measured["stated"] = (loaded.get(ALWAYS_LOADED_CEILING) if loaded is not None else None)
    return measured


def write(skills_root: str, answers: Block, *, dry_run: bool = False) -> Written:
    """The configuration, and § 28's own file where the answers carry one.

    ⛔ **Nothing is written unless every answer holds**, which is the release
    carrier's rule one artifact over and for the same reason: a configuration
    half written is worse than one not written, because the half that landed is
    what every later reader believes.

    ⛔ **And the edit is read back on two conditions rather than one**: a file
    that stops loading is put back, and so is a file that loads and **does not
    carry the change**. The second is not the first -- a configuration can state
    a key twice, where the text an edit went into is not the text the reader
    resolves -- and without it this step would report a clean write while leaving
    the resolved value untouched.
    """
    surface = config.surface_for(skills_root)
    with config.open_surface(surface) as handle:
        surface_text = handle.read()

    answer: Written = {
        "skills_root": os.path.abspath(skills_root),
        "configuration": config.CONFIG_PATH,
        "holds": False,
        "written": [],
        "changed": [],
        "report": [],
    }

    standing = shortfall(surface_text, answers)
    if standing:
        answer["report"] = standing
        answer["report"].insert(
            0,
            "Nothing was written: the answers do not carry what the surface asks "
            "for, and every key that is short is named below.",
        )
        answer["unanswered"] = True
        return answer

    tracked, private = routed(surface_text, answers)
    if private and _at(tracked, "private.carrier") != config.PRIVATE_FILE:
        answer["report"].append(
            "private.carrier: the answers carry a value at "
            + ", ".join(f"`{key}`" for key in sorted(private))
            + ", each marked `# private` on the surface, and this project states "
            "no file to resolve them from. A value a repository may not hold is "
            "routed to § 28's own file or it is not collected at all -- it is "
            "never written into the tracked one."
        )
        return answer

    # ⛔ Through the reader before anything is written, and that is the one
    # validation this module performs by asking rather than by checking: the
    # reader is what every role resolves a configuration with, so a file this
    # step wrote and the reader refuses is a project adopted into a state no role
    # can run in.
    rendered_whole = render(surface_text, tracked, mark=False)
    try:
        config.load_text(
            rendered_whole, skills_root, check_paths=False,
            private_layer=private if _named_blocks(tracked) else None,
        )
    except (ConfigError, OSError) as refused:
        answer["report"].append(
            f"the answers do not resolve through the reader every role runs on: "
            f"{refused}. Nothing was written."
        )
        return answer

    path = os.path.join(skills_root, config.CONFIG_PATH)
    existing = None
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            existing = handle.read()

    if existing is None:
        composed = render(surface_text, tracked)
        answer["changed"] = sorted(_value_paths(tracked))
        answer["report"].append(
            f"{config.CONFIG_PATH} is not in this tree, so it is rendered whole "
            "and carries this module's head marker."
        )
    else:
        exchanged: list[str] = []
        base = existing
        for given, other in _superseded(
                config.surface_facts(surface_text), config.as_block(_loaded(existing) or {}),
                tracked):
            put = _replaced(base, given, other, _at(tracked, given))
            if put is not None:
                base = put
                exchanged.append(given)
                answer["report"].append(
                    f"`{other}` is taken out of the file: `{given}` answers the same decision in "
                    "its place.")
        composed, changed, unplaced = edited(base, tracked)
        changed = exchanged + [key for key in changed if key not in exchanged]
        answer["changed"] = changed
        if unplaced:
            answer["report"].append(
                "these keys could not be placed in the file that is there: "
                + ", ".join(f"`{key}`" for key in unplaced)
                + ". A key appended blind would be stated twice, and the reader "
                "resolves one of the two copies -- so nothing was written and the "
                "keys are named for whoever edits the file."
            )
            return answer
        # ⛔ Before the no-op arm: a file already carrying every answer and leaving one of
        # these open is refused too, never read as holding (§ 38, § 11).
        still_open = _left_open_in(composed, skills_root, private, tracked) if not changed else []
        if still_open:
            answer["report"] += still_open
            return answer
        if not changed:
            answer["holds"] = True
            answer["report"].append(
                f"{config.CONFIG_PATH} already carries every answer, so nothing "
                "was written and the tree is unchanged. ⚠️ Asserted on the bytes "
                "rather than reported: the file is not rewritten at all."
            )
            return answer
        answer["report"].append(
            f"{config.CONFIG_PATH} is edited key by key: "
            + ", ".join(f"`{key}`" for key in changed)
            + ". Its comments, its key order and its terminator are its own and "
            "are not rewritten."
        )

    # The read-back, taken against the text that is about to be written rather
    # than after writing it: a refusal then costs nothing, where a refusal after
    # the write costs a restore.
    try:
        # ⚠️ A named block is read at load, from a file this step has not
        # written yet, so the layer about to be written is handed in.
        loaded = config.load_text(
            composed, skills_root, check_paths=False,
            private_layer=private if _named_blocks(tracked) else None,
        )
    except (ConfigError, OSError) as refused:
        answer["report"].append(
            f"the edit would leave a file the reader refuses: {refused}. Nothing "
            "was written."
        )
        return answer
    left_open = _left_open(loaded)
    if left_open:
        answer["report"] += left_open
        return answer
    # ⛔ A key the project resolves from § 28's own file is **not** read back
    # here, and that is the facet rather than a gap: the tracked file states its
    # shape and the value comes from a file this step has not written yet, so a
    # comparison against the tracked text would refuse every project with a
    # private layer. ⚠️ And a key the reader cannot resolve at all is reported as
    # unread rather than as wrong -- § 11's rule, and the write proceeds because
    # it is an act that can be made again.
    resolved_elsewhere = set(config.as_texts(_at(tracked, "private.keys")))
    blocks = _named_blocks(tracked)
    missing: list[str] = []
    unread: list[str] = []
    for key in answer["changed"]:
        if key in resolved_elsewhere or any(
            key == block or key.startswith(f"{block}.") for block in blocks
        ):
            continue
        try:
            # ⚠️ A key § 46 marks `# unread` resolves to its default whatever the
            # file states, so what the file carries is read off the reader's
            # record of the stated value: the file is what this step wrote, and
            # the resolution is the reader's act on top of it.
            got = loaded.unread[key] if key in loaded.unread else loaded.get(key)
        except (ConfigError, OSError) as refused:
            unread.append(f"`{key}` ({refused})")
            continue
        if got != _at(tracked, key):
            missing.append(key)
    if unread:
        answer["report"].append(
            "the edit could not be read back for " + ", ".join(unread)
            + ". ⛔ Not read as agreement: what the reader resolves for those keys "
            "is unestablished, and the write below is an act that can be made "
            "again."
        )
    if missing:
        answer["report"].append(
            "the edit would leave a file that loads and does not carry "
            + ", ".join(f"`{key}`" for key in missing)
            + " -- the text it went into is not the text the reader resolves, "
            "which a configuration stating a key twice produces. Nothing was "
            "written."
        )
        return answer

    answer["holds"] = True
    if dry_run:
        answer["report"].append(
            "Nothing was written: this was a plan. The report above is what the "
            "write would do."
        )
        return answer

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(composed)
    answer["written"].append(config.CONFIG_PATH)

    if private:
        where = _at(tracked, "private.source")
        if not isinstance(where, str):  # pragma: no cover -- the reader requires it
            raise TypeError(f"private.source is {where!r}, not a path")
        full = where if os.path.isabs(where) else os.path.join(skills_root, where)
        full = os.path.expanduser(os.path.expandvars(full))
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(config._dump_yaml(
                {key: value for key, value in sorted(private.items())},
                sort_keys=False, allow_unicode=True,
            ))
        answer["written"].append(where)
        answer["report"].append(
            f"{len(private)} value(s) a repository may not hold went to {where} "
            "and to no tracked file (§ 28)."
        )
    return answer


def unmark(skills_root: str) -> Unmarked:
    """Take this module's head marker out, leaving the configuration itself.

    ⛔ **The marker and never the file.** Removing a project's configuration is
    removing its adoption, which is a person's act rather than a step's -- so
    what is removable here is the claim that this module wrote the file, which is
    one of the things that has to be unpicked when a plugin is retired.
    """
    path = os.path.join(skills_root, config.CONFIG_PATH)
    if not os.path.isfile(path):
        return {"holds": False, "report": [
            f"{config.CONFIG_PATH} is not in this tree, so there is no marker to "
            "take out."
        ]}
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    if not _marked(text):
        return {"holds": True, "report": [
            f"{config.CONFIG_PATH} carries no marker of this module's, so nothing "
            "was changed. ⚠️ Not a failure: a file a person wrote is edited key by "
            "key here and never marked, so an unmarked configuration is the "
            "ordinary state of a project that was configured by hand."
        ]}
    lines = text.splitlines(keepends=True)
    kept = [line for line in lines[:2] if f"{MARKER}:" not in line
            and "edits here are kept" not in line]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("".join(kept + lines[2:]))
    return {"holds": True, "report": [
        f"the head marker was taken out of {config.CONFIG_PATH}; the "
        "configuration itself is untouched."
    ]}


# --- the proposal -----------------------------------------------------------
#
# ⛔ **A proposal is offered and never taken.** Every value it carries is shown
# with where it came from, and writing it is still `write`'s act on answers a
# person handed over -- so a value proposed here is a value the person confirmed
# by handing the proposal back, which is their decision as much as an answer
# typed out is. What stays forbidden is the silent half: a value this module
# picked that no report names.
#
# ⛔ **And every refusal here is the reader's own.** This section states no rule
# about what a configuration may hold: it asks the reader, which is the one
# statement of those rules, and turns what the reader says into a question that
# is dropped, reopened or added. A constraint written out a second time here
# would be free to disagree with the one that refuses the write.

# Where one proposed value came from. The four the reply names, and the one a
# person's own answer carries.
FROM_READ, FROM_SIBLING, FROM_DEFAULT, FROM_ANSWER, FROM_FILE = (
    "read", "sibling", "default", "answered", "stated",
)

# What a sibling's configuration states that is **that project's own** and so is
# never proposed here. ⛔ Each is a decision rather than a shape a parser could
# find, which is why the reason sits beside it -- `COLLECTIONS`' own placement.
# ⚠️ The directories § 40 offers per repository join this at run time, read off
# the reader's own list rather than spelled again.
NOT_CARRIED: dict[str, str] = {
    "roots":
        "where this project's code sits is read from its own tree (§ 1)",
    "host.kind":
        "the host is read from this project's own remote (§ 2)",
    "host.repo":
        "the slug is read from this project's own remote (§ 2)",
    "host.checks":
        "the workflows are the ones this project's own tree defines (§ 2)",
    config.TYPE_CHECK_KEY:
        "a checker covers this project's own paths, read from its own tree (§ 54)",
    config.PERFORMANCE_KEY:
        "a limit is one project's own product, never another's (§ 60)",
    config.PRODUCT_DOCUMENTS_KEY:
        "the documents that describe a product are that project's own (§ 62)",
    config.FULL_SUITE:
        "the suites are the ones this project's own tree runs (§ 56)",
    config.NO_TESTS:
        "whether a project has tests is its own fact (§ 56)",
}

TESTING_WORDS = frozenset({
    "test", "tests", "testing", "tested", "selftest", "unittest", "pytest", "tox", "nox", "jest",
    "vitest", "mocha", "rspec", "phpunit", "playwright", "cypress", "spec", "specs", "suite",
    "suites", "e2e"})

MEASURING_WORDS = frozenset({"bench", "benchmark", "benchmarks", "perf", "performance"})
PERFORMANCE_STOP = "A performance target is missed, unread, or not yet measured for this commit."

# § 54's proposal: the configuration files that say which checker a tree already
# carries, and what each proposes. ⛔ The checker reads its own configuration, so
# the command proposed carries no flag of its own; only where the tree carries
# neither is the default proposed, and the default is the strict one.
MYPY_FILES = ("mypy.ini", ".mypy.ini")
PYRIGHT_FILES = ("pyrightconfig.json",)
SECTIONED = (("setup.cfg", "[mypy", "mypy"), ("pyproject.toml", "[tool.mypy", "mypy"),
             ("pyproject.toml", "[tool.pyright", "pyright"))
DEFAULT_CHECKER = "mypy --strict"
TYPE_CHECK_STOP = "The static type check is red or did not run for this commit."

# What a sibling states that names something outside any repository -- a board,
# a machine, a document -- or that § What a project is asked has each project
# decide for itself. ⛔ Offered with the question and never proposed: a
# sibling's board accepted unread is another project's backlog written to, and a
# sibling's target is another project's machine deployed to, each having done
# something plausible first.
OFFERED_FROM_SIBLING: dict[str, str] = {
    "tracker.project":
        "the project a tracker is addressed by is each repository's own (§ 3)",
    "tracker.project_key":
        "the key a tracker is addressed by is each repository's own (§ 3)",
    "tracker.board":
        "the board a tracker is addressed by is each repository's own (§ 3)",
    "tracker.lists":
        "a board's lists are that board's own (§ 3)",
    "deploy":
        "a deploy target names a machine and the command that reaches it (§ 33)",
    "verify.identity":
        "what a target is judged on is keyed by that project's own targets (§ 33)",
    "verify.browser":
        "the instrument is keyed by that project's own targets (§ 33)",
    "billing.projects":
        "which projects a period spans is that project's own list (§ 37)",
    "ordering.record.document":
        "the document an order is kept in is that project's own file (§ 40)",
    "context.window":
        "whether a window is held to a size, and which, is each project's own decision (§ 11)",
}

# What `_refusal` names where the reader could not read a trial at all, which
# is neither a refusal of a key nor an acceptance.
UNREADABLE = "<the reader>"

# How far the walk below goes before it stops and says so.
WALK_LIMIT = 80
OPTION_LIMIT = 16

INDEXED = re.compile(r"\[\d+\]")


class Sibling(TypedDict):
    """One configured project beside this one, and how closely it matches."""

    name: str
    path: str
    stack: float
    host: bool
    owner: bool


class Tagged(TypedDict):
    """One proposed value, with where it came from."""

    key: str
    value: Value
    source: str
    because: str


class Refused(TypedDict):
    """One value the reader refused, taken back out of the proposal."""

    key: str
    value: Value
    source: str
    because: str


class Decision(TypedDict, total=False):
    """One thing a person is asked: a question, and the keys that follow from it."""

    key: str
    section: str
    question: str
    menu: Value | Sequence[Value]
    menu_from: str | None
    required: bool
    private: bool
    absent_case: str | None
    offered: Value
    follows: list[str]
    then_asks: dict[str, list[str]]
    dropped: dict[str, str]
    owed_because: str
    refused: Value
    refused_because: str
    sibling_states: Value
    sibling: str
    sibling_because: str


class Proposal(TypedDict):
    """The whole configuration this project is offered, and what is left to ask."""

    skills_root: str
    configured: bool
    search_root: str
    sibling: Sibling | None
    siblings: list[Sibling]
    interrogation: list[Reading]
    proposal: Block
    values: list[Tagged]
    defaults: list[Tagged]
    left_unset: list[Tagged]
    refused: list[Refused]
    to_ask: list[Decision]
    decisions: int
    keys_behind_them: int
    plan: Written
    report: list[str]


def _over(base: Value, top: Value) -> Value:
    """`top` laid over `base`: a mapping is merged, anything else replaces.

    ⚠️ A list replaces whole, for the reason `_value_paths` reads one as a
    value: an entry's position carries meaning, so merging two lists would be
    choosing which entry each one names.

    ⛔ **And a block answered under another kind replaces whole.** The keys
    beside a `carrier` or a `kind` are that carrier's, so an answer of `label`
    laid over a sibling's `field` block would keep the field's keys under a
    carrier that reads none of them -- and hide the label's own from the
    reader, which then has nothing to ask for.
    """
    if isinstance(base, dict) and isinstance(top, dict):
        if any(
            name in top and name in base and top[name] != base[name]
            for name in DISCRIMINATORS
        ):
            return top
        merged: Block = dict(base)
        for key, value in top.items():
            merged[key] = _over(merged.get(key), value) if key in merged else value
        return merged
    return top


def _copied(value: Value) -> Value:
    return copy.deepcopy(value)


def _raw_parts(key: str) -> list[str | int]:
    """A reader's own key -- `tiers[0].tier` -- as the steps that reach it."""
    parts: list[str | int] = []
    for segment in key.split("."):
        name, _, rest = segment.partition("[")
        parts.append(name)
        for index in re.finditer(r"\d+", rest):
            parts.append(int(index.group()))
    return parts


def _raw_at(data: Value, key: str) -> Value:
    """What a block states at a key as the reader spells it, or `None`."""
    node = data
    for part in _raw_parts(key):
        if isinstance(part, int):
            if not isinstance(node, list) or part >= len(node):
                return None
            node = node[part]
        else:
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
    return node


def _settable(key: str) -> str:
    """The path a reader's key is put at or taken from: up to the list it is inside.

    ⚠️ A key inside a list is answered by the list, which is edited whole, so
    what is reopened for `tiers[0].tier` is `tiers`.
    """
    return key.split("[", 1)[0]


def _taken_out(data: Block, path: str) -> None:
    """Take one dotted path out, and every block above it that this empties.

    ⚠️ `_unset` leaves an emptied block in place, because a project that wrote
    one has said something. Here the block was a sibling's and what emptied it
    is this module declining to carry its one key, so an empty block left
    behind would be a statement nobody made.
    """
    _unset(data, path)
    parts = path.split(".")
    for depth in range(len(parts) - 1, 0, -1):
        above = ".".join(parts[:depth])
        if _at(data, above) == {}:
            _unset(data, above)
        else:
            break


def _put(data: Block, path: str, value: Value) -> None:
    """State one dotted path in a block, making the mappings above it."""
    *parents, leaf = path.split(".")
    node = data
    for name in parents:
        inner = node.get(name)
        if not isinstance(inner, dict):
            inner = {}
            node[name] = inner
        node = inner
    node[leaf] = value


def _pattern(key: str) -> str:
    """A reader's key as the surface declares it: no index, and `*` for a chosen name."""
    return normalized(INDEXED.sub("", key))


def _stack(root: str) -> dict[str, int]:
    """What a tree is made of: how many files it tracks under each extension.

    ⛔ Counted and never named: a table of build files here would be this module
    deciding which stacks exist. Two trees built the same way track the same
    kinds of file in the same proportions, whatever the kinds are.
    """
    listed = _git(root, "ls-files")
    names = listed.splitlines() if listed else []
    if not names:
        try:
            names = [one for one in os.listdir(root) if not one.startswith(".")]
        except OSError:
            names = []
    counted: dict[str, int] = {}
    for name in names:
        base = os.path.basename(name)
        kind = os.path.splitext(base)[1] or base
        counted[kind] = counted.get(kind, 0) + 1
    return counted


def _alike(one: dict[str, int], other: dict[str, int]) -> float:
    """How alike two trees' makeups are, from 0 to 1."""
    kinds = set(one) | set(other)
    most = sum(max(one.get(kind, 0), other.get(kind, 0)) for kind in kinds)
    if not most:
        return 0.0
    return sum(min(one.get(kind, 0), other.get(kind, 0)) for kind in kinds) / most


def sibling_candidates(
    skills_root: str, search_root: str, detected: dict[str, Value],
) -> tuple[list[tuple[Sibling, Block]], list[str]]:
    """Every configured project under the search root, best match first.

    ⛔ **Stack first, then host**: two projects built the same way share their
    checks, their tiers and their deploy shape, which is most of a
    configuration, while two on one host share a landing method. The match is
    reported with both halves, so a person sees why a sibling was preferred.
    """
    found: list[tuple[Sibling, Block]] = []
    report: list[str] = []
    here = os.path.realpath(skills_root)
    try:
        entries = sorted(os.listdir(search_root))
    except OSError as error:
        return [], [f"{search_root} could not be listed ({error}), so no sibling was read."]
    mine = _stack(skills_root)
    repo = detected.get("host.repo")
    owner = repo.split("/", 1)[0] if isinstance(repo, str) and "/" in repo else None
    for name in entries:
        root = os.path.join(search_root, name)
        path = os.path.join(root, config.CONFIG_PATH)
        if os.path.realpath(root) == here or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                stated = _loaded(handle.read())
        except (OSError, ConfigError, yaml.YAMLError, UnicodeDecodeError) as error:
            report.append(f"{name}: its configuration could not be read ({error}), so it is no candidate.")
            continue
        if not isinstance(stated, dict):
            report.append(f"{name}: its configuration is not a block of keys, so it is no candidate.")
            continue
        theirs = _at(stated, "host.repo")
        same_host = (
            detected.get("host.kind") is not None
            and _at(stated, "host.kind") == detected.get("host.kind")
        )
        same_owner = (
            owner is not None and isinstance(theirs, str)
            and theirs.split("/", 1)[0] == owner
        )
        stack = _alike(mine, _stack(root))
        found.append(({
            "name": name,
            "path": root,
            "stack": round(stack, 3),
            "host": same_host,
            "owner": same_owner,
        }, stated))
    found.sort(key=_best_first)
    return found, report


def _best_first(pair: tuple[Sibling, Block]) -> tuple[float, bool, bool, str]:
    """The order siblings are ranked in: makeup, then host, then owner, then name.

    ⛔ An order and never a sum: a weight would let a sibling on this host
    outrank one built the same way, which is the preference the surface states
    the other way round.
    """
    about = pair[0]
    return -about["stack"], not about["host"], not about["owner"], about["name"]


def _backdrop(answers: Block) -> Block:
    """A whole configuration for the reader to read a partial one against.

    ⚠️ The shipped example for the tracker the answers state, or the one for no
    tracker. It is never output: every block the answers state replaces its
    block here, so what the reader says is about the answers, and a block they
    do not state yet is read as some project's rather than as missing.
    """
    kind = _at(answers, "tracker.kind")
    names = _examples()
    wanted = next(
        (name for name in names if os.path.splitext(name)[0] == kind), "none.yaml",
    )
    return _an_example(wanted)


def _refusal(
    surface_text: str, skills_root: str, answers: Block, backdrop: Block,
) -> ConfigError | None:
    """What the reader refuses these answers for, read against the backdrop, or `None`."""
    whole: Block = dict(backdrop)
    whole.update(answers)
    # ⚠️ Routed as the write routes it, where the project states § 28's file.
    # Where it states none the value is left in place for the trial alone: the
    # reader would otherwise report a key the answers carry as missing, and
    # what is actually short -- the private layer -- is `propose`'s to ask.
    tracked: Block = whole
    private: Block = {}
    if _at(whole, "private.carrier") == config.PRIVATE_FILE:
        tracked, private = routed(surface_text, whole)
    try:
        config.load_text(
            render(surface_text, tracked, mark=False), skills_root, check_paths=False,
            private_layer=private if _named_blocks(tracked) else None,
        )
    except ConfigError as refused:
        return refused
    except OSError as error:
        return ConfigError(UNREADABLE, str(error))
    except (TypeError, ValueError, AttributeError, KeyError, IndexError) as error:
        # ⚠️ A shape the reader has no refusal for and falls over on. Only a
        # stand-in produces one here -- a value no person gave -- and it is
        # answered as unreadable so the walk tries another, never as accepted.
        return ConfigError(UNREADABLE, f"{type(error).__name__}: {error}")
    return None


ALTERNATION = re.compile(r"[\w-]+(?: \| [\w-]+)+")


def _stand_ins(every: dict[str, Question], pattern: str, because: str = "") -> list[Value]:
    """Values to try at a key the reader asks for, so the walk can go on past it.

    ⛔ Never output and never written: a stand-in exists to find out what the
    reader asks for *next*, which is the whole of what makes a follow-up
    question arrive with the one it follows.
    """
    question = every.get(pattern)
    tried: list[Value] = []
    menu = question["menu"] if question else None
    if isinstance(menu, (list, tuple)):
        members = [one for one in menu if isinstance(one, (str, int, bool))]
        # The absent case first: it asks for nothing after it, so the walk
        # learns what the reader wants beside the facet rather than inside it.
        tried += [one for one in members if one == ABSENT]
        tried += [one for one in members if one != ABSENT][:3]
        tried += [[one] for one in members[:1]]
    # ⚠️ And the words the reader's own refusal offers -- `automatic | asked` --
    # which is the reader stating a closed set this module has no other copy of.
    for stated in ALTERNATION.finditer(because):
        tried += [one for one in stated.group().split(" | ") if one != ABSENT][:3]
    tried += ["a-stand-in", ["a-stand-in"], [], 1, True, {"a-stand-in": "a-stand-in"}]
    return tried


def _stood_in(trial: Block, at: str, stand_in: Value) -> Block:
    """A trial with one stand-in placed, and its reason where it is an absence."""
    attempt: Block = config.as_block(_copied(trial))
    _put(attempt, at, stand_in)
    facet, _, leaf = at.rpartition(".")
    if stand_in == ABSENT and leaf == "carrier" and facet:
        _put(attempt, f"{facet}.absent_reason", "a-stand-in")
    return attempt


def _follows_a_stand_in(placed: list[str], key: str, because: str) -> bool:
    """Whether what the reader asks for is a consequence of a stand-in, not of the answers.

    ⛔ A stand-in is this module's guess at a value nobody gave, so a key the
    reader wants *because of* one is no question for a person: it is under the
    block a stood-in discriminator opened, or the reader's own words name the
    stand-in. Reporting it would ask about a carrier nobody chose.
    """
    for at in placed:
        facet, _, leaf = at.rpartition(".")
        if leaf in DISCRIMINATORS and facet and key.startswith(f"{facet}."):
            return True
        if f"`{at}`" in because:
            return True
    return "a-stand-in" in because


def _walk(
    surface_text: str, skills_root: str, answers: Block, backdrop: Block,
    every: dict[str, Question], sources: dict[str, tuple[str, str]],
) -> tuple[list[Refused], dict[str, str], list[str], Block]:
    """Ask the reader about the proposal until it accepts or stops making progress.

    What comes back is `(the values it refused, the keys it asks for, a report,
    the answers with every stand-in the walk placed)` -- the last for a caller
    that has to ask the reader one more thing against the same backdrop.
    ⛔ A refused value is **taken out** of `answers`, which is what reopens its
    question; a key asked for is left unstated and named.

    ⚠️ A refusal of a *stated* value that rests on a stand-in -- the reader's
    words name one -- proves nothing about that value, so the walk stops there
    and says so. The next run, with the asked-for keys answered, reads it clean.
    """
    refused: list[Refused] = []
    owed: dict[str, str] = {}
    report: list[str] = []
    trial: Block = config.as_block(_copied(answers))
    filled = False
    placed: list[str] = []
    for _step in range(WALK_LIMIT):
        said = _refusal(surface_text, skills_root, trial, backdrop)
        if said is None:
            return refused, owed, report, trial
        key = str(said.key)
        because = " ".join(str(said).split())
        if key == UNREADABLE:
            report.append(f"the reader's walk stopped: the reader could not read the proposal ({because}).")
            return refused, owed, report, trial
        at = _settable(key)
        top = at.split(".", 1)[0]
        if _raw_at(answers, key) is not None and _raw_at(trial, key) == _raw_at(answers, key):
            source, _note = _source_of(sources, at)
            # ⚠️ A refusal that rests on a stand-in proves nothing about the
            # value it names, and a value a person stated is never taken out on
            # that evidence. One a sibling or a default supplied is: the
            # proposal is built again on every run, so it is back on the next.
            rests = filled and _follows_a_stand_in(placed, at, because)
            if source == FROM_READ or (rests and source in (FROM_ANSWER, FROM_FILE)):
                report.append(
                    f"the reader's walk stopped at `{key}`"
                    + (", on a refusal that rests on a stand-in, so nothing is "
                       "concluded about it" if rests
                       else ", a value this project's own tree states")
                    + f": {because}"
                )
                return refused, owed, report, trial
            facet, _, leaf = at.rpartition(".")
            if leaf in DISCRIMINATORS and facet:
                # The keys beside a refused carrier were that carrier's, so the
                # block goes back to being asked as one thing.
                at = facet
            refused.append({
                "key": at, "value": _copied(_raw_at(answers, at)),
                "source": source, "because": because,
            })
            _unset(answers, at)
            _unset(trial, at)
            continue
        if top not in answers and _raw_at(trial, key) is not None:
            # The backdrop's own block, which the answers do not state: nothing
            # here is about this project.
            report.append(
                f"the reader's walk stopped at `{key}`, in a block the proposal "
                f"does not state yet: {because}"
            )
            return refused, owed, report, trial
        pattern = _pattern(key)
        moved = False
        for stand_in in _stand_ins(every, pattern, because):
            attempt = _stood_in(trial, at, stand_in)
            again = _refusal(surface_text, skills_root, attempt, backdrop)
            if again is None or _settable(str(again.key)) not in (at, UNREADABLE):
                trial = attempt
                moved = True
                break
        if not _follows_a_stand_in(placed, at, because):
            owed.setdefault(pattern, because)
        placed.append(at)
        filled = True
        if not moved:
            report.append(
                f"the reader's walk stopped at `{key}`, which no stand-in "
                f"satisfies: {because}"
            )
            return refused, owed, report, trial
    report.append(
        f"the reader's walk stopped after {WALK_LIMIT} steps without the reader "
        "accepting, so what it asks for beyond them is unestablished."
    )
    return refused, owed, report, trial


def _source_of(sources: dict[str, tuple[str, str]], path: str) -> tuple[str, str]:
    """Where the value at a path came from: the nearest statement at or above it."""
    parts = path.split(".")
    for depth in range(len(parts), 0, -1):
        found = sources.get(".".join(parts[:depth]))
        if found:
            return found
    under = sorted(
        {found for key, found in sources.items() if key.startswith(f"{path}.")}
    )
    return under[0] if under else (FROM_ANSWER, "")


def _option(
    surface_text: str, skills_root: str, answers: Block, walked: Block, backdrop: Block,
    every: dict[str, Question], key: str, option: Value,
) -> tuple[str | None, list[str]]:
    """Whether the reader would refuse one option of a menu, and what it asks for under it.

    `(why the option is dropped, or None; the keys that option then asks)`.
    ⛔ Dropped on two readings and no third: the reader refuses the option
    itself, or it names a value the answers already state **outside** this
    key's own block, so no later answer under the option can clear it.
    """
    facet = key.rpartition(".")[0]
    # ⚠️ Against the walked answers, so the reader gets as far as this option:
    # read against the bare ones it would stop at the first key anything else
    # still owes. The facet's own stand-ins come out first, being the walk's
    # guess at the very thing this trial varies.
    trial: Block = config.as_block(_copied(walked))
    if facet and _at(answers, facet) is None:
        _unset(trial, facet)
    trial = _stood_in(trial, key, option)
    asks: list[str] = []
    for _step in range(OPTION_LIMIT):
        said = _refusal(surface_text, skills_root, trial, backdrop)
        if said is None:
            return None, asks
        named = str(said.key)
        at = _settable(named)
        because = " ".join(str(said).split())
        if named == UNREADABLE:
            return None, asks
        inside = at == facet or at.startswith(f"{facet}.") if facet else at == key
        if not inside:
            stated = _raw_at(answers, named) is not None or (
                _raw_at(answers, at.rpartition(".")[0] or at) is not None
            )
            return (because if stated else None), asks
        if at == key:
            return because, asks
        moved = False
        for stand_in in _stand_ins(every, _pattern(named), because):
            attempt = _stood_in(trial, at, stand_in)
            again = _refusal(surface_text, skills_root, attempt, backdrop)
            if again is None or _settable(str(again.key)) not in (at, UNREADABLE):
                trial = attempt
                moved = True
                break
        if _pattern(named) not in asks:
            asks.append(_pattern(named))
        if not moved:
            # ⚠️ Not a reason to drop the option: a stand-in is a crude value,
            # and a key none of them satisfies may be one a person's own answer
            # does. What is known is that the option asks for the key.
            return None, asks
        if _pattern(named) not in asks:
            asks.append(_pattern(named))
    return None, asks


def _group(answers: Block, path: str) -> str:
    """The decision a standing question belongs to: the shortest prefix nothing states.

    ⛔ This is what makes the count a count of decisions. Every key under a
    block nobody has addressed follows from one answer -- whether the project
    carries the block at all -- so they are one thing to ask and not one each.
    """
    parts = absolute(path).split(".")
    for depth in range(1, len(parts) + 1):
        prefix = ".".join(parts[:depth])
        stated = _at(answers, prefix)
        # ⚠️ A block naming its carrier alone has not addressed what the carrier
        # reads, so those keys are one decision under it too.
        if stated is None or (depth < len(parts) and _names_its_carrier_alone(stated)):
            return prefix
    return absolute(path)


def _checker_in(root: str) -> tuple[str | None, str]:
    """Which checker the tree's own configuration names, and the file that says so (§ 54)."""
    for name in MYPY_FILES:
        if os.path.isfile(os.path.join(root, name)):
            return "mypy", name
    for name in PYRIGHT_FILES:
        if os.path.isfile(os.path.join(root, name)):
            return "pyright", name
    for name, header, checker in SECTIONED:
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            if any(line.strip().startswith(header) for line in handle):
                return checker, name
    return None, ""


def proposed_type_check(root: str, calls: list[str]) -> tuple[Block, str]:
    """§ 54's entry for Python, from what the tree carries and what the commands name.

    The paths are the `.py` scripts the configuration's commands name, and the
    code root where a command names none (`python3 -m …`). Returns the facet
    and where its command came from.
    """
    paths: list[str] = []
    for command in calls:
        # ⚠️ A script is named relative to where its command stands, so a `cd`
        # earlier in the same command moves it; and a path outside the code root
        # is nothing a checker entry can cover (§ 54's paths are relative to it).
        at = ""
        for part in config.COMMAND_SEPARATORS.sub("\n", command).splitlines():
            words = config.command_words(part)
            if len(words) == 2 and words[0] == "cd":
                moved = os.path.expanduser(words[1])
                at = moved if os.path.isabs(moved) else os.path.normpath(os.path.join(at, moved))
                continue
            for word in words:
                if not word.endswith(".py") or config.toolkit_own(word):
                    continue
                # A `~` word is a home path, as the reader reads it (§ 54), never a
                # directory named `~` under the code root.
                if os.path.isabs(os.path.expanduser(word)) or os.path.isabs(at):
                    continue
                placed = os.path.normpath(os.path.join(at, word))
                if placed.startswith("..") or placed in paths:
                    continue
                paths.append(placed)
    covered = paths or ["."]
    checker, source = _checker_in(root)
    command = " ".join([checker or DEFAULT_CHECKER, *covered])
    because = (
        f"`{source}` in this tree configures {checker}, which reads it"
        if checker
        else f"the tree configures no checker, so § 54's default, {DEFAULT_CHECKER}"
    )
    facet: Block = {
        "carrier": config.TYPE_CHECK_CHECKER,
        "checkers": [{"language": "python", "command": command, "paths": list(covered)}],
    }
    return facet, because


def _with_type_check_done(done: Value) -> list[Value]:
    """`done` with § 54's check in it, before `merged` where the list has one."""
    entries = list(config.as_list(done))
    if any(
        isinstance(entry, dict) and entry.get("check") == config.TYPE_CHECK_DONE
        for entry in entries
    ):
        return entries
    check: Value = {
        "check": config.TYPE_CHECK_DONE, "answered_by": "procedure", "stop": TYPE_CHECK_STOP,
    }
    at = next(
        (index for index, entry in enumerate(entries)
         if isinstance(entry, dict) and entry.get("check") == "merged"),
        len(entries),
    )
    return [*entries[:at], check, *entries[at:]]


def measuring_scripts(root: str) -> list[str]:
    found: list[str] = []

    def measures(name: str) -> bool:
        return bool(MEASURING_WORDS & set(re.split(r"[^a-z0-9]+", name.lower())))

    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as handle:
            loaded: object = json.load(handle)
        scripts = config.as_block(config.as_block(config.as_value(loaded)).get("scripts"))
        found.extend(f"`{name}` in `package.json`, which runs `{command}`"
                     for name, command in scripts.items() if measures(name))
    except (OSError, ValueError):
        pass
    for name in ("Makefile", "makefile", "GNUmakefile"):
        if name not in _listed(root):
            continue
        with open(os.path.join(root, name), encoding="utf-8", errors="replace") as handle:
            for text in handle:
                target = re.match(r"([A-Za-z0-9_.-]+)\s*:(?!=)", text)
                if target is not None and measures(target.group(1)):
                    found.append(f"`{target.group(1)}` in `{name}`")
    return found


def _listed(root: str) -> list[str]:
    try:
        return os.listdir(root)
    except OSError:
        return []


def _with_performance_done(done: Value, targets: bool) -> list[Value]:
    entries = list(config.as_list(done))
    named = [entry for entry in entries
             if isinstance(entry, dict) and entry.get("check") == config.PERFORMANCE_DONE]
    if not targets:
        return [entry for entry in entries if entry not in named]
    if named:
        return entries
    check: Value = {
        "check": config.PERFORMANCE_DONE, "answered_by": "procedure", "stop": PERFORMANCE_STOP,
    }
    at = next(
        (index for index, entry in enumerate(entries)
         if isinstance(entry, dict) and entry.get("check") == "merged"),
        len(entries),
    )
    return [*entries[:at], check, *entries[at:]]


def _tests(*said: Value) -> bool:
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", " ".join(config.as_text(one) for one in said))
    return bool(TESTING_WORDS & set(re.split(r"[^a-z0-9]+", words.lower())))


def proposed_full_suite(proposal: Block) -> tuple[list[Value], list[str]]:
    def spelled(value: Value) -> str:
        return " ".join(config.as_text(value).split())

    tiers = [one for one in config.as_blocks(_at(proposal, "test_tiers.tiers"))
             if one.get("tier") != config.PERSON_JUDGED_TIER]
    named = [config.as_text(one.get("tier")) for one in tiers]
    listed: list[Value] = [{"tier": tier} for place, tier in enumerate(named)
                           if tier and tier not in named[:place]]
    workflows = {spelled(one.get("workflow")) for one in tiers if one.get("workflow")}
    commands = {spelled(one.get("command")) for one in tiers if one.get("command")}
    left_out: list[str] = []
    mirrored: set[str] = set()
    for check in config.as_blocks(_at(proposal, "host.checks")):
        name = spelled(check.get("workflow"))
        runs = {spelled(one.get("mirrors")) for one in [check, *config.as_blocks(check.get("jobs"))]
                if spelled(one.get("mirrors"))}
        mirrored |= runs
        if not name or name in workflows or (runs and runs <= commands):
            continue
        workflows.add(name)
        if _tests(name, *sorted(runs)):
            listed.append({"workflow": check.get("workflow")})
            commands |= runs
        else:
            left_out.append(f"`{name}`")
    for local in config.as_blocks(_at(proposal, "checks_local")):
        command = spelled(local.get("command"))
        if not command or command in commands or command in mirrored:
            continue
        commands.add(command)
        if _tests(command):
            listed.append({"command": local.get("command")})
        else:
            left_out.append(f"`{command}`")
    return listed, left_out


AGENT_ROWS_BECAUSE = "§ 57 gives each shipped agent a default row, written out as a value"


def _agent_rows(proposal: Block, sources: dict[str, tuple[str, str]]) -> list[Tagged]:
    """§ 57's agent rows written into `levels.stated`, one entry per shipped agent, both halves.

    ⛔ A level left to the row would read as an absence in the file, so every shipped agent is
    given an entry carrying its model and its effort, and a half an entry already states is kept
    while the half it leaves out is filled from the row. The rows are `levels.py`'s, never spelled
    here. Called only for a project with no configuration yet: a configured project's file is its
    own, the blocks it leaves out included, so proposing over it changes nothing it did not state.
    """
    import levels as levels_carrier

    stated = _at(proposal, config.LEVELS_STATED)
    entries: list[Block] = [
        config.as_block(_copied(one)) for one in (stated if isinstance(stated, list) else [])
        if isinstance(one, dict)
    ]
    added: list[Tagged] = []
    for name, (model, effort) in levels_carrier.AGENT_DEFAULTS.items():
        entry = next((one for one in entries if one.get("agent") == name), None)
        if entry is None:
            entry = {"agent": name}
            entries.append(entry)
        filled = False
        for half, value in (("model", model), ("effort", effort)):
            if entry.get(half) is None:
                entry[half] = value
                filled = True
        if filled:
            added.append({"key": f"{config.LEVELS_STATED}.{name}", "value": _copied(entry),
                          "source": FROM_DEFAULT, "because": AGENT_ROWS_BECAUSE})
    if added:
        written: list[Value] = [*entries]
        _put(proposal, config.LEVELS_STATED, written)
        sources.setdefault(config.LEVELS_STATED, (FROM_DEFAULT, AGENT_ROWS_BECAUSE))
    return added


def product_documents(root: str) -> list[str]:
    import product_documents as carrier

    try:
        return carrier.patterns(carrier.Files(root).names())
    except carrier.Unreadable:
        return []


def propose(
    skills_root: str, answers: Block | None = None, *,
    search_root: str | None = None, sibling: str | None = None,
) -> Proposal:
    """A whole configuration for this project, and the few things left to ask.

    ⛔ **Built from four places, most trusted last, and every value says which**:
    the sibling that matches best, what the interrogation read, the surface's
    own defaults for a block nothing else states, and the answers a person has
    given so far, which win over all of it. The file a configured project
    already has stands between: each block it states is its own, whole.

    ⛔ **Then held to the reader before anything is asked**, which is what keeps
    a question from being put whose answer the write would refuse.
    """
    surface = config.surface_for(skills_root)
    with config.open_surface(surface) as handle:
        surface_text = handle.read()
    facts = config.surface_facts(surface_text)
    given: Block = config.as_block(_copied(answers or {}))
    report: list[str] = []
    sources: dict[str, tuple[str, str]] = {}

    configured = config.configured(skills_root)
    stated: Block = {}
    if configured:
        with open(os.path.join(skills_root, config.CONFIG_PATH), encoding="utf-8") as handle:
            stated = config.as_block(_loaded(handle.read()))

    # The readings, taken against everything stated so far so the tracker can be
    # addressed where the answers or the file address it.
    seen = interrogate(skills_root, config.as_block(_over(stated, given)))
    detected = seen["detected"]

    where = os.path.abspath(
        search_root if search_root else os.path.dirname(os.path.abspath(skills_root))
    )
    ranked, unread = sibling_candidates(skills_root, where, detected)
    report += unread
    chosen: tuple[Sibling, Block] | None = None
    if sibling:
        wanted = os.path.realpath(sibling if os.path.isabs(sibling) else os.path.join(where, sibling))
        chosen = next(
            (pair for pair in ranked if os.path.realpath(pair[0]["path"]) == wanted), None,
        )
        if chosen is None:
            report.append(
                f"`{sibling}` is no configured project under {where}, so no sibling "
                "was read. ⛔ Not replaced by the best match: a named sibling that "
                "is not there is a question, never a second choice."
            )
    elif ranked:
        chosen = ranked[0]

    proposal: Block = {}
    offers: dict[str, Value] = {}
    declared_blocks = blocks(surface_text)
    if chosen:
        about, theirs = chosen
        note = f"`{about['name']}` states it"
        left_out = dict(NOT_CARRIED)
        for path in config.OFFERED_LEAF:
            left_out[path] = "the directory is offered per repository (§ 40)"
        for path in sorted(facts["private"]):
            left_out.setdefault(normalized(path), "a value a repository may not hold (§ 28)")
        carried: Block = config.as_block(_copied(theirs))
        for path in sorted(left_out):
            _taken_out(carried, path)
        for path in sorted(OFFERED_FROM_SIBLING):
            value = _at(carried, path)
            # ⚠️ A sibling stating the key **empty** names nothing of its own,
            # so that statement is carried like any other.
            if value:
                offers[path] = _copied(value)
                _taken_out(carried, path)
        strays = sorted(key for key in carried if key not in declared_blocks)
        for key in strays:
            del carried[key]
        if strays:
            report.append(
                f"`{about['name']}` states "
                + ", ".join(f"`{key}`" for key in strays)
                + ", which this surface does not declare, so it is not proposed."
            )
        for key, value in carried.items():
            proposal[key] = value
            sources[key] = (FROM_SIBLING, note)
        report.append(
            f"`{about['name']}` is the sibling read: its makeup matches this "
            f"tree's by {about['stack']}, "
            + ("it is on the same host" if about["host"] else "it is on another host")
            + (" under the same owner" if about["owner"] else "")
            + f". {len(ranked)} configured project(s) sit under {where}."
        )
    else:
        report.append(
            f"No configured project was read from {where}, so nothing is proposed "
            "from a sibling and every block the readings and the defaults do not "
            "reach is asked."
        )

    # What the interrogation read, over the sibling's.
    root_path = detected.get("roots.code.*.path")
    if root_path is not None:
        proposal["roots"] = {"code": root_path}
        sources["roots"] = (FROM_READ, "the work tree git reports")
    for path in ("host.kind", "host.repo"):
        if detected.get(path) is not None:
            _put(proposal, path, detected[path])
            sources[path] = (FROM_READ, "this project's own remote")
    for reading in seen["report"]:
        if reading["reading"] == HOST_CLIENT and reading["answer"] == NONE_STATED:
            if isinstance(proposal.get("host"), dict):
                _put(proposal, "host.checks", [])
                sources["host.checks"] = (FROM_READ, reading["because"])

    # ⛔ The file a configured project has replaces, block by block, whatever a
    # sibling or a reading put there: a block the project states is its own,
    # the keys it leaves out included, so a sibling's key laid under it would be
    # a value written into a project's file that the project chose not to state.
    for key, value in stated.items():
        proposal[key] = _copied(value)
        for known in [one for one in sources if one == key or one.startswith(f"{key}.")]:
            del sources[known]
        sources[key] = (FROM_FILE, f"{config.CONFIG_PATH} states it")
        # And nothing of a sibling's is offered into a block the file states.
        for path in [one for one in offers if one == key or one.startswith(f"{key}.")]:
            del offers[path]

    # Then the person's own answers, which win over all of it.
    if given:
        for _given, other in _superseded(facts, proposal, given):
            _unset(proposal, other)
            sources.pop(other, None)
        proposal = config.as_block(_over(proposal, given))
        for path in _value_paths(given):
            for known in [one for one in sources if one.startswith(f"{path}.")]:
                del sources[known]
            sources[path] = (FROM_ANSWER, "the answers state it")

    # § 54. Where the proposal calls Python and nothing states the checker, the
    # entry for Python is proposed with the `done:` check that reads it. ⛔ The
    # opt-out is never proposed: it is the person's, given with their reason as
    # an answer. And where nothing calls Python, a `done:` check a sibling
    # carried is taken out, since no checker came with it to answer it.
    if _at(proposal, config.TYPE_CHECK_KEY) is None:
        calls = config.python_commands(proposal)
        if calls:
            facet, because = proposed_type_check(skills_root, calls)
            proposal[config.TYPE_CHECK_KEY] = facet
            sources[config.TYPE_CHECK_KEY] = (
                FROM_READ, f"the configuration calls Python ({calls[0]!r}); {because}",
            )
            proposal["done"] = _with_type_check_done(proposal.get("done"))
            sources.setdefault("done", (FROM_READ, "§ 54's check reads the checker"))
            report.append(
                f"`{config.TYPE_CHECK_KEY}` is proposed for Python, because the configuration "
                f"calls it ({calls[0]!r}): {because}. The `done:` list carries the check that "
                "reads it. To opt out instead, answer `type_check.carrier: none` with your "
                "reason (§ 54)."
            )
        elif isinstance(proposal.get("done"), list):
            done_kept: list[Value] = [
                entry for entry in config.as_list(proposal.get("done"))
                if not (isinstance(entry, dict) and entry.get("check") == config.TYPE_CHECK_DONE)
            ]
            if len(done_kept) != len(config.as_list(proposal.get("done"))):
                proposal["done"] = done_kept
                report.append(
                    "A `type_check` check in `done:` is not proposed: nothing here calls "
                    "Python, so no checker is proposed to answer it (§ 54)."
                )

    held_to = isinstance(_at(proposal, config.PERFORMANCE_TARGETS), list)
    if isinstance(proposal.get("done"), list):
        with_check = _with_performance_done(proposal.get("done"), held_to)
        if with_check != proposal["done"]:
            proposal["done"] = with_check
            if held_to:
                report.append("The `done:` list carries the `performance` check that reads the "
                              "stated targets (§ 60).")
    if _at(proposal, config.PERFORMANCE_TARGETS) is None:
        proposal[config.PERFORMANCE_KEY] = {"targets": config.PERFORMANCE_NONE}
        sources[config.PERFORMANCE_KEY] = (
            FROM_DEFAULT, "nothing states a target, and the stated absence holds a change to none")
    if not held_to and not stated:
        scripts = measuring_scripts(skills_root)
        report.append(
            f"No performance target is stated, and none is needed. "
            f"{ANSWERED_BY['performance.targets.name'].detail}"
            + (f" This tree already measures something: {'; '.join(scripts)}." if scripts else ""))

    if _at(proposal, config.PRODUCT_DOCUMENTS_FILES) is None:
        proposal[config.PRODUCT_DOCUMENTS_KEY] = {"files": config.PRODUCT_DOCUMENTS_NONE}
        sources[config.PRODUCT_DOCUMENTS_KEY] = (
            FROM_DEFAULT, "nobody agreed to a list, and with none each change searches for them")
    lists_documents = isinstance(_at(proposal, config.PRODUCT_DOCUMENTS_FILES), list)
    if not lists_documents and not stated:
        found = product_documents(skills_root)
        report.append(
            f"No document that describes the product is listed, and none is needed. "
            f"{ANSWERED_BY[config.PRODUCT_DOCUMENTS_FILES].detail}"
            + (f" This tree has: {', '.join(f'`{one}`' for one in found)}. That is a suggestion, "
               "and nothing is listed until you agree." if found else ""))

    suite_owed: str | None = None
    if (_at(proposal, "release.carrier") == "list"
            and _at(proposal, "test_tiers.carrier") is not None
            and _at(proposal, config.FULL_SUITE) is None
            and _at(proposal, config.NO_TESTS) is None):
        listed, unread = proposed_full_suite(proposal)
        unlisted = ("" if not unread else " Not listed, because neither the name nor the command "
                    f"of it says that it runs tests: {', '.join(unread)}. Add each one that does.")
        if listed:
            _put(proposal, config.FULL_SUITE, listed)
            sources[config.FULL_SUITE] = (
                FROM_READ, "the suites and the checks the configuration states that run tests")
            report.append(
                f"`{config.FULL_SUITE}` is proposed with {len(listed)} entries: no release is cut "
                "until every one has passed on the commit being released (§ 56). Confirm that it "
                f"is every suite this project has.{unlisted}")
        else:
            suite_owed = (
                f"this project cuts releases, and nothing it states reads as a test suite. State "
                f"`{config.FULL_SUITE}`, every suite it has, or `{config.NO_TESTS}`, why it has "
                f"none: a release is refused until one of the two is stated (§ 56).{unlisted}")

    # § 38, the person's ruling on issue 787: the always-loaded ceiling is proposed from the
    # tree's own measurement where neither the project's file nor its answers state it, since
    # the write refuses a configuration without one. ⛔ A sibling's ceiling is replaced: it is
    # the size of another tree. A budget the proposal states keeps its classes and baseline.
    if (_at(config.as_block(_copied(stated)), ALWAYS_LOADED_CEILING) is None
            and _at(given, ALWAYS_LOADED_CEILING) is None
            and isinstance(proposal.get("documents"), dict)):
        measured = measure_always_loaded(skills_root)
        block = config.as_block(measured.get("proposed"))
        if measured.get("held") is not None and block:
            budget = config.as_block(config.as_block(proposal["documents"]).get("budget"))
            # ⛔ The estimate the ceiling was measured in, never a sibling's: a ceiling in
            # other units reds or slacks on the first run over an unchanged tree.
            budget["chars_per_token"] = block.get("chars_per_token")
            budget["always_loaded"] = block.get("always_loaded")
            config.as_block(proposal["documents"])["budget"] = budget
            sources["documents.budget.always_loaded"] = (
                FROM_READ, f"the tree's always-loaded total, {measured['held']} tokens")
            report.append(
                f"`{ALWAYS_LOADED_CEILING}` is proposed at the total this tree holds, "
                f"{measured['held']} tokens, with the target at the size once every `##` unit of "
                "a rules file moves to a file read on demand (§ 38).")

    report.extend(_rules_files_over(skills_root, proposal))
    report.extend(_merge_policy_needs(proposal))

    every = {
        one["key"]: one
        for one in questions(surface_text, None, detected, seen["menus"])
    }

    # ⛔ A value a repository may not hold is named in `private.keys` here, where
    # the project states § 28's file: the write routes the value there, and the
    # reader resolves it from there only for a key that list names. Derived and
    # shown rather than asked -- the list follows from the values, and a person
    # has nothing to decide about it. ⚠️ Where the project states no such file
    # the private layer is what is asked, after the walk below.
    _tracked, held_out = routed(surface_text, proposal)
    lone = [key for key in sorted(held_out) if key not in _named_blocks(proposal)]
    if lone and _at(proposal, "private.carrier") == config.PRIVATE_FILE:
        named = config.as_texts(_at(proposal, "private.keys"))
        added = [key for key in lone if key not in named]
        if added:
            _put(proposal, "private.keys", [*named, *added])
            sources["private.keys"] = (
                _source_of(sources, added[0])[0],
                "each key names a value the answers carry that a repository may "
                "not hold, so the reader resolves it from `private.source` (§ 28)",
            )

    # The surface's own defaults, for a block nothing else states and at least
    # one key of which has one. ⛔ The keys beside them that carry no default
    # are left unset, which is the surface's own reading of an optional key, and
    # each is **named** as left unset rather than dropped: the reader then says
    # which of them it needs after all, and those are asked.
    defaults: list[Tagged] = []
    unset: list[Tagged] = []
    standing = questions(surface_text, proposal, detected, seen["menus"])
    grouped: dict[str, list[Question]] = {}
    for one in standing:
        grouped.setdefault(_group(proposal, one["key"]), []).append(one)
    for group, members in grouped.items():
        # ⚠️ Only a block nothing states at all: one that names its carrier and
        # no more is somebody's statement, and what it owes is asked of them.
        if (
            "." in group or _at(proposal, group) is not None
            or not any(one["has_default"] for one in members)
        ):
            continue
        for one in members:
            if not one["has_default"]:
                continue
            at = absolute(one["key"])
            _put(proposal, at, _copied(one["default"]))
            sources[at] = (FROM_DEFAULT, f"§ {one['section']} marks it the default")
            defaults.append({
                "key": at, "value": one["default"], "source": FROM_DEFAULT,
                "because": f"§ {one['section']} marks it the default",
            })
    if not configured:
        defaults += _agent_rows(proposal, sources)

    backdrop = _backdrop(proposal)
    refused, owed, said, walked = _walk(
        surface_text, skills_root, proposal, backdrop, every, sources,
    )
    report += said
    if lone and _at(proposal, "private.carrier") != config.PRIVATE_FILE:
        because = (
            "the answers carry a value at " + ", ".join(f"`{key}`" for key in lone)
            + ", each marked `# private` on the surface, and this project states no "
            "file to resolve them from. A value a repository may not hold is routed "
            "to § 28's own file or it is not collected at all."
        )
        if _at(proposal, "private") is not None:
            refused.append({
                "key": "private", "value": _copied(_at(proposal, "private")),
                "source": _source_of(sources, "private")[0], "because": because,
            })
            _unset(proposal, "private")
        owed["private.carrier"] = because
    # § 11, issue 850: a `file` store stating no directory is the default under the clone's
    # common git directory. A project in no repository has none, so the directory is owed
    # rather than the proposal accepted with a store no role can write to.
    if (_at(proposal, "context.artifacts.carrier") == "file"
            and not _at(proposal, config.ARTIFACTS_DIR)
            and config.common_directory(skills_root) is None):
        owed.setdefault(config.ARTIFACTS_DIR, (
            f"{config.ARTIFACTS_DIR}: is not stated, and {skills_root!r} is in no git "
            "repository, so the default store under the clone's common git directory has no "
            "address. State the directory (§ 11)."))
    if suite_owed is not None and _at(proposal, config.FULL_SUITE) is None:
        owed.setdefault(config.FULL_SUITE, suite_owed)
        owed.setdefault(config.NO_TESTS, suite_owed)
    # § What a project is asked: a key the surface marks `# suggested` is asked although it is
    # optional, of a project configured before the mark too, until it is stated or declined.
    for key in sorted(facts["suggested"]):
        if (_at(proposal, key) is None
                and _at(proposal, config.declined_by(key)) is None):
            owed.setdefault(normalized(key), (
                f"{key}: is neither stated nor declined with `{config.declined_by(key)}`, so "
                f"{UNREAD_WITHOUT.get(key, 'what reads it reads nothing')}."))

    standing = questions(surface_text, proposal, detected, seen["menus"])
    # ⛔ A key nothing requires, under a block a sibling, the defaults or the
    # project's own file addressed, is that block's own stated absence and is
    # not asked again: a sibling that states no runner has decided it has none,
    # and proposing its block proposes that too -- and a project whose file
    # leaves a key unset has answered it, by the rule `questions` states. Named
    # as left unset, so the person reading the proposal sees the omission they
    # are confirming.
    kept_standing: list[Question] = []
    for one in standing:
        group = _group(proposal, one["key"])
        above = group.rpartition(".")[0]
        # Whoever stated the block the group is, where it names its carrier
        # alone, and whoever stated the block above it otherwise.
        within = sorted(
            found for key, found in sources.items()
            if key == group or key.startswith(f"{group}.")
        )
        source, _note = (
            within[0] if within
            else _source_of(sources, above) if above else (FROM_ANSWER, "")
        )
        needed = (
            # A block nothing states at all is always a decision.
            (not above and _at(proposal, group) is None)
            or one["required"]
            or _owed(facts, proposal, one["key"])
            or one["key"] in owed
        )
        if needed or source not in (FROM_SIBLING, FROM_DEFAULT, FROM_FILE):
            kept_standing.append(one)
    if not held_to:
        kept_standing = [one for one in kept_standing
                         if not one["key"].startswith(f"{config.PERFORMANCE_KEY}.")]
    if not lists_documents:
        kept_standing = [one for one in kept_standing
                         if one["key"] != config.PRODUCT_DOCUMENTS_FILES]
    standing = kept_standing
    asked = {one["key"] for one in standing}
    # ⚠️ What the reader named may be a key no question is keyed on -- a list,
    # whose questions are its entries' -- and then every question under it
    # stands, which the grouping below folds back into the one decision.
    reopened = list(owed) + [_pattern(taken["key"]) for taken in refused]
    for pattern in reopened:
        if _at(proposal, pattern) is not None:
            continue
        for key, question in every.items():
            if key in asked:
                continue
            if key == pattern or absolute(key).startswith(f"{pattern}."):
                standing.append(question)
                asked.add(key)

    # One decision per group: the question that opens it, and the keys that
    # follow from its answer. What opens a group is the key the group is, or the
    # discriminator directly under it; a group with neither is opened by the
    # first of its keys in the surface's order.
    decisions: dict[str, Decision] = {}
    opened_by: dict[str, bool] = {}
    order: list[str] = []
    for one in standing:
        at = absolute(one["key"])
        group = _group(proposal, one["key"])
        parent, _, leaf = at.rpartition(".")
        opens = at == group or (leaf in DISCRIMINATORS and parent == group)
        if group in decisions and (opened_by[group] or not opens):
            decisions[group]["follows"].append(at)
            continue
        follows: list[str] = []
        if group in decisions:
            follows = [decisions[group]["key"], *decisions[group]["follows"]]
        else:
            order.append(group)
        opened_by[group] = opens
        decisions[group] = {
            "key": at,
            "section": one["section"],
            "question": one["question"],
            "menu": one["menu"],
            "menu_from": one["menu_from"],
            "required": one["required"],
            "private": one["private"],
            "absent_case": one["absent_case"],
            "offered": one["offered"],
            "follows": follows,
        }

    opened: list[Decision] = []
    for group in order:
        entry = decisions[group]
        key = entry["key"]
        pattern = _pattern(key)
        if pattern in owed:
            entry["owed_because"] = owed[pattern]
        for pattern, because in owed.items():
            if pattern == group or pattern.startswith(f"{group}."):
                entry.setdefault("owed_because", because)
        for taken in refused:
            if taken["key"] in (key, group) or taken["key"].startswith(f"{group}."):
                entry["refused"] = taken["value"]
                entry["refused_because"] = taken["because"]
        for path, value in offers.items():
            if path == group or path == key or path.startswith(f"{group}."):
                entry["sibling_states"] = value if path in (group, key) else {
                    **config.as_block(entry.get("sibling_states")),
                    path[len(group) + 1:]: value,
                }
                entry["sibling"] = chosen[0]["name"] if chosen else ""
                entry["sibling_because"] = OFFERED_FROM_SIBLING[path]
        menu = entry.get("menu")
        if (
            isinstance(menu, (list, tuple))
            and key.rpartition(".")[2] in DISCRIMINATORS
            and entry.get("menu_from") == "the surface"
        ):
            kept: list[Value] = []
            dropped: dict[str, str] = {}
            then: dict[str, list[str]] = {}
            for option in menu:
                why, asks = _option(
                    surface_text, skills_root, proposal, walked, backdrop, every,
                    key, option,
                )
                if why is None:
                    kept.append(option)
                    if asks:
                        then[str(option)] = asks
                else:
                    dropped[str(option)] = why
            if kept:
                entry["menu"] = kept
                if dropped:
                    entry["dropped"] = dropped
                if then:
                    entry["then_asks"] = then
        opened.append(entry)

    # ⛔ What is left unset is read off the **whole** inventory and not off the
    # questions still standing: `questions` drops an optional key under a
    # stated block before anything here sees it, and a key dropped there would
    # be an omission the person confirms without ever being shown it. Every key
    # of the surface is therefore one of four things on the way out -- stated,
    # asked, ruled out by an answer, or named here.
    put = {
        key
        for one in opened
        for key in (one["key"], *(one.get("follows") or []))
    }
    for key, question in every.items():
        at = absolute(key)
        if at in put or _at(proposal, at) is not None:
            continue
        if _decided(surface_text, facts, proposal, key):
            continue
        group = _group(proposal, key)
        if any(entry["key"] == group for entry in unset):
            continue
        above = group.rpartition(".")[0]
        source, note = _source_of(sources, above) if above else (FROM_ANSWER, "")
        unset.append({
            "key": group,
            "value": question["default"] if question["has_default"] and group == at else None,
            "source": source,
            "because": (
                f"{note or 'nothing states the block above it'}, and states nothing "
                "here"
                + (", so the surface's default stands" if question["has_default"] else "")
            ),
        })

    values: list[Tagged] = []
    for path in _value_paths(proposal):
        source, note = _source_of(sources, path)
        values.append({
            "key": path, "value": _raw_at(proposal, path),
            "source": source, "because": note,
        })

    # ⛔ The plan is the write's own dry run, taken on every pass: what it
    # would change where the proposal holds, and every key still short where a
    # decision stands -- so the first thing a person sees is the file the
    # proposal would write and what is between it and that file.
    plan = write(skills_root, proposal, dry_run=True)
    if not opened and not plan["holds"]:
        report.append(
            "Nothing stands to ask and the plan does not hold: what the write "
            "would refuse is in `plan`, and is this module's to have asked about."
        )

    return {
        "skills_root": os.path.abspath(skills_root),
        "configured": configured,
        "search_root": where,
        "sibling": chosen[0] if chosen else None,
        "siblings": [pair[0] for pair in ranked],
        "interrogation": seen["report"],
        "proposal": proposal,
        "values": values,
        "defaults": defaults,
        "left_unset": unset,
        "refused": refused,
        "to_ask": opened,
        "decisions": len(opened),
        "keys_behind_them": sum(1 + len(one.get("follows") or []) for one in opened),
        "plan": plan,
        "report": report,
    }


# --- the preparation --------------------------------------------------------
#
# ⛔ What the written configuration depends on outside its own file, brought into
# being once the file is there: the labels it names, the paths it says stay
# untracked, and a report of every facet check the tree fails on day one. Read
# off the configuration the write left rather than off the answers, so what is
# prepared is what the reader resolves. The whole set is computed first and
# applied on one confirmation, which is the caller's to collect: `dry_run` is the
# plan, and a run without it is the confirmation given.

# The port operations the preparation reaches a tracker through, as an adapter
# registers them.
CREATE_LABEL = "create_label"

# What one change is about.
LABEL_CHANGE = "label"
IGNORE_CHANGE = "ignore"

# The file the ignore entries go into, at the code root. ⛔ The repository's own
# shared ignore file and never `.git/info/exclude`: the entries protect every
# clone, and a private file kept out of one checkout alone is tracked in the next.
IGNORE_FILE = ".gitignore"

# The facets carried on labels whose labels are `label_prefix` joined to each of
# `values`. ⛔ The reader's own list of label-owning facets, less the two whose
# labels are not spelled by `values`: § 4.7 names its labels under `roots` and
# § 4.8 under `default_map`, each read below.
VALUED_LABEL_FACETS = tuple(
    one for one in config.CLASSIFICATION_PREFIXED
    if one not in ("work_item.code_root", "work_item.grouping")
)

# What each facet check that reads a tree proposes when one of its checks is red,
# keyed by the check's own name. ⛔ The cause is the check's own message, which
# names the file and the line. What is here is the fix that message implies,
# proposed and never applied: whether a document or its row is wrong is a reading
# of the document (§ 38). The suite holds every check of both modules to an entry
# here, so a check added there is never reported without a fix.
PROPOSED_FIX: dict[str, dict[str, str]] = {
    "documents": {
        "every governed document has a row":
            "add a row for the document to `documents.graph`, or narrow "
            "`documents.files` so it is not governed",
        "a document names only what its row allows":
            "add the named document to the row's `may_name`, or take the mention "
            "out of the text",
        "a row names only edges the text carries":
            "take the edge out of the row's `may_name`, or name the document in "
            "the text",
        "every document is reachable from an entry point":
            "link the document from an entry point or from a document one reaches, "
            "or add it to `documents.entry_points`",
        "every link resolves":
            "point the link at a file and a heading that exist, or exempt its target "
            "under `documents.exempt_targets`",
        "no forbidden name appears":
            "replace the name in the text, or take it off `documents.forbidden`",
        "a table keeps its shape":
            "give the row as many cells as the table's header, escaping a `|` inside "
            "a cell",
        "a table row keeps its table":
            "remove the blank line or the text that splits the table, so the row "
            "stays inside it",
        "no document leaves a fence open":
            "close the fence the message names, with a line carrying the same "
            "delimiter",
        "a box diagram keeps its edges":
            "realign the diagram's edges at the column the message names",
        "a quoted sentence is still in its document":
            "restore the quoted sentence, or update the quote in "
            "`documents.quoted` to what the document now says",
        "a document keeps its budget":
            "narrow the class `files` that match the file twice, add a governed document "
            "to a class's `files`, or make the file or command the message names readable; "
            "a size is never this check's red",
        "the budget's base is read":
            "fetch the integration branch so the merge base and the configuration at it "
            "can be read",
    },
    "host.checks": {
        "every entry names a workflow the host defines":
            "rename the entry's `workflow` to a definition's own name, or remove the "
            "entry",
        "every workflow the host defines has an entry":
            "add a `host.checks` entry for the workflow, naming the command it mirrors",
        "every entry's triggers are its workflow's own":
            "set the entry's `triggers` to the ones its definition states",
        "every entry's paths are its workflow's own":
            "set the entry's `paths` to the ones its definition states",
        "every job an entry names is its workflow's own":
            "rename or remove the job the entry names, to match the definition",
        "every job runs where the project says its jobs run":
            "set the job's runner to `host.runner.label`, or change that key",
        "every job carries the stated budget":
            "give the job the timeout `host.runner.budget_minutes` states, or change that key",
        "the supersession group is the stated one":
            "set the workflow's concurrency group to the one `host.runner.supersedes` "
            "states, with `cancel-in-progress: true`, or change that key",
    },
}


class Change(TypedDict):
    kind: str
    target: str
    key: str
    because: str
    # The ignore file an ignore entry goes into, which is the one of the
    # repository the path sits in; empty for a label.
    where: str


class Outcome(TypedDict):
    kind: str
    target: str
    done: bool
    detail: str


class Red(TypedDict):
    facet: str
    check: str
    cause: str
    remedy: str


class Left(TypedDict):
    what: str
    because: str


class Preparation(TypedDict):
    skills_root: str
    dry_run: bool
    changes: list[Change]
    outcomes: list[Outcome]
    # The changes a confirmation did not cover: what this run planned and the
    # shown plan did not carry, or the other way round. Nothing is applied while
    # any stands.
    unconfirmed: list[Change]
    red: list[Red]
    left: list[Left]
    report: list[str]


def labels_named(configuration: config.Config) -> list[tuple[str, str]]:
    """Every label the configuration names, each with the key that names it, once.

    ⛔ Read off the resolved configuration and never off the answers, and only
    where the facet's carrier is `label`: a prefix stated under another carrier
    names no label anybody gives an item.
    """
    found: dict[str, str] = {}

    def named(label: Value, key: str) -> None:
        text = str(label).strip() if label is not None else ""
        if text and text not in found:
            found[text] = key

    def stated(path: str) -> Value:
        try:
            return configuration.get(path)
        except ConfigError:
            return None

    for facet in VALUED_LABEL_FACETS:
        if stated(f"{facet}.carrier") != "label":
            continue
        prefix = stated(f"{facet}.label_prefix")
        prefix = prefix if isinstance(prefix, str) else ""
        for value in config.as_list(stated(f"{facet}.values") or []):
            named(f"{prefix}{value}", f"{facet}.values")
    if stated("work_item.code_root.carrier") == "label":
        prefix = stated("work_item.code_root.label_prefix")
        prefix = prefix if isinstance(prefix, str) else ""
        for value in config.as_block(stated("work_item.code_root.roots") or {}).values():
            named(f"{prefix}{value}", "work_item.code_root.roots")
    for name, grouping in sorted(configuration.groupings.items()):
        if grouping.get("carrier") != "label":
            continue
        prefix = grouping.get("label_prefix")
        prefix = prefix if isinstance(prefix, str) else ""
        for value in config.as_block(grouping.get("default_map") or {}).values():
            named(f"{prefix}{value}", f"work_item.grouping ({name}).default_map")
    if stated(f"{config.CLASSIFICATION_KEY}.carrier") == "label":
        for value in config.as_list(stated(f"{config.CLASSIFICATION_KEY}.values") or []):
            named(value, f"{config.CLASSIFICATION_KEY}.values")
    for index, entry in enumerate(config.as_list(stated(config.ROUTES_KEY) or [])):
        if isinstance(entry, dict) and entry.get("label") is not None:
            named(entry["label"], f"{config.ROUTES_KEY}[{index}].label")
    for index, entry in enumerate(config.as_list(stated("readiness") or [])):
        if isinstance(entry, dict) and entry.get("check") == "label_absent":
            named(entry.get("label"), f"readiness[{index}].label")
    return list(found.items())


# A variable a configured path names that this shell does not set. ⛔ Left in
# the path by `os.path.expandvars`, which expands what it can and keeps the rest
# as text: read as a path, `$TMPDIR/x` is then a relative directory inside
# whatever it is joined to. Measured on the host's runner, which sets no
# `TMPDIR`, as an ignore entry planned for `/$TMPDIR/<project>/artifacts/`.
UNSET_VARIABLE = re.compile(r"\$(\w+|\{\w+\})")


def _views(configuration: config.Config) -> list[config.Config]:
    """One configuration per code root: each root's own view, or the project where it carries one."""
    return list(configuration.views.values()) if len(configuration.views) > 1 else [configuration]


def untracked_paths(configuration: config.Config) -> list[tuple[str, str, bool, str]]:
    """Every path the configuration says stays out of a repository.

    Each is `(the path, the key naming it, whether it is a directory, why it
    could not be resolved)`, the last empty where it was. ⛔ A path naming a
    variable this shell does not set is returned unresolved rather than joined
    to anything: where it points is not known here.
    """
    skills_root = os.path.abspath(configuration.skills_root)
    out: list[tuple[str, str, bool, str]] = []

    def stated(view: config.Config, path: str) -> Value:
        try:
            return view.get(path)
        except ConfigError:
            return None

    def placed(path: str, base: str, key: str, directory: bool) -> None:
        full = os.path.expanduser(os.path.expandvars(path))
        unset = UNSET_VARIABLE.search(full)
        if unset:
            out.append((path, key, directory,
                        f"it names `{unset.group(0)}`, which this shell does not set"))
            return
        full = os.path.realpath(full if os.path.isabs(full) else os.path.join(base, full))
        if all(one[0] != full for one in out):
            out.append((full, key, directory, ""))

    source = stated(configuration, config.PRIVATE_SOURCE_PATH)
    if (
        stated(configuration, f"{config.PRIVATE_KEY}.carrier") == config.PRIVATE_FILE
        and isinstance(source, str)
    ):
        placed(source, skills_root, config.PRIVATE_SOURCE_PATH, False)
    for view in _views(configuration):
        tree_dir = stated(view, "branch_model.tree_dir")
        code = stated(view, "roots.code")
        if (
            stated(view, "branch_model.kind") == "worktree" and isinstance(tree_dir, str)
            and tree_dir and isinstance(code, str)
        ):
            placed(tree_dir, view.code_root, "branch_model.tree_dir", True)
    store = stated(configuration, "context.artifacts.dir")
    if (
        stated(configuration, "context.artifacts.carrier") == "file"
        and isinstance(store, str) and store
        and stated(configuration, "context.artifacts.committed") is not True
    ):
        placed(store, skills_root, "context.artifacts.dir", True)
    return out


def _git_code(root: str, *args: str) -> int | None:
    """git's exit status for a question it answers by status, or `None` where git could not run."""
    try:
        return subprocess.run(
            ["git", "-C", root, *args], capture_output=True, text=True, timeout=30,
        ).returncode
    except (OSError, subprocess.SubprocessError):
        return None


def _repository_of(path: str) -> str | None:
    """The work tree a path sits in, read from its nearest directory that exists, or `None`."""
    here = path
    while not os.path.isdir(here):
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent
    top = _git(here, "rev-parse", "--show-toplevel")
    return os.path.realpath(top) if top else None


# The characters an ignore pattern reads as more than themselves. ⛔ Escaped in
# an entry so it names the one path the configuration states: unescaped, a path
# carrying `[1]` is a pattern matching `1` and not itself, so it never holds and
# every later run plans it again.
PATTERN_CHARACTERS = re.compile(r"([\\*?\[\]])")


def _ignore_entry(relative: str, directory: bool) -> str:
    """The ignore-file line naming exactly one path, anchored at its repository's top."""
    entry = PATTERN_CHARACTERS.sub(r"\\\1", relative)
    if entry.startswith(("!", "#")):
        entry = "\\" + entry
    return f"/{entry}" + ("/" if directory else "")


def _facet_checks(configuration: config.Config) -> tuple[list[Red], list[str]]:
    """Every facet check that reads a tree, run over this one: what is red, and what could not run.

    ⛔ The checks a project's own gates run, called as those gates call them, so a
    red here is the red the host will report. A check with no subject -- a
    project governing no document -- is no verdict, and is said as that. Where
    the project carries several code roots, `host.checks` is each root's, and
    each is checked.
    """
    import check_host_checks
    import documents

    red: list[Red] = []
    said: list[str] = []
    skills_root = os.path.abspath(configuration.skills_root)
    facet = config.as_block(configuration.get(documents.FACET) or {})
    if facet.get("carrier") == documents.LIST:
        results = documents.run(documents.read_subject(skills_root, facet))
        for name, problems in results.items():
            red += [{"facet": "documents", "check": name, "cause": problem,
                     "remedy": PROPOSED_FIX["documents"].get(name, "")} for problem in problems]
    else:
        said.append(
            "`documents` governs no document here, so its check has no subject and "
            "was not run"
        )
    several = len(configuration.views) > 1
    for root in (list(configuration.views) if several else [None]):
        named = f" for the root `{root}`" if root else ""
        try:
            subject = check_host_checks.read_subject(skills_root, root)
        except ConfigError as refused:
            said.append(
                f"`host.checks`{named} could not be checked against the host's "
                f"definitions: {refused}"
            )
            continue
        for name, problems in check_host_checks.run(subject).items():
            red += [{"facet": f"host.checks{named}", "check": name, "cause": problem,
                     "remedy": PROPOSED_FIX["host.checks"].get(name, "")}
                    for problem in problems]
        said += [
            f"`host.checks`{named}: {line}"
            for line in check_host_checks.undeterminable(subject)
        ]
    return red, said


def _key_of(change: Change) -> tuple[str, str, str]:
    return change["kind"], change["target"], change["where"]


def prepare(
    skills_root: str, *, dry_run: bool = False, adapter: tracker_port.Adapter | None = None,
    shown: list[Change] | None = None,
) -> Preparation:
    """What the written configuration needs outside its file, and with `dry_run` false, done.

    ⛔ **One plan, computed whole before anything is changed**, so the person
    confirms the set and not a change at a time. A second run over a prepared
    project plans nothing.

    ⛔ **What is applied is what was shown.** `shown` is the plan the person
    confirmed. The plan is computed again here, and where it differs from the
    one shown, nothing is applied and the difference is returned under
    `unconfirmed`: a state that moved while the person read the plan would
    otherwise be changed on a yes given to something else.

    ⛔ **What could not be read is never prepared blind.** A label set the tracker
    could not answer for creates no label, and the reading is reported. An ignore
    file git cannot be asked about adds no entry.

    `adapter` is the tracker's implementation handed in, which is the suite's
    seam; a run leaves it out and the port resolves the configured kind.
    """
    configuration = config.load(skills_root)
    changes: list[Change] = []
    left: list[Left] = []
    report: list[str] = []

    # The labels. The capability is asked first: a tracker that cannot create a
    # label has no reading to take for this plan.
    wanted = labels_named(configuration)
    tracker = tracker_port.Port(configuration, adapter=adapter)
    shown_labels = ", ".join(f"`{label}`" for label, _key in wanted)
    if not wanted:
        report.append("the configuration names no label, so none is prepared")
    elif not tracker.configured:
        report.append(
            f"the configuration names the labels {shown_labels} and states no tracker "
            "to hold them, so none is prepared"
        )
    elif not tracker.implements(CREATE_LABEL):
        # ⛔ A report and never a thing left for the person: on a tracker where a
        # label comes into being when an item first carries it there is nothing
        # anybody has to do, and the port's own fallback says what holds here.
        report.append(
            f"the configuration names the labels {shown_labels}, and `{tracker.kind}` "
            f"does not implement `{CREATE_LABEL}`, so {tracker.fallback(CREATE_LABEL)}"
        )
    else:
        existing: set[str] | None = None
        unread = ""
        if not tracker.implements(READ_VOCABULARY):
            unread = (f"`{tracker.kind}` does not implement `{READ_VOCABULARY}`, so "
                      f"{tracker.fallback(READ_VOCABULARY)}")
        else:
            outcome = tracker.invoke(READ_VOCABULARY)
            reading = config.as_block(
                config.as_block(config.as_value(outcome.result)).get("labels") or {}
            ) if outcome.performed else {}
            if reading.get("answer") in (READ, NONE_STATED):
                existing = {str(one) for one in config.as_list(reading.get("values") or [])}
            else:
                unread = str(reading.get("because") or outcome.detail)
        if existing is None:
            left.append({
                "what": f"the labels {shown_labels}",
                "because":
                    f"which of them the tracker already has could not be read: {unread}. "
                    "⛔ None is created blind",
            })
        else:
            folded = {one.casefold(): one for one in existing}
            missing: list[tuple[str, str]] = []
            for label, key in wanted:
                if label in existing:
                    continue
                held = folded.get(label.casefold())
                if held is not None:
                    # ⛔ Neither created nor read as present. A tracker matching
                    # names whatever their case holds this label already; one that
                    # does not would hold two. Which spelling is the project's is
                    # a person's choice, and planning it would plan it on every run.
                    left.append({
                        "what": f"the label `{label}`, which `{key}` names",
                        "because":
                            f"the tracker holds `{held}`, which differs from it in case "
                            "alone. Whether the configuration or the tracker is renamed "
                            "is the project's choice, and creating it would hold both "
                            "spellings on a tracker that tells them apart",
                    })
                    continue
                missing.append((label, key))
            report.append(
                f"{len(wanted) - len(missing)} of the {len(wanted)} label(s) the "
                "configuration names are on the tracker or named above"
            )
            changes += [{
                "kind": LABEL_CHANGE, "target": label, "key": key, "where": "",
                "because": f"`{key}` names it and the tracker does not have it",
            } for label, key in missing]

    # The ignore entries, each in the repository its path sits in.
    for path, key, directory, unresolved in untracked_paths(configuration):
        if unresolved:
            report.append(
                f"`{key}` is `{path}`, and {unresolved}, so whether it sits inside a "
                "repository could not be read and no ignore entry is prepared for it"
            )
            continue
        top = _repository_of(path)
        if top is None:
            continue
        shown_path = os.path.relpath(path, top).replace(os.sep, "/")
        ignore_path = os.path.join(top, IGNORE_FILE)
        if _git_code(top, "ls-files", "--error-unmatch", shown_path) == 0:
            # ⛔ Asked before the ignore question and on every run, so a file
            # already tracked is said every time and not only until its ignore
            # entry exists: an entry does not untrack it.
            left.append({
                "what": f"untracking `{shown_path}` in {top}",
                "because":
                    f"`{key}` names it as staying out of the repository and it is "
                    "already tracked. An ignore entry does not untrack a file, and "
                    "taking it out of the index is a change to what the repository "
                    "holds, which is a person's act",
            })
        # ⚠️ A directory is asked about with its trailing slash. One not yet
        # created is otherwise read as a file, which a directory pattern does not
        # match -- measured as the entry this step wrote not holding on its own
        # second run.
        ignored = _git_code(top, "check-ignore", "-q", "--no-index",
                            shown_path + ("/" if directory else ""))
        if ignored == 0:
            continue
        if ignored != 1:
            left.append({
                "what": f"an ignore entry for `{shown_path}` in {top}",
                "because": "git could not say whether it is already ignored",
            })
            continue
        changes.append({
            "kind": IGNORE_CHANGE, "target": _ignore_entry(shown_path, directory),
            "key": key, "where": ignore_path,
            "because": f"`{key}` names it as staying out of the repository",
        })

    red, said = _facet_checks(configuration)
    report += said
    unconfirmed: list[Change] = []
    if not dry_run:
        # ⛔ An apply handed no plan has had nothing confirmed, so every change it
        # would make is unconfirmed and none is made.
        confirmed = shown or []
        planned_keys = {_key_of(one) for one in changes}
        shown_keys = {_key_of(one) for one in confirmed}
        unconfirmed = [one for one in changes if _key_of(one) not in shown_keys] + [
            one for one in confirmed if _key_of(one) not in planned_keys]
    outcomes: list[Outcome] = []
    if not dry_run and not unconfirmed:
        outcomes = _applied(changes, tracker)
    elif not dry_run:
        report.append(
            f"{len(unconfirmed)} change(s) differ from the plan that was confirmed, so "
            "nothing was applied; the plan is shown again and confirmed again"
        )
    return {
        "skills_root": os.path.abspath(skills_root),
        "dry_run": dry_run,
        "changes": changes,
        "outcomes": outcomes,
        "unconfirmed": unconfirmed,
        "red": red,
        "left": left,
        "report": report,
    }


def _applied(changes: list[Change], tracker: tracker_port.Port) -> list[Outcome]:
    """Each change made, each answering for itself: a failed one is reported and the rest go on."""
    outcomes: list[Outcome] = []
    files: dict[str, list[str]] = {}
    for change in changes:
        if change["kind"] == IGNORE_CHANGE:
            files.setdefault(change["where"], []).append(change["target"])
    for path, entries in files.items():
        try:
            text = ""
            if os.path.exists(path):
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            if text and not text.endswith("\n"):
                text += "\n"
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text + "".join(f"{entry}\n" for entry in entries))
        except OSError as error:
            outcomes += [{"kind": IGNORE_CHANGE, "target": entry, "done": False,
                          "detail": f"{path} could not be written: {error}"}
                         for entry in entries]
        else:
            outcomes += [{"kind": IGNORE_CHANGE, "target": entry, "done": True,
                          "detail": f"added to {path}"} for entry in entries]
    for change in changes:
        if change["kind"] != LABEL_CHANGE:
            continue
        outcome = tracker.invoke(CREATE_LABEL, change["target"])
        # ⚠️ An implementation answers whether it created the label or found it
        # there: a tracker matching names in a way this plan's reading did not
        # finds a label the plan read as missing.
        created = config.as_block(config.as_value(outcome.result)).get("created") \
            if outcome.performed else None
        outcomes.append({
            "kind": LABEL_CHANGE, "target": change["target"], "done": outcome.performed,
            "detail": (
                outcome.detail if not outcome.performed else
                "created on the tracker" if created is not False else
                "already on the tracker under the tracker's own matching, left as it is"
            ),
        })
    return outcomes


# --- the state this project is in ------------------------------------------


def state(skills_root: str) -> State:
    """Whether this project is configured, what was read, and what still stands.

    ⚠️ A project that states no configuration is **told so** rather than left to
    read a silence: this step is invoked by name, and § 7 makes that answer owed
    to whoever invokes a role in a project configuring nothing.
    """
    surface = config.surface_for(skills_root)
    with config.open_surface(surface) as handle:
        surface_text = handle.read()
    configured = config.configured(skills_root)
    answers: Block = {}
    if configured:
        path = os.path.join(skills_root, config.CONFIG_PATH)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        answers = config.as_block(_loaded(text))
        marked = _marked(text)
    else:
        marked = False
    seen = interrogate(skills_root, answers)
    standing = questions(surface_text, answers, seen["detected"], seen["menus"])
    return {
        "skills_root": os.path.abspath(skills_root),
        "configured": configured,
        "marked": marked,
        "code_root": seen["code_root"],
        "interrogation": seen["report"],
        "detected": seen["detected"],
        "questions_standing": len(standing),
        "keys_in_the_surface": len(inventory(surface_text)),
        "coverage": coverage(surface_text),
        "shortfall": shortfall(surface_text, answers) if configured else [],
        "report": [] if configured else [
            "This project states no configuration, so nothing here is adopted "
            f"yet. What the setup role writes is {config.CONFIG_PATH}, relative to "
            "the skills root, and every key it carries is stated in the "
            "configuration surface shipped with the toolkit."
        ],
    }


# --- the suite -------------------------------------------------------------


# The user part of a remote this suite reads, kept apart from the host it is
# joined to. ⛔ Never written beside a domain in this file: see the fixtures that
# compose the two.
A_USER = "a-user"


def _a_tree(files: dict[str, str]) -> str:
    """A tree carrying the files named, for a plant to be taken against."""
    root = tempfile.mkdtemp(prefix="mjolnir-setup-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


def _an_example(name: str) -> Block:
    """One shipped example read as an answers block.

    ⛔ Composed off a shipped example rather than written here, for the reason
    every fixture beside this module is: a configuration written out in full
    would stop asserting the moment a key became required elsewhere, and the half
    of it that is a *fixture* would be invisible.
    """
    with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
        return config._must_block(_loaded(handle.read()))


def _drop(answers: Block, path: str) -> Block:
    """The answers with the key at a dotted path taken out, for an arm's red side."""
    *parents, leaf = path.split(".")
    node = answers
    for name in parents:
        node = config.as_block(node.get(name) or {})
    node.pop(leaf, None)
    return answers


def _examples() -> list[str]:
    return sorted(
        name for name in os.listdir(config.EXAMPLES)
        if name.endswith((".yaml", ".yml"))
    )


def self_test() -> int:
    failures = []

    def check(label: str, held: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + (
            "" if held else f": {detail}"))
        if not held:
            failures.append(label)

    with config.open_surface(config.SURFACE) as handle:
        surface_text = handle.read()
    declared = inventory(surface_text)

    print("Every facet the surface states has a question behind it:")
    problems = coverage(surface_text)
    check("the surface and this module's table agree", not problems,
          "; ".join(problems[:4]))
    check("and the walk reaches more than a handful of keys",
          len(declared) > 100, f"reached {len(declared)}")

    print("Every question is laid out in lines, the ask last and alone (§ 8):")

    def ask_last(text: str) -> bool:
        lines = text.split("\n")
        return lines[-1].endswith("?") and (len(lines) == 1 or lines[-2] == "")

    put_keys = [key for key, one in ANSWERED_BY.items() if one.how in (ASKED, DETECTED)]
    unlaid = [key for key in put_keys if not ask_last(laid_out(ANSWERED_BY[key]))]
    check("every asked or detected key's question ends on its ask, alone", not unlaid,
          f"{unlaid[:4]}")
    one_paragraph = [key for key in put_keys
                     if not ask_last(ANSWERED_BY[key].detail if ANSWERED_BY[key].how == ASKED
                                     else f"{ANSWERED_BY[key].detail} -- which could not be "
                                          "read, so it is asked")]
    check("the one-paragraph form it replaced is caught", bool(one_paragraph),
          "the layout check held every one-paragraph question")

    # ⛔ The arm the acceptance condition names, and the one that makes the
    # coverage check a *check* rather than a snapshot: a facet added to the
    # surface after this ships reddens until this module asks for it. ⚠️ Planted
    # into a copy of the surface rather than into the file, because the undo for
    # a deliberate break is a copy and not version control's own checkout of one.
    grown = surface_text.replace(
        "environment:\n",
        "environment:\n  a_facet_nobody_asked_about: \"\"   # required\n",
        1,
    )
    check("a facet added to the surface reddens this module",
          any("a_facet_nobody_asked_about" in line for line in coverage(grown)),
          f"said {coverage(grown)[:2]!r}")

    # ⛔ And the other direction, which the first arm cannot see: an entry naming
    # a key the surface no longer declares is a question about a facet that is
    # gone. Measured while this module was being written -- one such entry.
    retired = surface_text.replace("  prose_width:", "  retired_width:", 1)
    check("a facet taken off the surface reddens it too",
          any("language.prose_width" in line for line in coverage(retired)),
          f"said {coverage(retired)[:2]!r}")

    print("\nThe nine keys a list entry opens with, which the reader does not yield:")
    entries = entry_keys(surface_text)
    check("the entry walk finds the keys written on a `- ` line",
          "host.checks.workflow" in entries and "test_tiers.tiers.tier" in entries,
          f"found {sorted(entries)!r}")
    check("and every one of them is in the inventory the coverage walks",
          set(entries) <= set(declared) | {
              path.rsplit(".", 1)[0] for path in declared if "." in path
          },
          f"outside it: {sorted(set(entries) - set(declared))!r}")

    print("\nA question carries what the surface states about its key, and no more:")
    asked = {one["key"]: one for one in questions(surface_text)}
    check("a key whose surface line states an alternation carries it as its menu",
          asked["branch_model.kind"]["menu"] == ["worktree", "in_place"],
          f"carried {asked['branch_model.kind']['menu']!r}")
    check("and says the menu came from the surface",
          asked["branch_model.kind"]["menu_from"] == "the surface",
          f"said {asked['branch_model.kind']['menu_from']!r}")
    check("a key marked `# required` says so",
          asked["host.repo"]["required"], f"carried {asked['host.repo']!r}")
    check("a key marked `# required_when` carries its condition",
          asked["tracker.board"]["required_when"] == ["tracker.kind = trello"],
          f"carried {asked['tracker.board']['required_when']!r}")
    check("a key marked `# private` says so",
          asked["day_log.attribute_to"]["private"],
          f"carried {asked['day_log.attribute_to']!r}")
    check("a carrier question whose facet may be absent names the facet",
          asked["release.carrier"]["absent_case"] == "release",
          f"carried {asked['release.carrier']['absent_case']!r}")
    check("a key the surface marks a default for carries it",
          asked["context_guard.reread"]["has_default"]
          and asked["context_guard.reread"]["default"] == "refuse",
          f"carried {asked['context_guard.reread']!r}")
    local_pass = asked["host.run_checks_locally"]
    check("the pass before a push is proposed on, and its question says what it costs (§ 18)",
          local_pass["default"] is True and "The cost: every push waits" in laid_out(
              ANSWERED_BY["host.run_checks_locally"]), f"carried {local_pass!r}")
    check("both keys of the tests a session runs locally are put (§ 31), the setting as off",
          asked["test_tiers.full_suite_locally"]["has_default"]
          and asked["test_tiers.full_suite_locally"]["default"] is False
          and "test_tiers.tiers.affected.command" in asked
          and "test_tiers.tiers.affected.command_root" in asked,
          f"carried {asked.get('test_tiers.full_suite_locally')!r}")
    check("the setting for remote end-to-end runs is put as off (§ 31), and the suite's own copy "
          "and its smoke set are asked about",
          asked["test_tiers.remote_end_to_end"]["has_default"]
          and asked["test_tiers.remote_end_to_end"]["default"] is False
          and "test_tiers.tiers.starts_copy" in asked
          and "test_tiers.tiers.smoke_scenarios" in asked,
          f"carried {asked.get('test_tiers.remote_end_to_end')!r}")
    offered = {one["key"]: one["offered"] for one in questions(
        surface_text, detected={"host.repo": "an-owner/a-name"})}
    check("each directory that outlives a checkout is offered one naming no account (§ 40)",
          all(str(offered[key]).startswith("~/") and "an-owner/a-name" in str(offered[key])
              and not config.derived_by_the_harness(str(offered[key]))
              for key, _on, _words in config.OUTLIVING_DIRECTORIES)
          and len({str(offered[key]) for key in config.OFFERED_LEAF}) == len(config.OFFERED_LEAF),
          f"offered {offered!r}")
    marked_suggested = config.surface_facts(surface_text)["suggested"]
    check("each key the surface suggests a value for is offered that value",
          bool(marked_suggested) and all(
              offered[normalized(key)] == value for key, value in marked_suggested.items()),
          f"offered {offered!r}")
    check("and no other key is offered one",
          {key for key, value in offered.items() if value}
          == set(config.OFFERED_LEAF) | {normalized(key) for key in marked_suggested},
          f"offered {offered!r}")
    check("and each says what stays unread without it",
          set(UNREAD_WITHOUT) == set(marked_suggested),
          f"stated for {sorted(UNREAD_WITHOUT)!r}")
    check("the first questions are about where the code is",
          questions(surface_text)[0]["key"].startswith("roots."),
          f"opened with {questions(surface_text)[0]['key']!r}")

    # ⛔ *Detect what is detectable, ask the rest*: a key the interrogation
    # answered is dropped rather than put with a suggestion beside it.
    fewer = {one["key"] for one in questions(
        surface_text, detected={"host.repo": "a/b"})}
    check("a key the interrogation answered is not asked",
          "host.repo" not in fewer, "it was asked anyway")
    carried = {one["key"] for one in questions(
        surface_text, answers={"host": {"repo": "a/b"}})}
    check("and neither is one the answers already carry",
          "host.repo" not in carried, "it was asked anyway")

    print("\nWhat the answers already decided is not put again:")

    def standing(answers: Block) -> set[str]:
        return {one["key"] for one in questions(surface_text, answers)}

    def under(keys: set[str], *prefixes: str) -> list[str]:
        return sorted(k for k in keys if any(
            k == p or k.startswith(f"{p}.") for p in prefixes))

    # ⛔ The adopter's shape: a configuration the reader accepts whole, with a
    # live list per entry facet, one root, the absent facets stated `none`, a
    # tracker whose kind carries no block, and no day log or billing role.
    adopter = _an_example("github-issues.yaml")
    adopter["release"] = {"carrier": ABSENT, "absent_reason": "r"}
    config._block_at(adopter, "carriers").pop("day_log")
    config._block_at(adopter, "day_log")["destination"] = {"kind": ABSENT}
    config._block_under(adopter, "language").pop("artifacts", None)
    adopter["readiness"] = [
        {**config._must_block(entry), "on_fail": "flag"}
        for entry in config._list_at(adopter, "readiness")]
    refusal = None
    try:
        config.load_text(config._dump_yaml(adopter, sort_keys=False), _a_tree({}),
                         check_paths=False)
    except ConfigError as refused:
        refusal = str(refused)
    check("the adopter's configuration is one the reader accepts",
          refusal is None, f"refused with {refusal!r}")
    left = standing(adopter)
    decided = under(
        left, "role", "writer", "type_branch_prefix", "on_fail", "test_tiers",
        "release", "deploy", "verify", "language.artifacts.day_log",
        "language.artifacts.billing_report", "language.artifacts.hours_breakdown",
        "day_log.destination.columns", "work_item.code_root", "tracker.project",
        "tracker.status_field", "tracker.lists", "tracker.transitions",
        "tracker.create_fields", "roots.code.*")
    check("a configuration the reader accepts puts none of what it decided",
          not decided, f"still put: {decided!r}")
    check("while a block it never addressed is still asked",
          "language.artifacts.session_summary" in left,
          "an unaddressed key was dropped with the decided ones")

    # Each rule both ways: the decided side above, the undecided side here.
    bare = copy.deepcopy(adopter)
    del bare["statuses"], bare["readiness"]
    check("a list answered with entries puts none of their fields, an "
          "unanswered one still does",
          {"role", "writer", "on_fail"} <= standing(bare),
          f"put {under(standing(bare), 'role', 'writer', 'on_fail')!r}")
    live = copy.deepcopy(adopter)
    live["release"] = {"carrier": "list"}
    check("a facet answered `none` puts none of its keys, a live carrier still "
          "does", "release.files.path" in standing(live),
          f"put {under(standing(live), 'release')!r}")
    no_deploy = copy.deepcopy(adopter)
    del no_deploy["deploy"]
    check("`[]` decides the block, and a block left out is still asked",
          "deploy.choices.name" in standing(no_deploy),
          f"put {under(standing(no_deploy), 'deploy')[:3]!r}")
    projects = _an_example("github-projects.yaml")
    del config._block_at(projects, "tracker")["project"]
    check("a key one kind's block carries is put under that kind",
          "tracker.project.owner" in standing(projects),
          f"put {under(standing(projects), 'tracker')!r}")
    # ⚠️ `none.yaml` writes `destination: null`, so the kind is the surface's
    # own default rather than a value the answers state.
    defaulted = standing(_an_example("none.yaml"))
    check("a kind left to the surface's default rules out another kind's keys",
          not under(defaulted, "day_log.destination.columns"),
          f"put {under(defaulted, 'day_log.destination')!r}")
    # ⚠️ Every fence shows `host.repo` beside `kind: github`, and the surface
    # marks it `# required` with no condition, so another host still owes it.
    hosted = copy.deepcopy(adopter)
    config._block_at(hosted, "host")["kind"] = "gitlab"
    del config._block_at(hosted, "host")["repo"]
    check("a key required of every kind is put whatever kind the fences show",
          "host.repo" in standing(hosted),
          f"put {under(standing(hosted), 'host')!r}")
    sheet = copy.deepcopy(adopter)
    config._block_at(sheet, "day_log")["destination"] = {"kind": "google-sheet"}
    check("and the kind that carries them still puts them",
          "day_log.destination.columns.date" in standing(sheet),
          f"put {under(standing(sheet), 'day_log.destination')!r}")
    trello = _an_example("trello.yaml")
    check("a block every named root states is not asked of the project",
          not under(standing(trello), "host"),
          f"put {under(standing(trello), 'host')[:3]!r}")
    first = config._must_block(next(iter(config._block_at(trello, "roots", "code").values())))
    del first["host"]
    check("and is asked where one root leaves it to the project",
          "host.repo" in standing(trello),
          f"put {under(standing(trello), 'host')[:3]!r}")
    check("§ 4.7's facet is asked where there are several roots",
          "work_item.code_root.carrier" in standing(_drop(
              _an_example("trello.yaml"), "work_item.code_root")),
          "it was dropped with one root's reason")
    withheld = copy.deepcopy(adopter)
    del config._block_at(withheld, "ordering", "record")["dir"]
    check("a private key left out of the tracked file is asked",
          "ordering.record.dir" in standing(withheld), "it was dropped")
    withheld["private"] = {"carrier": "file", "source": "p.yaml",
                           "keys": ["ordering.record.dir"]}
    check("and is not where `private.keys` names it",
          "ordering.record.dir" not in standing(withheld), "it was put")
    billed = copy.deepcopy(adopter)
    billed["billing"] = {"carrier": "period"}
    check("an artifact whose role runs is asked about",
          "language.artifacts.billing_report" in standing(billed), "it was dropped")

    print("\nWhat the narrowing leaves alone:")
    unanswered = {one["key"] for one in questions(surface_text)}
    asked_at_all = {k for k in inventory(surface_text)
                    if ANSWERED_BY[k].how != NOT_ASKED}
    check("with no answers, every key the surface states is still put",
          unanswered == asked_at_all,
          f"missing {sorted(asked_at_all - unanswered)[:3]!r}")
    relative = sorted({k.split(".", 1)[0] for k in asked_at_all
                       if k.split(".", 1)[0] not in blocks(surface_text)})
    check("every key put that the surface shows relatively has an anchor",
          set(relative) <= set(ANCHORS), f"unanchored: {relative!r}")
    check("and every anchor is a block a configuration carries",
          set(ANCHORS.values()) <= set(blocks(surface_text)),
          f"anchors {sorted(set(ANCHORS.values()))!r}")
    reached = {absolute(k) for k in inventory(surface_text)}
    stale = [b for b in UNREACHABLE
             if not any(k == b or k.startswith(f"{b}.") for k in reached)]
    check("every cross-facet case names a block the surface declares",
          not stale, f"declared nowhere: {stale!r}")

    # ⚠️ A vocabulary the tracker published wins over the surface's own set, and
    # it is the menu rather than the value -- so the question stays.
    with_menu = {one["key"]: one for one in questions(
        surface_text, menus={"statuses": ["Todo", "Doing", "Done"]})}
    check("a tracker's own vocabulary becomes the menu of the key it answers",
          with_menu["statuses"]["menu"] == ["Todo", "Doing", "Done"],
          f"carried {with_menu['statuses']['menu']!r}")
    check("and the question is still put, a vocabulary being a candidate set",
          "statuses" in with_menu, "the question was dropped")
    check("while the question says the menu is the tracker's",
          with_menu["statuses"]["menu_from"] == "the tracker",
          f"said {with_menu['statuses']['menu_from']!r}")

    print("\nThe absent word, held against every facet that has an absent case:")
    facts = config.surface_facts(surface_text)
    wrong = [
        facet for facet in facts["absent_reason"]
        if ABSENT not in (facts["enums"].get(f"{facet}.carrier") or [])
    ]
    check("every absent-capable facet's carrier states the one absent word",
          not wrong, f"these do not: {sorted(wrong)!r}")

    print("\nWhat the answers have to carry before anything is written:")
    for name in _examples():
        short_of = shortfall(surface_text, _an_example(name))
        check(f"{name} carries everything the surface asks for", not short_of,
              "; ".join(short_of[:3]))

    short = _an_example("none.yaml")
    del short["environment"]
    check("a block the surface declares and the answers omit is named",
          any("environment" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    short = _an_example("none.yaml")
    del config._block_at(short, "host")["repo"]
    check("a key marked required and left unanswered is named",
          any("host.repo" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    short = _an_example("trello.yaml")
    del config._block_at(short, "tracker")["board"]
    check("a conditionally required key is named where its condition holds",
          any("tracker.board" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")
    # ⚠️ The green side of the same condition, which is what keeps it a condition
    # rather than a requirement: the same key unanswered on another tracker is no
    # shortfall at all.
    other = _an_example("jira.yaml")
    check("and is not named where the condition does not hold",
          not any("tracker.board" in line for line in shortfall(surface_text, other)),
          f"said {shortfall(surface_text, other)[:2]!r}")

    short = _an_example("none.yaml")
    short["release"] = {"carrier": ABSENT}
    check("a facet stated absent with no reason is named",
          any("release.absent_reason" in line
              for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    print("\nA value a repository may not hold reaches § 28's file and no other:")
    # ⛔ The arm that keeps the placeholder form from being a second spelling: the
    # sweep forbidding a committed private value carries the same form, and the
    # two agree here or this suite says so. ⚠️ Skipped rather than failed where
    # that file is not beside this one, which is an adopter's tree: the plugin
    # ships without this repository's own tools.
    sweep = os.path.join(config.REPO_ROOT, "tools", "check_no_project_names.py")
    if os.path.isfile(sweep):
        sys.path.insert(0, os.path.dirname(sweep))
        # Held to, not depended on: imported by name so this plugin's own
        # checker does not reach for a tool no adopter has.
        sweep_module = importlib.import_module("check_no_project_names")
        placeholder: object = sweep_module.PLACEHOLDER
        sweep_reads: object = getattr(placeholder, "pattern", None)
        check("the placeholder form is the one the private-value sweep reads",
              sweep_reads == A_PLACEHOLDER.pattern,
              f"the sweep reads {sweep_reads!r} "
              f"and this module reads {A_PLACEHOLDER.pattern!r}")
    else:  # pragma: no cover -- an adopter's tree rather than this repository
        print("  --    the private-value sweep is not beside this file, so the "
              "placeholder form is held to nothing here")

    answers = _an_example("none.yaml")
    config._block_at(answers, "day_log")["attribute_to"] = "a person"
    answers["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["day_log.attribute_to"],
    }
    tracked, private = routed(surface_text, answers)
    check("the private-marked value is out of what the tracked file carries",
          _at(tracked, "day_log.attribute_to") is None,
          f"the tracked block still carries {_at(tracked, 'day_log.attribute_to')!r}")
    check("and it is in what the untracked file carries",
          private == {"day_log.attribute_to": "a person"}, f"routed {private!r}")
    check("the block it sat in is left in place rather than pruned",
          "day_log" in tracked, "the block was pruned")

    # ⛔ § 37's `rates` is the first private-marked key shaped as a **mapping**,
    # and both directions are asserted because the shape test had two arms and
    # needed three. ⚠️ The green side first: a mapping of stand-ins states the
    # key's shape and stays in the tracked file, which is what a project with no
    # § 28 layer writes -- and routing it refused that project's own write.
    shaped = _an_example("none.yaml")
    shaped["billing"] = {
        "carrier": "period",
        "projects": ["/a-project"],
        "rates": {"<the client an invocation names>": "<that client's rate>"},
    }
    tracked, private = routed(surface_text, shaped)
    check("a private-marked mapping of stand-ins stays in the tracked file",
          _at(tracked, "billing.rates") is not None and "billing.rates" not in private,
          f"routed {private!r}")

    # ⛔ And the red side, which is what the arm is for: a mapping carrying
    # somebody's own client and rate is a value, and it moves. ⚠️ Asserted
    # because a shape test written only on the green side would pass with the
    # whole arm inverted.
    real_copy: object = json.loads(json.dumps(shaped))
    real = config._must_block(config.as_value(real_copy))
    config._block_at(real, "billing")["rates"] = {"a-client": 100}
    real["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["billing.rates"],
    }
    tracked, private = routed(surface_text, real)
    check("a private-marked mapping carrying real values is routed out",
          _at(tracked, "billing.rates") is None
          and private == {"billing.rates": {"a-client": 100}},
          f"routed {private!r}, tracked {_at(tracked, 'billing.rates')!r}")
    check("a mapping with a real client and a stand-in rate is routed too",
          "billing.rates" in routed(
              surface_text,
              {**real, "billing": {**config._block_at(real, "billing"),
                                   "rates": {"a-client": "<that client's rate>"}}},
          )[1],
          "a half-stated mapping stayed in the tracked file")

    # ⛔ And the depth, which is what the shape test is read by. ⚠️ **Measured
    # on the three-shape form**: a mapping whose entries are themselves
    # stand-in containers was routed out, which is the same failure that form
    # was written to fix, one level down.
    nested = _an_example("none.yaml")
    nested["billing"] = {
        "carrier": "period",
        "projects": ["/a-project"],
        "rates": {"<the client an invocation names>": ["<that client's rate>"]},
    }
    tracked, private = routed(surface_text, nested)
    check("a stand-in nested one level deeper still states shape, so it stays",
          _at(tracked, "billing.rates") is not None
          and "billing.rates" not in private,
          f"routed {private!r}")

    # ⛔ And a project with a private value and no private layer is **refused**:
    # the one thing that must never happen is the value landing in the tracked
    # file for want of anywhere else to put it.
    answers = _an_example("none.yaml")
    config._block_at(answers, "day_log")["attribute_to"] = "a person"
    root = _a_tree({})
    written = write(root, answers)
    check("a private value with no private layer stated refuses the write",
          not written["holds"], "the write held")
    check("and the refusal names the key and the facet",
          any("day_log.attribute_to" in line and "private.carrier" in line
              for line in written["report"]),
          f"said {written['report']!r}")
    check("with nothing written at all",
          not os.path.exists(os.path.join(root, config.CONFIG_PATH)),
          "a file was written")

    # ⛔ The always-loaded ceiling (§ 38, the person's ruling on issue 787): setup measures a
    # project's rules file and proposes the ceiling at it, and writes no configuration without
    # one. The fixture's `CLAUDE.md` is a large one, over the 110,000 characters asserted below.
    section = "## A section of the rules\n\n" + "a rule every session is handed\n" * 400
    rules_body = "# Project rules\n\n" + section * 10
    ruled = _a_tree({"CLAUDE.md": rules_body})
    for argv in (["init", "-q"], ["add", "CLAUDE.md"]):
        subprocess.run(["git", "-C", ruled, *argv], check=True, capture_output=True)
    measured = measure_always_loaded(ruled)
    proposed_block = config.as_block(config.as_block(measured.get("proposed")).get(
        "always_loaded"))
    check("setup measures a ~120k-character CLAUDE.md and proposes the ceiling at that total",
          len(rules_body) > 110000 and measured.get("held") == len(rules_body) // 4
          and proposed_block.get("tokens") == measured.get("held")
          and "CLAUDE.md" in config.as_texts(proposed_block.get("rules")),
          f"{ {k: v for k, v in measured.items() if k != 'above_target'} }")
    check("and a target below it, at the size once each `##` unit moves to a file read on demand",
          isinstance(proposed_block.get("target"), int)
          and int(str(proposed_block.get("target"))) < int(str(measured.get("held"))),
          f"{proposed_block}")
    # The documents facet answered, so the proposal carries a documents block to measure into.
    documents_answered: Block = {"documents": {"carrier": "none",
                                               "absent_reason": "no prose is governed"}}
    alone = tempfile.mkdtemp(prefix="mjolnir-setup-")
    proposed_here = propose(ruled, documents_answered, search_root=alone)
    check("setup's proposal carries that block, the ceiling at the measured total",
          _at(proposed_here["proposal"], ALWAYS_LOADED_CEILING) == measured.get("held")
          and _at(proposed_here["proposal"], "documents.budget.always_loaded.rules")
          == proposed_block.get("rules"),
          f"{config.as_block(proposed_here['proposal'].get('documents')).get('budget')}")
    def ledger_lines(merge: Block, contract: Block) -> list[str]:
        policy_answers: Block = {**documents_answered, "merge": merge, "contract": contract}
        return [line for line in propose(ruled, policy_answers, search_root=alone)["report"]
                if "criteria ledger" in line]
    check("a proposal merging unasked and keeping no criteria ledger says each merge is still asked",
          len(ledger_lines({"mode": "auto_when_proven"}, {"scope": "none"})) == 1)
    check("one keeping a ledger per item is told nothing",
          ledger_lines({"mode": "auto_when_proven"}, {"scope": "item"}) == [])
    check("and neither is one whose merges are asked",
          ledger_lines({"mode": "ask"}, {"scope": "none"}) == [])
    # ⛔ § 38's ceiling on one rules file: said where a file is over it, never raised to fit.
    said_within = _rules_files_over(ruled, proposed_here["proposal"])
    grown = _a_tree({"CLAUDE.md": rules_body + section * 5})
    for argv in (["init", "-q"], ["add", "CLAUDE.md"]):
        subprocess.run(["git", "-C", grown, *argv], check=True, capture_output=True)
    over_here = propose(grown, documents_answered, search_root=alone)
    check("a rules file within the default ceiling adds no line to the proposal's report",
          said_within == [], f"{said_within}")
    check("one over it is named with the split, and the proposal leaves the ceiling at its default",
          any(line.startswith("`CLAUDE.md` holds") and "refused until the file is split" in line
              for line in over_here["report"])
          and _at(over_here["proposal"], "documents.rules_files.ceiling") in (None, 150000),
          f"{over_here['report']}")
    answered_ceiling: Block = {"documents": {
        "carrier": "none", "absent_reason": "no prose is governed",
        "budget": {"always_loaded": {"tokens": 7}}}}
    kept_answer = propose(ruled, answered_ceiling, search_root=alone)
    check("and a ceiling the person's answers state is kept rather than measured over",
          _at(kept_answer["proposal"], ALWAYS_LOADED_CEILING) == 7,
          f"{config.as_block(kept_answer['proposal'].get('documents')).get('budget')}")
    unceiled = _drop(_an_example("none.yaml"), "documents.budget")
    refused_write = write(ruled, unceiled)
    check("its write refuses answers stating no always-loaded ceiling, naming the key",
          not refused_write["holds"]
          and any(ALWAYS_LOADED_CEILING in line for line in refused_write["report"])
          and not os.path.exists(os.path.join(ruled, config.CONFIG_PATH)),
          f"said {refused_write['report']!r}")
    ceiled_write = write(ruled, _an_example("none.yaml"))
    check("and with the ceiling stated the write holds", ceiled_write["holds"],
          f"said {ceiled_write['report']!r}")
    # ⛔ A file already carrying every answer and no ceiling is refused, never read as a no-op.
    bare_root = _a_tree({})
    rendered_bare = render(surface_text, routed(surface_text, unceiled)[0])
    os.makedirs(os.path.dirname(os.path.join(bare_root, config.CONFIG_PATH)), exist_ok=True)
    with open(os.path.join(bare_root, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
        handle.write(rendered_bare)
    unchanged_write = write(bare_root, unceiled)
    check("a write over a file already carrying every answer and no ceiling is refused",
          not unchanged_write["holds"]
          and any(ALWAYS_LOADED_CEILING in line for line in unchanged_write["report"]),
          f"said {unchanged_write['report']!r}")
    # ⛔ The window threshold, by the same two arms: a new file, and one already carrying every
    # answer. Declining it is an answer, so the write then holds.
    undecided_answers = _drop(_an_example("none.yaml"), "context.window")
    for label, where_to in (("a new file", _a_tree({})), ("a file already carrying every answer",
                                                          _a_tree({}))):
        file_at = os.path.join(where_to, config.CONFIG_PATH)
        if label != "a new file":
            os.makedirs(os.path.dirname(file_at), exist_ok=True)
            with open(file_at, "w", encoding="utf-8") as handle:
                handle.write(render(surface_text, routed(surface_text, undecided_answers)[0]))
        undecided_write = write(where_to, undecided_answers)
        check(f"the write of an undecided window threshold is refused, naming both keys ({label})",
              not undecided_write["holds"] and not undecided_write["written"]
              and any(config.WINDOW_THRESHOLD in line and config.WINDOW_DECLINED in line
                      for line in undecided_write["report"]),
              f"said {undecided_write['report']!r}")
    for label, on_disk in (("first configuration", False), ("already configured", True)):
        answers_kept: list[tuple[str, str, Block]] = [
            ("neither key", "none.yaml", {}),
            ("the list", "none.yaml", {"full_suite": [{"workflow": "a-suite"}]}),
            ("the stated absence", "none.yaml", {"no_tests": "a planted reason"}),
            ("neither key, several code roots", "trello.yaml", {}),
            ("the list, several code roots", "trello.yaml", {"full_suite": [
                {"workflow": "Web checks"}, {"workflow": "Api checks"}, {"workflow": "Build"}]}),
        ]
        for keeps, example, settled_by in answers_kept:
            cutting_answers = config.as_block(_copied(_an_example(example)))
            cutting_answers["release"] = {
                "carrier": "list", "publishes_packages": False, "changelog_ci_owned": False,
                "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
            tiers_kept = config.as_block(cutting_answers["test_tiers"])
            tiers_kept.pop("at_release", None)
            if example == "none.yaml":
                tiers_kept = {"carrier": ABSENT, "absent_reason": "a stated reason"}
                config.as_block(cutting_answers["host"])["checks"] = [
                    {"workflow": "a-suite", "mirrors": "a-runner test",
                     "triggers": ["push -> main"]}]
            if settled_by:
                tiers_kept["at_release"] = settled_by
            cutting_answers["test_tiers"] = tiers_kept
            where_to = _a_tree({})
            if on_disk:
                os.makedirs(os.path.join(where_to, ".claude"))
                with open(os.path.join(where_to, config.CONFIG_PATH), "w", encoding="utf-8") \
                        as handle:
                    handle.write(render(surface_text, routed(surface_text, cutting_answers)[0]))
            suite_write = write(where_to, cutting_answers)
            named = any(config.FULL_SUITE in line and config.NO_TESTS in line
                        for line in suite_write["report"])
            check(f"⛔ a project that cuts releases is written with a suite list or a stated "
                  f"absence of tests, and refused with neither ({keeps}, {label})",
                  suite_write["holds"] is bool(settled_by) and named is not bool(settled_by),
                  f"said {suite_write['report']!r}")
    declined_answers = config.as_block(_copied(undecided_answers))
    _put(declined_answers, config.WINDOW_DECLINED, "a stated reason")
    declined_write = write(_a_tree({}), declined_answers)
    check("and declined with a reason, the write holds", declined_write["holds"],
          f"said {declined_write['report']!r}")
    # ⛔ The decision changed later, each way: the file's other key gives way, its comment and
    # everything beside it kept.
    counted_answers = config.as_block(_copied(undecided_answers))
    _put(counted_answers, config.WINDOW_THRESHOLD, 1000)
    for label, decided_first, decided_later, gone, now_states in (
        ("a decline answered later with a number", declined_answers, counted_answers,
         config.WINDOW_DECLINED, config.WINDOW_THRESHOLD),
        ("a number answered later with a decline", counted_answers, declined_answers,
         config.WINDOW_THRESHOLD, config.WINDOW_DECLINED),
    ):
        where_to = _a_tree({})
        write(where_to, decided_first)
        file_at = os.path.join(where_to, config.CONFIG_PATH)
        with open(file_at, encoding="utf-8") as handle:
            noted = handle.read().replace("  window:\n", "  window:\n    # a planted note\n", 1)
        with open(file_at, "w", encoding="utf-8") as handle:
            handle.write(noted)
        changed_write = write(where_to, decided_later)
        with open(file_at, encoding="utf-8") as handle:
            written_text = handle.read()
        read_back = _loaded(written_text) or {}
        check(f"⛔ {label} replaces it, and says so",
              changed_write["holds"] and changed_write["changed"] == [now_states]
              and _at(read_back, gone) is None
              and _at(read_back, now_states) == _at(decided_later, now_states)
              and "# a planted note" in written_text
              and any(gone in line for line in changed_write["report"]),
              f"said {changed_write!r}")
        proposed_change = propose(
            where_to,
            answers=config.as_block({"context": {"window": _at(decided_later, "context.window")}}),
            search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        check(f"and {label} is proposed alone",
              proposed_change["plan"]["holds"]
              and _at(proposed_change["proposal"], "context.window")
              == _at(decided_later, "context.window"),
              f"proposed {_at(proposed_change['proposal'], 'context.window')!r}; "
              f"plan {proposed_change['plan']['report']!r}")
    over_target = measure_always_loaded(ruled)
    above = config.as_texts(over_target.get("above_target"))
    check("a total above the stated target names the file, its `##` units and the move, "
          "and nothing is refused for it",
          over_target.get("held") is not None and len(above) == 1
          and above[0].startswith("CLAUDE.md is") and "a-section-of-the-rules" in above[0]
          and "files read on demand" in above[0] and "a line in CLAUDE.md" in above[0],
          f"{above}")

    # ⛔ What a session starts with (§ What a project is asked): the verb prints the reading, and
    # writes the person's local settings for an accepted id and for nothing else. The reading's
    # own suite is `session_start.py`; what is held here is the verb over it.
    import session_start  # noqa: PLC0415 -- the verb's own module

    def session_verb(planted: session_start.Planted, *ids: str) -> tuple[int, str]:
        argv = ["session-start", "--skills-root", planted.root]
        for one in ids:
            argv += ["--switch-off", one]
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            status = _main(argv)
        return status, printed.getvalue()

    with tempfile.TemporaryDirectory() as stage:
        planted = session_start.two_of_each(stage)
        settings_before = session_start.every_file(planted.base)
        with session_start.harness_at(planted.home):
            status, printed = session_verb(planted)
            check("setup names the uncalled server and plugin and proposes only those",
                  status == 0 and '"id": "plugin:idle@market"' in printed
                  and "may be switched off as `server:Quiet Notes`" in printed
                  and "switched off as `plugin:busy@market`" not in printed
                  and "switched off as `server:Loud Notes`" not in printed, printed)
            check("with nothing of a call's arguments or result in it",
                  session_start.MARKER not in printed, printed)
            check("and without a yes no file moves",
                  session_start.every_file(planted.base) == settings_before)
            status, printed = session_verb(planted, "server:Loud Notes")
            check("an id nobody proposed is refused with exit 1 and nothing written",
                  status == 1 and session_start.every_file(planted.base) == settings_before,
                  printed)
            status, printed = session_verb(planted, "server:Quiet Notes")
            check("an accepted id changes the local settings file and no other", status == 0 and {
                path for path, held in session_start.every_file(planted.base).items()
                if settings_before.get(path) != held} == {planted.local()}, printed)
    with tempfile.TemporaryDirectory() as stage:
        planted = session_start.Planted(stage)
        with session_start.harness_at(planted.home):
            status, printed = session_verb(planted)
            check("a project with no stored transcript is unread, exit 0, with no proposal",
                  status == 0 and '"state": "unread"' in printed
                  and '"proposals": []' in printed, printed)
            session_start.with_calendars(planted, "a-calendar")
            planted.session(*session_start.listed("claude.ai Dates", tool="list_events"))
            status, printed = session_verb(planted)
            check("a configured calendar's connector is not proposed",
                  status == 0 and '"proposals": []' in printed
                  and '"verdict": "held"' in printed, printed)

    # ⛔ § 28's named block: the whole block moves to the untracked file, and the
    # write holds -- read back against the layer it is about to write, since a
    # named block is read at load. ⚠️ Measured before this arm existed: the
    # block stayed in the tracked answers and the read-back refused the write.
    answers = _an_example("none.yaml")
    answers["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": [],
        "blocks": [{"block": "day_log", "reason": "a repository rule bars this tooling"}],
    }
    tracked, private = routed(surface_text, answers)
    check("a named block is out of what the tracked file carries",
          "day_log" not in tracked, f"the tracked file still carries {tracked.get('day_log')!r}")
    check("and it is in what the untracked file carries, whole and under its own path",
          private.get("day_log") == answers["day_log"], f"routed {sorted(private)!r}")
    # ⛔ A private-marked value inside the named block travels with the block and
    # is never a second entry of its own. ⚠️ Reproduced before the skip existed:
    # the file carried `day_log.attribute_to` beside the block holding it.
    inside_copy: object = json.loads(json.dumps(answers))
    inside = config._must_block(config.as_value(inside_copy))
    config._block_at(inside, "day_log")["attribute_to"] = "a person"
    _tracked, private = routed(surface_text, inside)
    check("a marked value inside a named block is routed with the block, not beside it",
          sorted(private) == ["day_log"]
          and config._block_at(private, "day_log").get("attribute_to") == "a person",
          f"routed {sorted(private)!r}")
    root = _a_tree({})
    written = write(root, answers)
    check("a project naming a block is written, and the reader accepts both files",
          written["holds"] and "private.yaml" in written["written"],
          f"said {written['report']!r}")
    if written["holds"]:
        with open(os.path.join(root, config.CONFIG_PATH), encoding="utf-8") as handle:
            text = handle.read()
        loaded = config.load_text(text, root, check_paths=False)
        check("the written tracked file states no day_log block, and the reader resolves one",
              not any(line.startswith("day_log:") for line in text.splitlines())
              and loaded.get("day_log.round_to")
              == config._block_at(answers, "day_log")["round_to"],
              "the block is in the tracked file or did not resolve")

    print("\nA project that has never seen the toolkit, once per tracker:")
    for name in _examples():
        answers = _an_example(name)
        root = _a_tree({})
        written = write(root, answers)
        if not written["holds"]:
            check(f"{name} is written into a fresh tree", False,
                  "; ".join(written["report"][:2]))
            continue
        path = os.path.join(root, config.CONFIG_PATH)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        refusal = None
        try:
            config.load_text(text, root, check_paths=False)
        except (ConfigError, OSError) as refused:
            refusal = str(refused)
        check(f"{name} is written into a fresh tree and the reader accepts it",
              refusal is None, f"refused with {refusal!r}")
        check(f"{name}'s file carries the head marker", _marked(text),
              "no marker at its head")
        # ⛔ Idempotence, asserted on the **bytes**: a second run leaves the file
        # byte-identical, which is what makes re-running this step on a
        # configured project safe rather than merely reported as safe.
        again = write(root, answers)
        with open(path, encoding="utf-8") as handle:
            after = handle.read()
        check(f"{name} re-written changes nothing it was not asked to",
              again["holds"] and after == text and not again["changed"],
              f"changed {again.get('changed')!r}")

    print("\nA merge policy written with no path or size limit:")
    unlimited = _an_example("github-issues.yaml")
    unlimited["merge"] = {"mode": "auto_when_proven"}
    unlimited_written = write(_a_tree({}), unlimited)
    check("a configuration stating the policy and no tier is written and read back",
          unlimited_written["holds"], f"{unlimited_written!r}"[:400])

    print("\nA configured project, edited key by key:")
    root = _a_tree({})
    answers = _an_example("github-issues.yaml")
    write(root, answers)
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        before = handle.read()
    # A comment and a blank line a project would have added itself, which a round
    # trip through a parser takes out with nothing reporting the loss.
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(before.replace(
            "language:", "# the register below was argued out with the team\nlanguage:", 1))
    config._block_at(answers, "language")["prose_width"] = 92
    written = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        after = handle.read()
    check("the one key asked for is the only one reported changed",
          written["changed"] == ["language.prose_width"],
          f"changed {written['changed']!r}")
    check("the project's own comment is still there",
          "argued out with the team" in after, "the comment was taken out")
    check("and the key the edit was asked for carries the new value",
          config.load_text(after, root, check_paths=False).get(
              "language.prose_width") == 92,
          "the reader resolves something else")

    # ⛔ The second read-back condition, which is **not** the first: this file
    # loads clean, so nothing refuses it, and the text an edit goes into is not
    # the text the reader resolves. Planted by hand because no answers block
    # produces it -- a key stated twice inside one block, where the parser takes
    # the last and this editor finds the first.
    #
    # ⚠️ The plant is a *duplicate inside the same block* rather than a second
    # block appended at the end: the appended form replaces the whole block and
    # is then refused for the keys it drops, which is the **first** condition
    # firing and would leave this arm asserting nothing. Measured while this
    # suite was being written.
    doubled = _a_tree({config.CONFIG_PATH: before.replace(
        "  prose_width: 100\n", "  prose_width: 100\n  prose_width: 70\n", 1)})
    assert "prose_width: 70" in open(
        os.path.join(doubled, config.CONFIG_PATH), encoding="utf-8").read(), (
        "the plant did not go in, so this arm would assert nothing"
    )
    config._block_at(answers, "language")["prose_width"] = 55
    written = write(doubled, answers)
    check("a file that loads and does not carry the change refuses the write",
          not written["holds"], "the write held")
    check("and says so rather than reporting a clean write",
          any("does not carry" in line for line in written["report"]),
          f"said {written['report']!r}")

    # ⛔ The bound the child search is strict for, and the one defect of this
    # editor measured by review rather than by a failing case: asked for a key
    # one block does not have, a search that stopped only at column zero ran on
    # into the **sibling** block and edited a key of that name there. Planted
    # with two sibling blocks at one depth, each holding a key the other does
    # not: `landing` has no `kind` and `runs` has one.
    siblings = (
        "host:\n"
        "  landing:\n"
        "    method: squash\n"
        "  runs:\n"
        "    kind: github\n"
    )
    out, changed, unplaced = edited(
        siblings, {"host": {"landing": {"kind": "a-kind"}}})
    check("a key one block does not have is not found in the block beside it",
          changed == ["host.landing.kind"] and not unplaced
          and out == siblings.replace(
              "    method: squash\n",
              "    method: squash\n    kind: a-kind\n")
          and config._block_at(_loaded(out), "host", "runs") == {"kind": "github"},
          f"changed {changed!r}, unplaced {unplaced!r}, left {out!r}")
    check("while the key the block does have is still reached",
          edited(siblings, {"host": {"runs": {"kind": "a-kind"}}})[1]
          == ["host.runs.kind"],
          f"changed {edited(siblings, {'host': {'runs': {'kind': 'x'}}})[1]!r}")

    # ⛔ A key new to a block the file already has, which is how a person comes
    # back to setup to answer what the first run left open. The block is found,
    # the child is verifiably absent from it, and the block is in the shape the
    # renderer writes -- so the child goes in, and nothing is stated twice.
    root = _a_tree({})
    answers = _an_example("github-issues.yaml")
    assert "pull_request_title" not in config._block_at(answers, "host"), (
        "the example states the key, so this arm would assert nothing"
    )
    write(root, answers)
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        first_text = handle.read()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(first_text.replace("host:\n", "host:  # argued out with the team\n", 1))
    config._block_at(answers, "host")["pull_request_title"] = {
        "reference": "#<number>", "repeated": False, "into": ["*"]}
    written = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        grown = handle.read()
    check("a key new to a block the file has is placed and the read-back holds",
          written["holds"] and sorted(written["changed"]) == [
              "host.pull_request_title.into", "host.pull_request_title.reference",
              "host.pull_request_title.repeated"],
          f"held {written['holds']!r}, said {written['report']!r}")
    resolved = config.load_text(grown, root, check_paths=False)
    check("and the reader resolves it inside that block",
          resolved.get("host.pull_request_title.reference") == "#<number>"
          and resolved.get("host.kind") == config._block_at(answers, "host")["kind"]
          and grown.count("\nhost:") == 1 and grown.count("pull_request_title:") == 1,
          f"left {grown!r}")
    check("with the file's own comment still there",
          "argued out with the team" in grown, "the comment was taken out")
    again = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        after = handle.read()
    check("and a second run leaves the file byte-identical",
          again["holds"] and not again["changed"] and after == grown,
          f"changed {again.get('changed')!r}")

    # ⛔ A top-level block the file does not have at all goes at its end, which
    # is where a block nothing states can go without splitting another.
    out, changed, unplaced = edited(
        "host:\n  kind: github\n", {"tracker": {"kind": "a-kind"}})
    check("a top-level block absent from the file is placed at its end",
          out == "host:\n  kind: github\ntracker:\n  kind: a-kind\n"
          and changed == ["tracker.kind"] and not unplaced,
          f"left {out!r}, unplaced {unplaced!r}")
    out, changed, unplaced = edited(
        "host:\n  kind: github", {"tracker": {"kind": "a-kind"}})
    check("even where the file carries no terminator",
          _loaded(out) == {"host": {"kind": "github"},
                                  "tracker": {"kind": "a-kind"}},
          f"left {out!r}")

    # ⛔ The case the refusal is for, which stands: a parent in flow style
    # parses as a mapping, so only its own line says it is not a block.
    for shape, text in (
        ("a parent written in flow style", "host: {kind: github}\n"),
        # ⚠️ Across lines, so the continuation reads like a child indent and
        # the opener's own line is the only thing saying this is not a block.
        ("a parent in flow style across lines",
         "host: {kind: github,\n  runs: {kind: github}}\n"),
        ("a parent stating a scalar", "host: github\n"),
        ("a parent stating nothing to read a child indent from", "host:\nother: 1\n"),
    ):
        out, changed, unplaced = edited(text, {"host": {"repo": "an/repo"}})
        check(f"{shape} is still reported, never edited",
              unplaced == ["host.repo"] and not changed and out == text,
              f"changed {changed!r}, left {out!r}")

    # ⛔ A placement that would move anything but its own key is reported, the
    # caller's read-back reading only the keys it changed. Both found by review
    # rather than by a failing case: a keep-chomped scalar ending the parent's
    # block loses its trailing lines to the insertion, and a block appended
    # after a document's end marker is a file that no longer parses.
    placements: list[tuple[str, str, Block, str]] = [
        ("a placement that would change a sibling's value",
         "host:\n  note: |+\n    kept\n\n\ntracker:\n  kind: x\n",
         {"host": {"repo": "an/repo"}}, "host.repo"),
        ("a placement after a document's end marker",
         "host:\n  kind: github\n...\n", {"tracker": {"kind": "x"}}, "tracker.kind"),
    ]
    for shape, text, placed, path in placements:
        out, changed, unplaced = edited(text, placed)
        check(f"{shape} is reported, never edited",
              unplaced == [path] and not changed and out == text,
              f"changed {changed!r}, left {out!r}")

    # ⚠️ The one thing an edit does **not** keep, stated as a bound rather than
    # found later: a key whose value is a list is replaced whole -- an entry's
    # position carries meaning the facets state -- so a comment written *inside*
    # that list does not survive an edit of it. A comment anywhere else does.
    with_a_note = (
        "host:\n"
        "  checks:\n"
        "    # the first of these was argued out with the team\n"
        "    - workflow: \"A check\"\n"
        "  kind: github\n"
    )
    out, changed, _ = edited(
        with_a_note, {"host": {"checks": [{"workflow": "Another"}]}})
    check("a comment inside a list does not survive an edit of that list",
          changed == ["host.checks"] and "argued out" not in out,
          f"left {out!r}")
    check("while the keys beside the list are untouched",
          "kind: github" in out, f"left {out!r}")

    # ⛔ A list in the shape `render` itself writes, edited by a second run on
    # the file the first run wrote: `yaml.safe_dump` puts a block sequence's
    # entries at the parent key's own column, and an editor judging the block by
    # indent alone replaced the key line and left the old entries under it. Every
    # top-level list the renderer emits, plus two nested ones, each changed alone
    # and held to the read-back, to one statement of the key, and to a second run
    # that leaves the bytes alone. ⚠️ The change per key is one the reader
    # accepts -- an order a facet may hold, or an entry fewer -- so a refusal
    # here is the editor's and not the answers'.
    print("\nA list in the shape the renderer writes, edited by a second run:")
    rendered_lists = _an_example("jira.yaml")
    config._block_under(rendered_lists, "already_run")["never_guard"] = [
        "a-mirrored-command", "another-mirrored-command"]
    config._block_under(rendered_lists, "tracker", "policy")["forbid_on_item"] = [
        "credentials", "file_paths"]
    changes: dict[str, Callable[[list[Value]], list[Value]]] = {
        "statuses": lambda entries: entries[::-1],
        "readiness": lambda entries: entries[:-1],
        "done": lambda entries: entries[:-1],
        "reversals": lambda entries: entries[:-1],
        "deploy": lambda entries: entries[::-1],
        "checks_local": lambda entries: entries[::-1],
        "body_sections": lambda entries: entries[:-1],
        "already_run.never_guard": lambda entries: entries[:-1],
        "tracker.policy.forbid_on_item": lambda entries: entries[::-1],
    }
    for key, change in changes.items():
        root = _a_tree({})
        first_run = write(root, rendered_lists)
        path = os.path.join(root, config.CONFIG_PATH)
        before_text = open(path, encoding="utf-8").read()
        leaf = key.rpartition(".")[2]
        column = "  " * key.count(".")
        assert first_run["holds"] and re.search(
            rf"^{column}{leaf}:\n{column}- ", before_text, re.M), (
            f"the first run did not render `{key}` with its entries at the key's "
            "own column, so this arm would assert nothing"
        )
        answers = copy.deepcopy(rendered_lists)
        parent, _, _ = key.rpartition(".")
        holder = config._must_block(_at(answers, parent)) if parent else answers
        holder[leaf] = change(config._must_list(holder[leaf]))
        assert holder[leaf] != _at(rendered_lists, key), (
            f"the change to `{key}` changed nothing, so this arm would assert nothing"
        )
        second = write(root, answers)
        after = open(path, encoding="utf-8").read()
        statements: list[str] = re.findall(rf"^{column}{leaf}:", after, re.M)
        check(f"`{key}` changed alone in a rendered file is written and read back",
              second["holds"] and second["changed"] == [key],
              f"held {second['holds']}, changed {second['changed']!r}, "
              f"said {second['report'][-1:]!r}")
        check(f"and the file states `{key}` once, carrying the new list",
              len(statements) == 1
              and _at(_loaded(after), key) == holder[leaf],
              f"left {_at(_loaded(after) or {}, key)!r}")
        third = write(root, answers)
        check(f"and a run after the edit of `{key}` leaves the bytes alone",
              third["holds"] and not third["changed"]
              and open(path, encoding="utf-8").read() == after,
              f"changed {third['changed']!r}")

    # ⛔ The same shape after a person has written into it: a comment at the
    # list key's own column ended the block where it stood, so the entries
    # below it survived the edit and the reader appended them. One written
    # after the last entry is about the next key and has to stay with it.
    for where, text in (
        ("between the key and its entries", "a: 1\nlist:\n# a note\n- x\n- y\nb: 2\n"),
        ("between two entries", "a: 1\nlist:\n- x\n# a note\n- y\nb: 2\n"),
        ("between two entries of a nested list",
         "a: 1\nouter:\n  list:\n  - x\n  # a note\n  - y\n  k: 1\nb: 2\n"),
    ):
        is_nested = "outer" in text
        wanted_doc: Block = ({"a": 1, "outer": {"list": ["z"], "k": 1}, "b": 2} if is_nested
                             else {"a": 1, "list": ["z"], "b": 2})
        out, changed, _ = edited(text, wanted_doc)
        check(f"a comment {where} is taken with the list rather than ending it",
              _loaded(out) == wanted_doc, f"left {_loaded(out)!r}")
    after_the_list = "a: 1\nlist:\n- x\n- y\n# about b\nb: 2\n"
    out, changed, _ = edited(after_the_list, {"a": 1, "list": ["z"], "b": 2})
    check("while a comment after the last entry stays with the key after it",
          out == "a: 1\nlist:\n- z\n# about b\nb: 2\n", f"left {out!r}")

    print("\nWhat the interrogation reads, and what it reports it could not:")
    root = _a_tree({})
    seen = interrogate(root)
    check("a tree that is not a repository is reported unestablished",
          any(one["reading"] == GIT_TREE and one["answer"] == UNESTABLISHED
              for one in seen["report"]),
          f"reported {seen['report']!r}")
    check("and nothing is detected from it rather than a root being guessed",
          "roots.code.*.path" not in seen["detected"],
          f"detected {seen['detected']!r}")

    # ⛔ A repository whose own directory is reached through a symlink, which is
    # the ordinary state of a temporary tree on at least one system this runs on.
    # git answers with the resolved path and a skills root keeps what the caller
    # wrote, so an unresolved comparison reports the root as a stack of `..`
    # segments -- written into `roots.code`, that is the path every later call
    # addresses. Measured as a defect in this module rather than argued.
    repository = _a_tree({})
    started = subprocess.run(["git", "init", "-q", repository],
                             capture_output=True, text=True)
    if started.returncode == 0:
        seen = interrogate(repository)
        check("a root reached through a symlink still reads as the root itself",
              seen["detected"].get("roots.code.*.path") == ".",
              f"detected {seen['detected'].get('roots.code.*.path')!r}")
    else:  # pragma: no cover -- a runner with no git on the path
        print("  --    git is not on this path, so the root reading is held to "
              "nothing here")

    remotes: list[tuple[str, tuple[str, str]]] = [
        ("https://a-host.example/an-owner/a-name.git", ("a-host", "an-owner/a-name")),
        # ⚠️ The two forms carrying a user before the host are **composed** rather
        # than written: the sweep that forbids an address in a tracked file reads
        # `word@domain` wherever it appears, and a fixture of that shape reddens
        # it however fictional the domain is. Measured -- the first form of these
        # two lines did. ⛔ Composed and not dropped: the shapes a host publishes
        # are what this reading has to cover, and the one that looks least like a
        # URL is the one a project is likeliest to have.
        (A_USER + "@a-host.example:an-owner/a-name.git",
         ("a-host", "an-owner/a-name")),
        ("ssh://" + A_USER + "@a-host.example:22/an-owner/a-name",
         ("a-host", "an-owner/a-name")),
    ]
    for remote, wanted_slug in remotes:
        domain, slug = _slug(remote)
        check(f"the slug is read out of {remote}",
              (_kind_from(domain or ""), slug) == wanted_slug,
              f"read {(_kind_from(domain or ''), slug)!r}")
    check("a remote in no shape this reads leaves both unestablished",
          _slug("this is not a remote") == (None, None),
          f"read {_slug('this is not a remote')!r}")

    # ⛔ The tracker half, with no tracker answered yet: reported as nothing to
    # interrogate rather than as a tracker that answered nothing.
    nothing = _vocabularies({}, {})
    check("with no tracker answered, the vocabularies are unestablished",
          nothing["answer"] == UNESTABLISHED, f"answered {nothing!r}")
    check("and the reason says the question has not been answered yet",
          "has not been answered" in nothing["because"],
          f"said {nothing['because']!r}")

    # ⛔ The tracker half with the tracker answered and its address only
    # detected: the first pass reads the slug off the remote, and a tracker that
    # is the code host's own is addressed by nothing else. Driven through
    # `interrogate` in a real tree, against a transport standing in for the host.
    from adapters import github_issues
    addressing: Block = {
        "tracker": {"kind": "github-issues"},
        "branch_model": {"kind": "worktree"},
        "host": {"landing": {"method": "squash", "delete_branch": "host"}},
    }

    def a_host(args: list[str], parse: bool) -> object:
        if args[:2] == ["label", "list"]:
            return [{"name": "a-label"}, {"name": "another-label"}]
        if args[:2] == ["api", "graphql"]:
            return {"data": {"repository": {"issueTypes": None}}}
        raise tracker_port.HostUnavailable(f"no answer planted for {args!r}")

    def tracker_reading(seen: Interrogation) -> Reading:
        return next(one for one in seen["report"]
                    if one["reading"] == TRACKER_VOCABULARY)

    # ⚠️ Swapped and put back by name: the seam is the adapter's, and this
    # suite stands a transport in for it without restating its type.
    standing_transport: object = github_issues.TRANSPORT
    setattr(github_issues, "TRANSPORT", a_host)
    try:
        remoted = _a_tree({"a-file": "a line\n"})
        _git(remoted, "init", "-q")
        _git(remoted, "remote", "add", "origin",
             "https://a-host.example/an-owner/a-name.git")
        seen = interrogate(remoted, addressing)
        reading = tracker_reading(seen)
        check("with the repository detected and not answered, the slug is "
              "detected", seen["detected"].get("host.repo") == "an-owner/a-name",
              f"detected {seen['detected']!r}")
        check("and the tracker's vocabularies are read through it",
              reading["answer"] == READ, f"answered {reading!r}")
        check("and the labels come back as the menu they are",
              seen["menus"].get("work_item.type.label_prefix")
              == ["a-label", "another-label"], f"menus {seen['menus']!r}")
        check("and the statuses with them",
              bool(seen["menus"].get("statuses")), f"menus {seen['menus']!r}")

        unremoted = _a_tree({"a-file": "a line\n"})
        _git(unremoted, "init", "-q")
        crashed: Exception | None = None
        unremoted_seen: Interrogation | None = None
        try:
            unremoted_seen = interrogate(unremoted, addressing)
        except Exception as error:  # the defect this holds: a traceback
            crashed = error
        check("with no remote and nothing answered, interrogation does not crash",
              crashed is None, f"raised {crashed!r}")
        unremoted_reading = tracker_reading(unremoted_seen) if unremoted_seen else None
        check("and the tracker reading is unestablished",
              unremoted_reading is not None and unremoted_reading["answer"] == UNESTABLISHED,
              f"answered {unremoted_reading!r}")
        unremoted_because = unremoted_reading["because"] if unremoted_reading else None
        check("and its reason names `host.repo`",
              "host.repo" in str(unremoted_because),
              f"said {unremoted_because!r}")
    finally:
        setattr(github_issues, "TRANSPORT", standing_transport)

    # ⛔ The aggregate, held in both directions against the shapes trackers
    # publish: a part unestablished by design beside parts that came back is
    # still a reading taken, and a reading with no part established is not one.
    def through(published: Block) -> Reading:
        class APort(tracker_port.Port):
            def __init__(self, configuration: config.Config) -> None:
                pass

            def implements(self, operation: str) -> bool:
                return True

            def invoke(
                self, operation: str, *args: object, **kwargs: object,
            ) -> tracker_port.Outcome:
                return tracker_port.Outcome(
                    operation, performed=True, detail="a stand-in for the port",
                    result=published)

        # ⚠️ Swapped and put back by name, for the transport's reason above.
        standing_port: object = tracker_port.Port
        setattr(tracker_port, "Port", APort)
        try:
            return _vocabularies({"tracker": {"kind": "a-kind"}}, {}, {})
        finally:
            setattr(tracker_port, "Port", standing_port)

    def part(answer: str, values: Value = None) -> Block:
        return {"answer": answer, "values": values, "because": f"a part {answer}"}

    designed = through({
        "statuses": part(tracker_port.VOCABULARY_READ, ["a-status"]),
        "types": part(tracker_port.VOCABULARY_READ, ["a-type"]),
        "labels": part(tracker_port.VOCABULARY_UNESTABLISHED),
    })
    check("a part unestablished by design beside parts read leaves the reading "
          "read", designed["answer"] == READ, f"answered {designed!r}")
    nothing_read = through({
        "statuses": part(tracker_port.VOCABULARY_UNESTABLISHED),
        "labels": part(tracker_port.VOCABULARY_UNESTABLISHED),
    })
    check("a reading with no part established is unestablished",
          nothing_read["answer"] == UNESTABLISHED, f"answered {nothing_read!r}")
    check("and it names each part's reason",
          nothing_read["because"].count("a part unestablished") == 2,
          f"said {nothing_read['because']!r}")
    boardless = _vocabularies({"tracker": {"kind": "github-projects"}}, {}, {})
    check("a board-addressed tracker with no board is unestablished, not read",
          boardless["answer"] == UNESTABLISHED, f"answered {boardless!r}")

    print("\nThe head marker: at the head, not moving, and removable:")
    root = _a_tree({})
    write(root, _an_example("none.yaml"))
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    check("nothing in the marker moves between runs",
          not re.search(r"\d{4}-\d{2}-\d{2}|\bv?\d+\.\d+\.\d+\b", "\n".join(HEAD)),
          f"the marker carries {HEAD!r}")
    taken = unmark(root)
    with open(path, encoding="utf-8") as handle:
        unmarked_text = handle.read()
    check("unmarking takes the marker out", taken["holds"] and not _marked(unmarked_text),
          f"left {unmarked_text.splitlines()[:2]!r}")
    check("and leaves the configuration itself loading",
          config.load_text(unmarked_text, root, check_paths=False).get("tracker.kind")
          == config.load_text(text, root, check_paths=False).get("tracker.kind"),
          "the configuration changed")
    # ⚠️ A file a person wrote carries no marker, which is the ordinary state of
    # a project configured by hand -- so unmarking one is not a failure.
    unmarked_again = unmark(root)
    check("unmarking a file that carries none changes nothing and is not a failure",
          unmarked_again["holds"] and any("carries no marker" in line
                                          for line in unmarked_again["report"]),
          f"said {unmarked_again['report']!r}")
    check("a marker quoted anywhere but the head is not read as one",
          not _marked("tracker:\n  kind: none\n# " + MARKER + ": quoted\n"),
          "a quoted marker read as this module's own")

    # --- the proposal ------------------------------------------------------
    #
    # ⛔ Every arm below is taken on planted trees under one search root, with a
    # sibling this suite composed off a shipped example -- so nothing here reads
    # a project on the machine it runs on, and nothing reaches a tracker.
    print("\nThe proposal:")
    search_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")

    def a_project(project_name: str, planted_files: dict[str, str], stated: Block | None = None) -> str:
        """A repository under the search root, tracking the files named."""
        project_dir = os.path.join(search_dir, project_name)
        os.makedirs(project_dir)
        _git(project_dir, "init", "-q")
        _git(project_dir, "remote", "add", "origin", f"https://a-host.example/an-owner/{project_name}.git")
        if stated is not None:
            planted_files = {**planted_files, config.CONFIG_PATH: _dumped(stated)}
        for file_path, file_text in planted_files.items():
            full_path = os.path.join(project_dir, file_path)
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as handle:
                handle.write(file_text)
        _git(project_dir, "add", "-A")
        return project_dir

    def a_sibling_block() -> Block:
        """What the planted sibling states: a shipped example, with the facets
        the arms below answer for themselves stated absent or left out."""
        sibling_block = _an_example("none.yaml")
        sibling_work_item = config._must_block(sibling_block["work_item"])
        for a_facet in ("priority", "classification", "grouping"):
            sibling_work_item[a_facet] = {"carrier": ABSENT, "absent_reason": "a stated reason"}
        sibling_block.pop("spec_corpus", None)
        sibling_block["deploy"] = [{"name": "a-target", "command": "a-command"}]
        return sibling_block

    my_project = a_project("mine", {"a-source.kt": "\n", "another.kt": "\n", "a-build.kts": "\n"})
    a_project("a-sibling-built-otherwise", {"a-source.py": "\n", "another.py": "\n"},
              a_sibling_block())
    a_project("the-sibling-built-alike", {"a-source.kt": "\n", "a-build.kts": "\n"},
              a_sibling_block())
    alike_name = "the-sibling-built-alike"

    with config.open_surface(config.SURFACE) as handle:
        every_key = questions(handle.read())

    def on_the_menu(decision: Decision) -> list[Value]:
        """The options one decision offers, or none where it offers no menu."""
        menu = decision.get("menu")
        return list(menu) if isinstance(menu, (list, tuple)) else []

    proposed_first = propose(my_project, search_root=search_dir)
    check("a host whose definitions cannot be opened has its checks asked, not assumed none",
          any(each["key"].startswith("host.checks") for each in proposed_first["to_ask"])
          and _at(proposed_first["proposal"], "host.checks") is None,
          f"proposed {_at(proposed_first['proposal'], 'host.checks')!r}")
    chosen_sibling = proposed_first["sibling"]
    check("the sibling whose makeup matches is preferred, whatever its name sorts as",
          chosen_sibling is not None and chosen_sibling["name"] == alike_name
          and chosen_sibling["stack"] > 0,
          f"chose {chosen_sibling!r}")
    check("and the proposal says which one it read",
          any(f"`{alike_name}`" in said_line for said_line in proposed_first["report"]),
          f"said {proposed_first['report']!r}")
    check("every proposed value says where it came from",
          bool(proposed_first["values"]) and all(
              each["source"] in (FROM_READ, FROM_SIBLING, FROM_DEFAULT)
              for each in proposed_first["values"]),
          f"sources {sorted({each['source'] for each in proposed_first['values']})!r}")
    tagged_first: dict[str, Tagged] = {
        each["key"]: each for each in proposed_first["values"]
    }
    the_slug = tagged_first.get("host.repo")
    the_model = tagged_first.get("branch_model.kind")
    check("the slug is read from this project's own remote, not the sibling's",
          the_slug is not None and the_slug["source"] == FROM_READ
          and _at(proposed_first["proposal"], "host.repo") == "an-owner/mine",
          f"proposed {the_slug!r}")
    check("and what the sibling states about how it works is proposed as the sibling's",
          the_model is not None and the_model["source"] == FROM_SIBLING
          and alike_name in the_model["because"],
          f"proposed {the_model!r}")
    check("a first setup beside one sibling asks a handful of things, not the surface",
          0 < proposed_first["decisions"] <= 15 and len(every_key) > 300,
          f"{proposed_first['decisions']} decision(s) against {len(every_key)} keys")
    check("the first output carries the plan, which names what is still short of a write",
          not proposed_first["plan"]["holds"] and bool(proposed_first["plan"]["report"])
          and not proposed_first["plan"]["written"],
          f"plan {proposed_first['plan']!r}")
    check("and what is asked is counted in decisions, the keys behind them apart",
          proposed_first["decisions"] == len(proposed_first["to_ask"])
          and proposed_first["keys_behind_them"] > proposed_first["decisions"],
          f"{proposed_first['decisions']} decision(s), {proposed_first['keys_behind_them']} key(s)")
    opened_first = {each["key"]: each for each in proposed_first["to_ask"]}
    target_decision = next((each for each in proposed_first["to_ask"] if each["key"].startswith("deploy")), None)
    check("a sibling's deploy target is offered with the question, never proposed",
          "deploy" not in proposed_first["proposal"] and target_decision is not None
          and target_decision.get("sibling") == alike_name
          and target_decision.get("sibling_states") == [{"name": "a-target", "command": "a-command"}],
          f"asked {target_decision!r}")
    check("and its keys are one decision rather than one each",
          target_decision is not None and len(target_decision.get("follows") or []) > 10,
          f"asked {target_decision!r}")

    # The option the reader would refuse is gone from the menu before it is put.
    corpus_decision = opened_first.get("spec_corpus.carrier")
    check("an option the reader would refuse given the answers is dropped from its menu",
          corpus_decision is not None and "repository" not in on_the_menu(corpus_decision)
          and "repository" in (corpus_decision.get("dropped") or {})
          and ABSENT in on_the_menu(corpus_decision),
          f"asked {corpus_decision!r}")
    check("and the reader's own words say why",
          corpus_decision is not None
          and "ref_prefix" in str((corpus_decision.get("dropped") or {}).get("repository")),
          f"said {corpus_decision!r}")
    sibling_planning = a_sibling_block()
    config._must_block(sibling_planning["work_item"])["grouping"] = _at(
        _an_example("github-issues.yaml"), "work_item.grouping")
    a_project("a-sibling-planning-in-versions", {"a-source.kt": "\n", "a-build.kts": "\n"},
              sibling_planning)
    proposed_kept = propose(my_project, search_root=search_dir, sibling="a-sibling-planning-in-versions")
    kept_corpus_decision = next(
        (each for each in proposed_kept["to_ask"] if each["key"] == "spec_corpus.carrier"), None)
    check("the same option stands where the answers carry what it reads",
          kept_corpus_decision is not None and "repository" in on_the_menu(kept_corpus_decision),
          f"asked {kept_corpus_decision!r}")
    check("and says which keys it then asks for",
          kept_corpus_decision is not None
          and "spec_corpus.files" in (kept_corpus_decision.get("then_asks") or {}).get("repository", []),
          f"asked {kept_corpus_decision!r}")

    def refused_at(the_answers: Block, refused_key: str) -> tuple[Refused | None, Decision | None, Proposal]:
        outcome = propose(my_project, the_answers, search_root=search_dir, sibling=alike_name)
        return (
            next((each for each in outcome["refused"] if each["key"] == refused_key), None),
            next((each for each in outcome["to_ask"]
                  if any(asked_keys == refused_key or asked_keys.startswith(f"{refused_key}.")
                         for asked_keys in (each["key"], *(each.get("follows") or [])))), None),
            outcome,
        )

    # The six answers a first setup gave and the write then refused, each held
    # at the question: the value is taken back out and its question put again.
    planted_tiers = config._two_suites_naming_one_verdict({
        "host": {"checks": [{"workflow": "a-workflow", "mirrors": "a-command",
                             "triggers": "pull_request -> main"}]},
    })
    a_refusal, reopened_decision, outcome = refused_at(
        {"host": {"checks": _at(planted_tiers, "host.checks")},
         "test_tiers": planted_tiers["test_tiers"]}, "test_tiers.tiers")
    check("two tiers sharing one workflow are refused before any write",
          a_refusal is not None and a_refusal["source"] == FROM_ANSWER
          and "workflow" in a_refusal["because"],
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    check("and the tiers are asked again, with the reader's reason",
          reopened_decision is not None and "refused_because" in reopened_decision
          and not outcome["plan"]["holds"],
          f"asked {reopened_decision!r}")
    one_suite = config.as_blocks(config.as_block(planted_tiers["test_tiers"]).get("tiers"))[0]
    a_refusal, reopened_decision, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "tiers": [{**one_suite, "tier": "test", "workflow": None}]}},
        "test_tiers.tiers")
    check("a tier under a project's own name is refused before any write",
          a_refusal is not None and "'test'" in a_refusal["because"] and reopened_decision is not None,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    a_unit_suite: Block = {"tier": "unit", "needs": [], "started": "automatic",
                           "selects": "a criterion the cases are chosen by"}
    a_refusal, _reopened, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "full_suite_locally": False, "tiers": [
            {**a_unit_suite, "affected": {"command": "a-planted-runner"}}]}}, "test_tiers.tiers")
    check("an affected-tests command answered for a unit suite is taken",
          a_refusal is None and not any(
              each["key"].startswith("test_tiers") for each in outcome["refused"]),
          f"refused {outcome['refused']!r}")
    a_refusal, _reopened, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "tiers": [
            {**a_unit_suite, "affected": {"command": " "}}]}}, "test_tiers.tiers")
    check("and a blank one is refused before any write",
          a_refusal is not None and "affected" in a_refusal["because"],
          f"refused {outcome['refused']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"live_guard": {"session_tools": [{"command": "a-command"}]}}, "live_guard.allowlist")
    check("a session tool with no allowlist turns the allowlist into a question",
          a_refusal is None and reopened_decision is not None and "owed_because" in reopened_decision
          and "§ 21" in reopened_decision["owed_because"],
          f"asked {reopened_decision!r}; said {outcome['report']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"spec_corpus": {"carrier": "repository", "files": ["a-glob/**"],
                         "load_bearing": ["a-glob/a-file"]}}, "work_item.grouping")
    check("a corpus read at a version, with no grouping to name one, is refused before any write",
          a_refusal is not None and "ref_prefix" in a_refusal["because"] and reopened_decision is not None,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"ordering": {"record": {"carrier": "grouping", "grouping": "work_item.grouping"}}},
        "ordering.record.grouping")
    check("an order kept in a grouping spelled as a key path is refused before any write",
          a_refusal is not None and a_refusal["value"] == "work_item.grouping"
          and reopened_decision is not None and "refused_because" in reopened_decision,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"branch_model": {"kind": "worktree", "work_in_shared_checkout": "never",
                          "parallel_trees": True, "tree_dir": "a-tree-dir",
                          "regenerable": [], "exclusive_resources": []},
         "context": {"artifacts": {"carrier": "file", "dir": "an-in-tree-dir",
                                   "committed": False}}},
        "context.artifacts.dir")
    check("an artifacts directory inside a tree-per-item project is refused before any write",
          a_refusal is not None and "inside the tree" in a_refusal["because"]
          and reopened_decision is not None and "refused_because" in reopened_decision,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")

    # A label carrier's own keys arrive with it.
    def asked_under(the_answers: Block, a_facet: str) -> set[str]:
        outcome = propose(my_project, the_answers, search_root=search_dir, sibling=alike_name)
        found_keys: set[str] = set()
        for each in outcome["to_ask"]:
            found_keys.update([each["key"], *(each.get("follows") or [])])
        return {refused_key for refused_key in found_keys if refused_key.startswith(f"work_item.{a_facet}.")}

    for a_facet, wanted_leaves in (
        ("priority", {"label_prefix", "values", "writer"}),
        ("classification", {"name", "values"}),
        ("grouping", {"label_prefix", "kind"}),
    ):
        asked_keys = asked_under({"work_item": {a_facet: {"carrier": "label"}}}, a_facet)
        check(f"a `label` carrier for the {a_facet} puts its own keys as questions",
              {f"work_item.{a_facet}.{a_leaf}" for a_leaf in wanted_leaves} <= asked_keys,
              f"asked {sorted(asked_keys)!r}")
    asked_keys = asked_under({
        "roots": {"code": {"a-root": {"path": "."}, "another-root": {"path": "another"}}},
        "work_item": {"code_root": {"carrier": "label"}},
    }, "code_root")
    check("a `label` carrier for the code root puts its own keys as questions",
          {"work_item.code_root.label_prefix", "work_item.code_root.roots.*"} <= asked_keys,
          f"asked {sorted(asked_keys)!r}")

    # The first setup, end to end: every decision answered as it is asked,
    # round by round, the answers counted as they are given.
    supplied: dict[str, Block] = {
        "host.checks": {"host": {"checks": []}},
        "deploy": {"deploy": []},
        "spec_corpus": {"spec_corpus": {"carrier": ABSENT, "absent_reason": "a stated reason"}},
        # § 54: a sibling's checker is never carried, so the fixture's tree, which
        # calls no Python, answers the decision with the opt-out.
        "type_check": {"type_check": {"carrier": ABSENT, "absent_reason": "a stated reason"}},
        # § 11: a sibling's threshold is offered and never proposed.
        "context.window": {"context": {"window": {"save_at": 1000}}},
    }
    given_answers: Block = {}
    answers_given = 0
    rounds = 0
    proposed_settled = proposed_first
    while proposed_settled["to_ask"] and rounds < 5:
        rounds += 1
        for each in proposed_settled["to_ask"]:
            answer_for = next(
                (reply for prefix, reply in supplied.items() if each["key"].startswith(prefix)),
                None)
            if answer_for is None:
                check(f"the fixture answers every decision a round opens ({each['key']})",
                      False, f"asked {each!r}")
                continue
            given_answers = config.as_block(_over(given_answers, answer_for))
            answers_given += 1
        proposed_settled = propose(
            my_project, given_answers, search_root=search_dir, sibling=alike_name)
    check("with every decision answered nothing stands and the plan holds",
          not proposed_settled["to_ask"] and proposed_settled["plan"]["holds"],
          f"open {[each['key'] for each in proposed_settled['to_ask']]!r}; "
          f"plan {proposed_settled['plan']['report']!r}; said {proposed_settled['report']!r}")
    check("which took no more answers, counted as given, than a person gives in one sitting",
          0 < answers_given <= 15 and answers_given == proposed_first["decisions"],
          f"{answers_given} answer(s) over {rounds} round(s), "
          f"{proposed_first['decisions']} decision(s) first asked")
    check("and a person's own answer is tagged as theirs",
          any(each["key"] == "deploy" and each["source"] == FROM_ANSWER
              for each in proposed_settled["values"]),
          f"tagged {[each for each in proposed_settled['values'] if each['key'] == 'deploy']!r}")
    written_out = write(my_project, proposed_settled["proposal"])
    check("the proposal handed back is written", written_out["holds"] and bool(written_out["written"]),
          f"said {written_out['report']!r}")
    proposed_after = propose(my_project, search_root=search_dir, sibling=alike_name)
    check("and a configured project is proposed its own file, with nothing left to ask",
          proposed_after["configured"] and not proposed_after["to_ask"]
          and proposed_after["plan"]["holds"] and not proposed_after["plan"]["changed"],
          f"open {[each['key'] for each in proposed_after['to_ask']]!r}; plan {proposed_after['plan']!r}")

    sibling_stating_more = a_sibling_block()
    config._must_block(sibling_stating_more["branch_model"])["teardown"] = "a-teardown"
    a_project("a-sibling-stating-more", {"a-source.kt": "\n"}, sibling_stating_more)
    beside_more = propose(my_project, search_root=search_dir, sibling="a-sibling-stating-more")
    check("a sibling's key is never laid under a block the project's own file states",
          _at(beside_more["proposal"], "branch_model.teardown") is None
          and not any(each["source"] == FROM_SIBLING for each in beside_more["values"])
          and beside_more["plan"]["holds"] and not beside_more["plan"]["changed"],
          f"proposed {[each['key'] for each in beside_more['values'] if each['source'] == FROM_SIBLING]!r}; "
          f"plan {beside_more['plan']['changed']!r}")
    check("and what the file leaves unset is named as its own, not asked again",
          not beside_more["to_ask"]
          and any(each["source"] == FROM_FILE for each in beside_more["left_unset"]),
          f"asked {[each['key'] for each in beside_more['to_ask']]!r}; "
          f"left unset {beside_more['left_unset']!r}")

    # § 11's threshold, asked of a project that decided none and of no other.
    def threshold_asked(asked_of: Proposal) -> Decision | None:
        return next((each for each in asked_of["to_ask"]
                     if each["key"] == config.WINDOW_THRESHOLD), None)

    def left_unset_in(read_from: Proposal) -> bool:
        return any(each["key"] in ("context.window", config.WINDOW_THRESHOLD)
                   for each in read_from["left_unset"])

    beside_sibling = threshold_asked(proposed_first)
    check("⛔ a sibling's window threshold is offered with the question, never proposed",
          beside_sibling is not None and beside_sibling.get("sibling") == alike_name
          and beside_sibling.get("sibling_states")
          == _at(_an_example("none.yaml"), "context.window")
          and _at(proposed_first["proposal"], "context.window") is None,
          f"asked {beside_sibling!r}")
    for how, stated_window in (("undecided", None),
                               ("declined", {"absent_reason": "a stated reason"})):
        earlier = _drop(_an_example("none.yaml"), "context.window")
        if stated_window is not None:
            _put(earlier, config.WINDOW_DECLINED, stated_window["absent_reason"])
        proposed_earlier = propose(
            a_project(f"configured-earlier-{how}", {"a-source.kt": "\n"}, earlier),
            search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        found_question = threshold_asked(proposed_earlier)
        if stated_window is None:
            check("⛔ a project configured earlier without a threshold is asked for it, with the "
                  "surface's value offered and why, and not told of it as left unset",
                  proposed_earlier["configured"] and found_question is not None
                  and found_question.get("offered") == marked_suggested[config.WINDOW_THRESHOLD]
                  and config.WINDOW_DECLINED in str(found_question.get("owed_because"))
                  and not left_unset_in(proposed_earlier),
                  f"asked {found_question!r}; left unset {proposed_earlier['left_unset']!r}")
        else:
            check("⛔ and one that declined it is neither asked nor told of it as left unset",
                  found_question is None and not left_unset_in(proposed_earlier)
                  and proposed_earlier["plan"]["holds"],
                  f"asked {found_question!r}; left unset {proposed_earlier['left_unset']!r}; "
                  f"plan {proposed_earlier['plan']['report']!r}")

    # No sibling at all: the readings and the defaults, and blocks as decisions.
    empty_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")
    lone_project = _a_tree({"a-file": "a line\n"})
    _git(lone_project, "init", "-q")
    _git(lone_project, "remote", "add", "origin", "https://a-host.example/an-owner/a-name.git")
    proposed_bare = propose(lone_project, search_root=empty_dir)
    check("with no sibling under the search root, none is read and that is said",
          proposed_bare["sibling"] is None
          and any("No configured project" in said_line for said_line in proposed_bare["report"]),
          f"said {proposed_bare['report']!r}")
    bare_threshold = threshold_asked(proposed_bare)
    check("⛔ and an unconfigured project is asked for the window threshold, with the value the "
          "surface suggests, and not told of it as left unset",
          bare_threshold is not None
          and bare_threshold.get("offered") == marked_suggested[config.WINDOW_THRESHOLD]
          and not left_unset_in(proposed_bare)
          and _at(proposed_bare["proposal"], config.WINDOW_THRESHOLD) is None,
          f"asked {bare_threshold!r}; left unset {proposed_bare['left_unset']!r}")
    check("the count is still decisions and not keys",
          proposed_bare["decisions"] * 3 < proposed_bare["keys_behind_them"] and proposed_bare["decisions"] < 60,
          f"{proposed_bare['decisions']} decision(s), {proposed_bare['keys_behind_them']} key(s)")
    import levels as levels_carrier

    def carries_agent_rows(block: Block) -> bool:
        entries = config.as_blocks(_at(block, config.LEVELS_STATED))
        rows = {config.as_text(one.get("agent")): (one.get("model"), one.get("effort"))
                for one in entries if one.get("agent") is not None}
        return rows == dict(levels_carrier.AGENT_DEFAULTS)

    stripped = _copied(proposed_bare["proposal"])
    _put(config.as_block(stripped), config.LEVELS_STATED, [{"agent": "critic", "effort": "medium"}])
    check("planted: a proposal carrying a shipped agent's level as an absence is caught",
          not carries_agent_rows(config.as_block(stripped)),
          "the agent-row check held a proposal with three rows missing and a half left out")
    import yaml

    with config.open_surface(config.surface_for(lone_project)) as handle:
        rendered_rows: Value = yaml.safe_load(render(handle.read(), proposed_bare["proposal"]))
    check("a proposal for an unconfigured project, and the file its write renders, carry each "
          "shipped agent's § 57 row with both halves written",
          carries_agent_rows(proposed_bare["proposal"])
          and carries_agent_rows(config.as_block(rendered_rows))
          and all(each["source"] == FROM_DEFAULT for each in proposed_bare["defaults"]
                  if each["key"].startswith(config.LEVELS_STATED)),
          f"proposed {_at(proposed_bare['proposal'], config.LEVELS_STATED)!r}")
    defaulted_keys = {each["key"] for each in proposed_bare["defaults"]}
    check("a key the surface marks a default for is proposed once, in the defaults",
          {"merge.mode", "orchestration.item", "day_log.round_to"} <= defaulted_keys
          and all(each["source"] == FROM_DEFAULT for each in proposed_bare["defaults"]),
          f"defaults {sorted(defaulted_keys)!r}")
    check("and is not asked",
          not any(each["key"] in defaulted_keys or set(each.get("follows") or []) & defaulted_keys
                  for each in proposed_bare["to_ask"]),
          f"asked {[each['key'] for each in proposed_bare['to_ask'] if each['key'] in defaulted_keys]!r}")
    proposed_narrowed = propose(lone_project, {
        "deploy": [],
        "test_tiers": {"carrier": ABSENT, "absent_reason": "a stated reason"},
    }, search_root=empty_dir)
    check("a block answered `[]` or `none` takes every key under it out of the count",
          proposed_narrowed["decisions"] == proposed_bare["decisions"] - 2
          and not any(each["key"].startswith(("deploy", "test_tiers"))
                      for each in proposed_narrowed["to_ask"]),
          f"{proposed_bare['decisions']} then {proposed_narrowed['decisions']}: "
          f"{[each['key'] for each in proposed_narrowed['to_ask']][:8]!r}")
    # § 11, issue 850: a new project with no sibling is offered the default
    # store in the clone, never a directory the system empties on a reboot.
    # The lone project is a repository, as one adopting the toolkit is: the default
    # store resolves only under a clone's common git directory.
    proposed_store = propose(lone_project, {"context": {"artifacts": {"carrier": "file"}}},
                             search_root=empty_dir)
    store_block = config.as_block(config.as_block(
        proposed_store["proposal"].get("context")).get("artifacts"))
    temp_roots = {os.path.realpath(tempfile.gettempdir()), tempfile.gettempdir().rstrip(os.sep)}
    store_said = json.dumps(store_block)
    check("a `file` store answered with no sibling is proposed with no directory, and nothing "
          "under the system temporary folder",
          "dir" not in store_block and "TMPDIR" not in store_said
          and not any(root in store_said for root in temp_roots),
          f"proposed {store_block!r}")
    check("and the reader refuses nothing for the store's directory",
          not any(str(each.get("key", "")).startswith("context.artifacts")
                  for each in proposed_store["refused"]),
          f"refused {proposed_store['refused']!r}")
    # The question itself: optional, owed nothing, offering no value and no menu,
    # and naming no temporary path -- an offer there would be the defect this
    # item removes, whatever the proposal block says.
    dir_question = next((each for each in proposed_store["to_ask"]
                         if each["key"] == config.ARTIFACTS_DIR), None)
    question_said = json.dumps(dir_question, default=str)
    check("⛔ and the directory's question offers nothing, owes nothing and names no "
          "temporary path",
          dir_question is not None and not dir_question.get("required")
          and dir_question.get("offered") is None and dir_question.get("menu") is None
          and not dir_question.get("owed_because")
          and "TMPDIR" not in question_said
          and not any(root in question_said for root in temp_roots)
          and "common git directory" in str(dir_question.get("question")),
          f"asked {dir_question!r}")
    # Its red side: a project in no repository has no default store, so the
    # directory is owed, with the reader's own refusal as the reason.
    loose_store = propose(_a_tree({"a-file": "a line\n"}),
                          {"context": {"artifacts": {"carrier": "file"}}},
                          search_root=empty_dir)
    loose_question = next((each for each in loose_store["to_ask"]
                           if each["key"] == config.ARTIFACTS_DIR), None)
    check("a `file` store in a project outside any repository owes its directory",
          loose_question is not None
          and config.ARTIFACTS_DIR in str(loose_question.get("owed_because")),
          f"asked {loose_question!r}")
    # § 54. A tree whose configuration calls Python is proposed the checker and
    # the done check reading it; a tree calling none is proposed neither.
    check("a tree whose configuration calls no Python is proposed no type check",
          config.TYPE_CHECK_KEY not in proposed_bare["proposal"],
          f"proposed {proposed_bare['proposal'].get(config.TYPE_CHECK_KEY)!r}")
    states_none: Block = {"targets": config.PERFORMANCE_NONE}

    def carries_performance(outcome: Block) -> bool:
        return any(isinstance(one, dict) and one.get("check") == config.PERFORMANCE_DONE
                   for one in config.as_list(outcome.get("done")))

    measuring_tree = _a_tree({
        "package.json": '{"scripts": {"bench:start": "a-runner start", "build": "a-builder"}}\n',
        "Makefile": "PERF := 1\nperf-check: build\n\ttrue\nperform:\n\ttrue\n"})
    _git(measuring_tree, "init", "-q")
    unmeasured = propose(measuring_tree, search_root=empty_dir)
    said_of_it = " ".join(line for line in unmeasured["report"] if "performance target" in line)
    check("⛔ a script that measures is shown with the question, and no target is proposed",
          unmeasured["proposal"].get(config.PERFORMANCE_KEY) == states_none
          and not carries_performance(unmeasured["proposal"])
          and "`bench:start`" in said_of_it and "`perf-check`" in said_of_it
          and "`build`" not in said_of_it and "`perform`" not in said_of_it
          and "`PERF`" not in said_of_it, f"said {said_of_it!r}")
    check("and it is no decision the write waits on",
          not any(each["key"].startswith(config.PERFORMANCE_KEY) for each in unmeasured["to_ask"]),
          f"asked {unmeasured['to_ask']!r}")
    a_target: Block = {"name": "start-up time", "command": "make perf-check", "figure": "ms",
                       "max": 200}
    held_to_one = propose(my_project, {config.PERFORMANCE_KEY: {"targets": [a_target]}},
                          search_root=search_dir, sibling=alike_name)
    listed = [config.as_block(one).get("check")
              for one in config.as_list(held_to_one["proposal"].get("done"))]
    done_order = [config.as_text(config.as_block(one).get("check")) for one in _with_performance_done(
        [{"check": "gate_green"}, {"check": "merged"}], True)]
    check("a stated target brings the done check that reads it, before the merge",
          config.PERFORMANCE_DONE in listed and done_order == ["gate_green", "performance", "merged"],
          f"done {listed!r}, placed {done_order!r}")
    check("⛔ a sibling's targets and the check reading them are never carried over",
          _with_performance_done(held_to_one["proposal"].get("done"), False)
          == [one for one in config.as_list(held_to_one["proposal"].get("done"))
              if config.as_block(one).get("check") != config.PERFORMANCE_DONE]
          and config.PERFORMANCE_KEY in NOT_CARRIED
          and proposed_first["proposal"].get(config.PERFORMANCE_KEY) == states_none
          and not carries_performance(proposed_first["proposal"]),
          f"proposed {proposed_first['proposal'].get(config.PERFORMANCE_KEY)!r}")
    no_list: Block = {"files": config.PRODUCT_DOCUMENTS_NONE}
    described_tree = _a_tree({"README.md": "What it does.\n", "docs/use.md": "How to use it.\n",
                              "src/notes.md": "x\n"})
    _git(described_tree, "init", "-q")
    described = propose(described_tree, search_root=empty_dir)
    suggested = " ".join(line for line in described["report"] if "describes the product" in line)
    check("⛔ a README and a documentation folder are shown as a suggestion, and no list is written",
          described["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == no_list
          and "`README.md`" in suggested and "`docs/**/*.md`" in suggested
          and "src" not in suggested, f"said {suggested!r}")
    check("and the list is no decision the write waits on",
          not any(each["key"].startswith(config.PRODUCT_DOCUMENTS_KEY) for each in described["to_ask"]),
          f"asked {described['to_ask']!r}")
    agreed: Block = {"files": ["README.md"]}
    check("a list the person agreed to is written as given",
          propose(described_tree, {config.PRODUCT_DOCUMENTS_KEY: agreed},
                  search_root=empty_dir)["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == agreed)
    listing_sibling = os.path.join(search_dir, alike_name, ".claude", "mjolnir.yaml")
    with open(listing_sibling, encoding="utf-8") as handle:
        sibling_text = handle.read()
    with open(listing_sibling, "w", encoding="utf-8") as handle:
        handle.write(re.sub(r"(?m)^product_documents:\n(?:  .*\n)*", "", sibling_text)
                     + "\nproduct_documents:\n  files: [\"handbook/*.md\"]\n")
    beside = propose(my_project, search_root=search_dir, sibling=alike_name)
    with open(listing_sibling, "w", encoding="utf-8") as handle:
        handle.write(sibling_text)
    check("⛔ a sibling's list is never carried over",
          beside["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == no_list,
          f"proposed {beside['proposal'].get(config.PRODUCT_DOCUMENTS_KEY)!r}")
    print("The full test suite a release rests on is proposed, or asked for (§ 56):")
    a_release: Block = {"carrier": "list", "publishes_packages": False,
                        "changelog_ci_owned": False,
                        "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
    no_tier: Block = {"carrier": ABSENT, "absent_reason": "a stated reason"}
    cutting = _a_tree({"CHANGELOG.md": "# Changelog\n"})
    _git(cutting, "init", "-q")

    def suite_of(answers: Block) -> tuple[Value, list[Decision], str]:
        outcome = propose(cutting, answers, search_root=empty_dir)
        return (_at(outcome["proposal"], config.FULL_SUITE),
                [one for one in outcome["to_ask"] if one["key"].startswith(config.AT_RELEASE)],
                " ".join(line for line in outcome["report"] if config.FULL_SUITE in line))

    ran_here: Block = {"release": a_release, "test_tiers": no_tier, "checks_local": [
        {"command": "a-runner test", "proves": "one"}, {"command": "a-linter", "proves": "two"}]}
    suite, asked_of_it, said_so = suite_of(ran_here)
    check("a local command that runs tests is proposed, and one that does not is named",
          suite == [{"command": "a-runner test"}] and not asked_of_it
          and "`a-linter`" in said_so and "`a-runner test`" not in said_so,
          f"proposed {suite!r}, asked {asked_of_it!r}, said {said_so!r}")
    of_a_host: Block = {"test_tiers": {"carrier": "list", "tiers": [
        {"tier": "integration", "workflow": "Slow", "needs": ["dependency"]},
        {"tier": "acceptance"}]},
        "host": {"checks": [{"workflow": "Slow", "mirrors": "a-slow-runner"},
                            {"workflow": "UnitTests", "mirrors": "a-runner"},
                            {"workflow": "Lint", "mirrors": "a-linter"}]},
        "checks_local": [{"command": "a-runner"}, {"command": "a-slow-runner"},
                         {"command": "an-e2e-runner"}]}
    check("⛔ each suite is listed once, by its tier, its workflow or its command, and a person's "
          "tier by none",
          proposed_full_suite(of_a_host) == ([{"tier": "integration"}, {"workflow": "UnitTests"},
                                              {"command": "an-e2e-runner"}], ["`Lint`"]),
          f"proposed {proposed_full_suite(of_a_host)!r}")
    unmirrored: Block = {"host": {"checks": [
        {"workflow": "Unit tests"}, {"workflow": "Browser tests"}, {"workflow": "Lint"},
        {"workflow": "Build", "jobs": [{"job": "one", "mirrors": "a-runner test"}]}]}}
    check("⛔ each workflow that mirrors nothing is listed or named, and one read by its jobs too",
          proposed_full_suite(unmirrored) == (
              [{"workflow": "Unit tests"}, {"workflow": "Browser tests"}, {"workflow": "Build"}],
              ["`Lint`"]), f"proposed {proposed_full_suite(unmirrored)!r}")
    suite, asked_of_it, _said = suite_of({"release": a_release, "test_tiers": no_tier})
    both_ways = " ".join(config.as_text(one.get("owed_because")) for one in asked_of_it)
    check("⛔ with nothing that runs tests it is asked, with both ways to answer",
          suite is None and len(asked_of_it) >= 1
          and config.FULL_SUITE in both_ways and config.NO_TESTS in both_ways,
          f"proposed {suite!r}, asked {asked_of_it!r}")
    suite, asked_of_it, _said = suite_of({"release": a_release, "test_tiers": {
        **no_tier, "at_release": {"no_tests": "a planted reason"}}})
    check("and the stated absence of tests settles it",
          suite is None and not asked_of_it, f"proposed {suite!r}, asked {asked_of_it!r}")
    suite, asked_of_it, _said = suite_of({**ran_here, "release": {
        "carrier": ABSENT, "absent_reason": "a stated reason"}})
    check("a project that cuts no release is proposed no suite and asked for none",
          suite is None and not asked_of_it, f"proposed {suite!r}, asked {asked_of_it!r}")
    calling: Block = {
        "checks_local": [{"command": "python3 scripts/check.py", "proves": "a planted verdict"}],
    }
    typed_project = _a_tree({"scripts/check.py": "print('a check')\n"})
    _git(typed_project, "init", "-q")
    _git(typed_project, "remote", "add", "origin", "https://a-host.example/an-owner/a-name.git")
    proposed_typed = propose(typed_project, calling, search_root=empty_dir)
    typed_facet = config.as_block(proposed_typed["proposal"].get(config.TYPE_CHECK_KEY))
    typed_entries = [config.as_block(one) for one in config.as_list(typed_facet.get("checkers"))]
    check("a tree whose configuration calls Python is proposed a strict checker over its scripts",
          typed_facet.get("carrier") == config.TYPE_CHECK_CHECKER
          and [(one.get("language"), one.get("command"), one.get("paths")) for one in typed_entries]
          == [("python", f"{DEFAULT_CHECKER} scripts/check.py", ["scripts/check.py"])],
          f"proposed {typed_facet!r}")
    check("and the done check that reads it, with where the entry came from",
          any(isinstance(one, dict) and one.get("check") == config.TYPE_CHECK_DONE
              for one in config.as_list(proposed_typed["proposal"].get("done")))
          and any(one["key"].startswith(config.TYPE_CHECK_KEY) and one["source"] == FROM_READ
                  for one in proposed_typed["values"]),
          f"done {proposed_typed['proposal'].get('done')!r}")
    moved_facet, _moved_because = proposed_type_check(typed_project, [
        "cd tools && python3 gate.py", "python3 /opt/elsewhere/x.py", "python3 ../outside.py",
        # A `~` word is a home path, outside the code root, and so is a `cd` into one.
        "python3 " + os.path.join("~", "elsewhere", "x.py"),
        "cd " + os.path.join("~", "elsewhere") + " && python3 y.py",
    ])
    moved_paths = config.as_list(config.as_block(
        config.as_list(moved_facet.get("checkers"))[0]).get("paths"))
    check("a script is placed relative to the code root, and one outside it is not proposed",
          moved_paths == ["tools/gate.py"], f"proposed {moved_paths!r}")
    mypy_project = _a_tree({"scripts/check.py": "print('a check')\n",
                            "pyproject.toml": "[tool.mypy]\nstrict = true\n"})
    _git(mypy_project, "init", "-q")
    proposed_mypy = propose(mypy_project, calling, search_root=empty_dir)
    mypy_entries = config.as_list(config.as_block(
        proposed_mypy["proposal"].get(config.TYPE_CHECK_KEY)).get("checkers"))
    check("a tree configuring mypy is proposed mypy reading its own configuration",
          [config.as_block(one).get("command") for one in mypy_entries]
          == ["mypy scripts/check.py"],
          f"proposed {mypy_entries!r}")
    opted_out = propose(typed_project, {
        **calling,
        config.TYPE_CHECK_KEY: {"carrier": ABSENT, "absent_reason": "a stated reason"},
    }, search_root=empty_dir)
    check("an opt-out the person answers is kept, and no done check is added over it",
          config.as_block(opted_out["proposal"].get(config.TYPE_CHECK_KEY)).get("carrier") == ABSENT
          and not any(isinstance(one, dict) and one.get("check") == config.TYPE_CHECK_DONE
                      for one in config.as_list(opted_out["proposal"].get("done"))),
          f"proposed {opted_out['proposal'].get(config.TYPE_CHECK_KEY)!r}")
    proposed_missing = propose(my_project, search_root=search_dir, sibling="a-sibling-that-is-not-there")
    check("a named sibling that is not there is reported, never swapped for the best match",
          proposed_missing["sibling"] is None
          and any("a-sibling-that-is-not-there" in said_line for said_line in proposed_missing["report"]),
          f"chose {proposed_missing['sibling']!r}; said {proposed_missing['report']!r}")

    # Every key of the surface is accounted for on the way out.
    with config.open_surface(config.SURFACE) as handle:
        the_surface = handle.read()
    the_facts = config.surface_facts(the_surface)

    def unaccounted(proposed: Proposal) -> list[str]:
        """The keys a proposal neither states, asks, rules out nor names."""
        asked_there = {
            found_key for each in proposed["to_ask"]
            for found_key in (each["key"], *(each.get("follows") or []))
        }
        named_there = [each["key"] for each in proposed["left_unset"]]
        return [
            absolute(each["key"]) for each in every_key
            if _at(proposed["proposal"], absolute(each["key"])) is None
            and absolute(each["key"]) not in asked_there
            and not _decided(the_surface, the_facts, proposed["proposal"], each["key"])
            and not any(absolute(each["key"]) == named
                        or absolute(each["key"]).startswith(f"{named}.")
                        for named in named_there)
        ]

    for said_of, proposed_one in (
        ("with no sibling", proposed_bare), ("beside a sibling", proposed_first),
    ):
        lost_keys = unaccounted(proposed_one)
        check(f"{said_of}, every key is stated, asked, ruled out or named as left unset",
              not lost_keys, f"unaccounted {lost_keys[:8]!r}")
    check("and an optional key directly under a defaulted block is among those named",
          any(each["key"] == "day_log.streams" for each in proposed_bare["left_unset"]),
          f"named {[each['key'] for each in proposed_bare['left_unset']][:12]!r}")

    # A sibling that cannot be read is no candidate, and one built alike on
    # another host outranks one built otherwise on this one.
    ranked_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")

    def planted_at(file_path: str, data: bytes) -> None:
        full_path = os.path.join(ranked_dir, file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as handle:
            handle.write(data)

    planted_at("ranked/a.kt", b"")
    planted_at("ranked/b.kt", b"")
    planted_at("built-alike/a.kt", b"")
    planted_at("built-alike/b.kt", b"")
    planted_at(f"built-alike/{config.CONFIG_PATH}",
               b"host:\n  kind: another-host\n  repo: another-owner/built-alike\n")
    planted_at("a-neighbour/a.kt", b"")
    planted_at("a-neighbour/c.py", b"")
    planted_at(f"a-neighbour/{config.CONFIG_PATH}",
               b"host:\n  kind: a-host\n  repo: an-owner/a-neighbour\n")
    planted_at(f"not-text/{config.CONFIG_PATH}", bytes([255, 254, 0]))
    crashed_on: Exception | None = None
    in_order: list[tuple[Sibling, Block]] = []
    said_of_them: list[str] = []
    try:
        in_order, said_of_them = sibling_candidates(
            os.path.join(ranked_dir, "ranked"), ranked_dir,
            {"host.kind": "a-host", "host.repo": "an-owner/ranked"})
    except Exception as error:  # the defect this holds: a traceback
        crashed_on = error
    check("a sibling whose configuration is not text is reported and is no candidate",
          crashed_on is None and any(line.startswith("not-text:") for line in said_of_them)
          and all(pair[0]["name"] != "not-text" for pair in in_order),
          f"raised {crashed_on!r}; said {said_of_them!r}")
    check("makeup is compared before host: a sibling built alike elsewhere outranks a neighbour",
          [pair[0]["name"] for pair in in_order] == ["built-alike", "a-neighbour"]
          and in_order[1][0]["host"] and not in_order[0][0]["host"],
          f"ranked {[(pair[0]['name'], pair[0]['stack'], pair[0]['host']) for pair in in_order]!r}")

    # The verb, as a command line takes it.
    answers_out = os.path.join(tempfile.mkdtemp(prefix="mjolnir-setup-"), "answers.yaml")
    printed_out = io.StringIO()
    with contextlib.redirect_stdout(printed_out):
        exit_status = main(["propose", "--skills-root", lone_project, "--search-root", empty_dir,
                       "--out", answers_out])
    check("`propose` exits with the status reserved for questions standing",
          exit_status == UNANSWERED, f"exited {exit_status}")
    with open(answers_out, encoding="utf-8") as handle:
        handed_over = _loaded(handle.read())
    shown: object = json.loads(printed_out.getvalue())
    check("and `--out` carries the proposal as an answers file",
          isinstance(handed_over, dict)
          and handed_over == config.as_block(config.as_value(shown)).get("proposal"),
          f"wrote {handed_over!r}")

    print("\nThe preparation:")
    # A project written by this step: labels on three facets, a private file and
    # an in-tree `tree_dir` nothing ignores yet, and a governed document with a
    # fence left open. The tracker is a fake holding one of the labels.
    prep_answers = _an_example("github-issues.yaml")
    config.as_block(prep_answers["work_item"])["classification"] = {
        "carrier": "label", "name": "area", "values": ["core", "infra"]}
    prep_answers["private"] = {"carrier": "file", "source": ".claude/mjolnir.private.yaml",
                               "keys": ["ordering.record.dir"]}
    config.as_block(config.as_block(prep_answers["ordering"])["record"])["dir"] = None
    config.as_block(prep_answers["host"])["checks"] = []
    config.as_block(prep_answers["test_tiers"])["at_release"] = {"no_tests": "a planted reason"}
    config.as_block(prep_answers["documents"]).update({
        "files": ["*.md"], "entry_points": ["README.md"],
        "graph": [{"document": "README.md", "may_name": [], "derived_from": []}]})
    # ⚠️ No budget: the planted tree has no base to read a budget against, and the red this
    # arm asserts is the open fence alone.
    config.as_block(prep_answers["documents"]).pop("budget", None)

    def a_project_to_prepare(tracked_private: bool = False) -> str:
        planted_root = _a_tree({
            config.CONFIG_PATH: _dumped(prep_answers),
            ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
            "README.md": "# A project\n\n```\nnever closed\n",
        })
        subprocess.run(["git", "init", "-q", planted_root], check=True)
        subprocess.run(["git", "-C", planted_root, "add", "README.md", config.CONFIG_PATH]
                       + ([".claude/mjolnir.private.yaml"] if tracked_private else []),
                       check=True)
        return planted_root

    labels_held: set[str] = {"type:bug"}
    labels_created: list[str] = []

    def held_labels() -> Block:
        held_values: list[Value] = [one for one in sorted(labels_held)]
        return {"labels": {"answer": READ, "values": held_values, "because": "planted"}}

    def a_label_created(name: str) -> Block:
        labels_created.append(name)
        labels_held.add(name)
        return {"label": name, "created": True}

    a_tracker = tracker_port.Adapter(
        {READ_VOCABULARY: held_labels, CREATE_LABEL: a_label_created})
    to_prepare = a_project_to_prepare()
    ignore_path = os.path.join(to_prepare, IGNORE_FILE)
    planned = prepare(to_prepare, dry_run=True, adapter=a_tracker)
    planned_labels = [one["target"] for one in planned["changes"] if one["kind"] == LABEL_CHANGE]
    planned_ignores = [one["target"] for one in planned["changes"] if one["kind"] == IGNORE_CHANGE]
    check("every label the configuration names and the tracker lacks is planned, once",
          planned_labels == ["type:feature", "type:chore", "priority:top", "core", "infra"],
          f"planned {planned_labels!r}")
    check("the private file and the in-tree tree_dir are planned as ignore entries",
          planned_ignores == ["/.claude/mjolnir.private.yaml", "/.claude/worktrees/items/"],
          f"planned {planned_ignores!r}")
    check("a dry run changes nothing: no label created, no ignore file written",
          not labels_created and not planned["outcomes"] and not os.path.exists(ignore_path),
          f"created {labels_created!r}; outcomes {planned['outcomes']!r}")
    check("a red governed document is reported with its cause and a proposed fix",
          [(one["facet"], one["check"]) for one in planned["red"]]
          == [("documents", "no document leaves a fence open")]
          and planned["red"][0]["cause"].startswith("README.md:3:")
          and bool(planned["red"][0]["remedy"]),
          f"red {planned['red']!r}")
    def ignore_file_text() -> str:
        """The ignore file as the run left it, empty where no run wrote one."""
        if not os.path.exists(ignore_path):
            return ""
        with open(ignore_path, encoding="utf-8") as handle:
            return handle.read()

    prepared_once = prepare(to_prepare, adapter=a_tracker, shown=planned["changes"])
    ignore_text = ignore_file_text()
    check("applied, every missing label is created on the tracker",
          labels_created == planned_labels, f"created {labels_created!r}")
    check("and every ignore entry is added to the ignore file",
          ignore_text == "/.claude/mjolnir.private.yaml\n/.claude/worktrees/items/\n",
          f"wrote {ignore_text!r}")
    check("and every change answers for itself as done",
          len(prepared_once["outcomes"]) == len(planned["changes"])
          and all(one["done"] for one in prepared_once["outcomes"]),
          f"outcomes {prepared_once['outcomes']!r}")
    prepared_twice = prepare(to_prepare, adapter=a_tracker)
    ignore_again = ignore_file_text()
    check("a second run is a no-op: nothing planned, nothing done, the ignore file unchanged",
          not prepared_twice["changes"] and not prepared_twice["outcomes"]
          and ignore_again == ignore_text and labels_created == planned_labels,
          f"planned {prepared_twice['changes']!r}")

    # A tracker that cannot create a label, and one whose labels could not be read.
    def unread_labels() -> Block:
        return {"labels": {"answer": UNESTABLISHED, "values": None,
                           "because": "a planted reason"}}

    def one_label_held() -> Block:
        return {"labels": {"answer": READ, "values": ["type:bug"], "because": "planted"}}

    no_create = prepare(a_project_to_prepare(), dry_run=True, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: one_label_held}))
    check("a tracker with no create_label plans no label, reports why, and leaves nothing to do",
          not [one for one in no_create["changes"] if one["kind"] == LABEL_CHANGE]
          and any(CREATE_LABEL in line for line in no_create["report"])
          and not any(one["what"].startswith("the labels") for one in no_create["left"]),
          f"reported {no_create['report']!r}; left {no_create['left']!r}")
    unread_set = prepare(a_project_to_prepare(), adapter=tracker_port.Adapter(
        {READ_VOCABULARY: unread_labels, CREATE_LABEL: a_label_created}))
    check("a label set that could not be read creates no label, and says what was unread",
          not [one for one in unread_set["outcomes"] if one["kind"] == LABEL_CHANGE]
          and any("a planted reason" in one["because"] for one in unread_set["left"]),
          f"left {unread_set['left']!r}")
    tracked_project = a_project_to_prepare(tracked_private=True)
    tracked_already = prepare(tracked_project, adapter=a_tracker, shown=prepare(
        tracked_project, dry_run=True, adapter=a_tracker)["changes"])
    tracked_again = prepare(tracked_project, dry_run=True, adapter=a_tracker)
    check("a private file already tracked is ignored and its untracking left to a person",
          "/.claude/mjolnir.private.yaml" in [one["target"] for one in tracked_already["changes"]]
          and any(one["what"].startswith("untracking") for one in tracked_already["left"]),
          f"left {tracked_already['left']!r}")
    check("and it is said again on the next run, its ignore entry untracking nothing",
          any(one["what"].startswith("untracking") for one in tracked_again["left"]),
          f"left {tracked_again['left']!r}")

    # A label the tracker holds under another case is neither planned nor read as there.
    def held_in_another_case() -> Block:
        return {"labels": {"answer": READ, "values": ["TYPE:BUG", "type:feature"],
                           "because": "planted"}}

    cased = prepare(a_project_to_prepare(), dry_run=True, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: held_in_another_case, CREATE_LABEL: a_label_created}))
    check("a label held only under another case is left to a person, and never planned",
          "type:bug" not in [one["target"] for one in cased["changes"]]
          and any("`TYPE:BUG`" in one["because"] for one in cased["left"]),
          f"planned {[one['target'] for one in cased['changes']]!r}; left {cased['left']!r}")

    # A path carrying the characters an ignore pattern reads, written so it holds.
    bracketed_answers = copy.deepcopy(prep_answers)
    config.as_block(bracketed_answers["private"])["source"] = ".claude/private[1].yaml"
    bracketed = _a_tree({
        config.CONFIG_PATH: _dumped(bracketed_answers),
        ".claude/private[1].yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
    })
    subprocess.run(["git", "init", "-q", bracketed], check=True)
    bracketed_once = prepare(bracketed, adapter=a_tracker, shown=prepare(
        bracketed, dry_run=True, adapter=a_tracker)["changes"])
    bracketed_twice = prepare(bracketed, dry_run=True, adapter=a_tracker)
    check("a path carrying a pattern character is escaped, so its entry holds on the next run",
          "/.claude/private\\[1\\].yaml" in [one["target"] for one in bracketed_once["changes"]]
          and not bracketed_twice["changes"],
          f"planned {[one['target'] for one in bracketed_once['changes']]!r}, then "
          f"{[one['target'] for one in bracketed_twice['changes']]!r}")

    # A code root that is a repository of its own: the private file stays the
    # skills root's, and its entry goes into that repository's ignore file.
    nested_answers = copy.deepcopy(prep_answers)
    config.as_block(nested_answers["roots"])["code"] = "app"
    nested_project = _a_tree({
        config.CONFIG_PATH: _dumped(nested_answers),
        ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
        "app/README.md": "# The code\n",
    })
    subprocess.run(["git", "init", "-q", nested_project], check=True)
    subprocess.run(["git", "init", "-q", os.path.join(nested_project, "app")], check=True)
    nested_plan = prepare(nested_project, dry_run=True, adapter=a_tracker)
    nested_ignores = {(one["target"], os.path.dirname(one["where"]))
                      for one in nested_plan["changes"] if one["kind"] == IGNORE_CHANGE}
    check("with the code root its own repository, each entry goes to the repository it is in",
          ("/.claude/mjolnir.private.yaml", os.path.realpath(nested_project)) in nested_ignores
          and ("/.claude/worktrees/items/", os.path.realpath(os.path.join(nested_project, "app")))
          in nested_ignores,
          f"planned {sorted(nested_ignores)!r}")

    # Several code roots: each root's tree_dir and host.checks, and no traceback.
    several_answers = _an_example("trello.yaml")
    several_files: dict[str, str] = {}
    for root_name, root_block in config.as_block(
            config.as_block(several_answers["roots"])["code"]).items():
        config.as_block(root_block)["path"] = root_name
        several_files[f"{root_name}/README.md"] = "x\n"
        for command_root in config.as_block(
                config.as_block(root_block).get("command_roots") or {}).values():
            config.as_block(command_root)["path"] = "pkg"
            several_files[f"{root_name}/pkg/README.md"] = "x\n"
    several_files[config.CONFIG_PATH] = _dumped(several_answers)
    several = _a_tree(several_files)
    subprocess.run(["git", "init", "-q", several], check=True)
    several_raised: Exception | None = None
    several_plan: Preparation | None = None
    try:
        several_plan = prepare(several, dry_run=True, adapter=tracker_port.Adapter({}))
    except Exception as error:  # the defect this holds: a project-level read refused
        several_raised = error
    # ⚠️ The example's `app` root cuts trees and its `site` root works in place,
    # so one entry is planned, and it is the `app` root's.
    check("a project with several code roots is prepared: each root's tree_dir, each host.checks",
          several_raised is None and several_plan is not None
          and [(one["target"], one["key"]) for one in several_plan["changes"]]
          == [("/app/.claude/worktrees/items/", "branch_model.tree_dir")]
          and not any("could not be checked" in line for line in several_plan["report"]),
          f"raised {several_raised!r}; "
          f"reported {several_plan['report'] if several_plan else None!r}")

    # A path naming a variable this shell does not set.
    unset_answers = copy.deepcopy(prep_answers)
    config.as_block(config.as_block(unset_answers["context"])["artifacts"])["dir"] = \
        "$A_VARIABLE_NOBODY_SETS/artifacts"
    unset_project = _a_tree({
        config.CONFIG_PATH: _dumped(unset_answers),
        ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
    })
    subprocess.run(["git", "init", "-q", unset_project], check=True)
    unset_plan = prepare(unset_project, dry_run=True, adapter=a_tracker)
    check("a path naming an unset variable is reported, and never read as a path in the tree",
          not any("A_VARIABLE_NOBODY_SETS" in one["target"] for one in unset_plan["changes"])
          and any("$A_VARIABLE_NOBODY_SETS" in line for line in unset_plan["report"]),
          f"planned {[one['target'] for one in unset_plan['changes']]!r}")

    # What is applied is what was shown.
    moved_project = a_project_to_prepare()
    moved_shown = prepare(moved_project, dry_run=True, adapter=a_tracker)["changes"]
    moved_labels: set[str] = set()

    def labels_since_moved() -> Block:
        moved_values: list[Value] = [one for one in sorted(moved_labels)]
        return {"labels": {"answer": READ, "values": moved_values, "because": "planted"}}

    created_before_moved = list(labels_created)
    moved_apply = prepare(moved_project, shown=moved_shown, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: labels_since_moved, CREATE_LABEL: a_label_created}))
    check("a plan that moved since it was confirmed applies nothing and names the difference",
          bool(moved_apply["unconfirmed"]) and not moved_apply["outcomes"]
          and labels_created == created_before_moved
          and not os.path.exists(os.path.join(moved_project, IGNORE_FILE)),
          f"unconfirmed {moved_apply['unconfirmed']!r}; outcomes {moved_apply['outcomes']!r}")
    confirmed_apply = prepare(moved_project, shown=moved_shown, adapter=a_tracker)
    unconfirmed_apply = prepare(a_project_to_prepare(), adapter=a_tracker)
    check("an apply handed no confirmed plan makes no change",
          not unconfirmed_apply["outcomes"] and bool(unconfirmed_apply["unconfirmed"]),
          f"outcomes {unconfirmed_apply['outcomes']!r}")
    check("and the plan that was confirmed is applied",
          not confirmed_apply["unconfirmed"] and len(confirmed_apply["outcomes"])
          == len(moved_shown) and all(one["done"] for one in confirmed_apply["outcomes"]),
          f"outcomes {confirmed_apply['outcomes']!r}")
    cli_refused: object = None
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            main(["prepare", "--skills-root", moved_project])
        except SystemExit as stopped:
            cli_refused = stopped.code
    check("`prepare` with neither --dry-run nor --plan applies nothing and is refused",
          cli_refused == 2, f"exited {cli_refused!r}")

    # The label sources the planted project does not carry, read off a stub that
    # answers the reader's getter: § 4.7's roots, § 4.8's `default_map`, a route
    # and a `label_absent` gate, and a prefix under a carrier that is no label.
    label_stub = _Provisional({
        "work_item": {
            "code_root": {"carrier": "label", "label_prefix": "R:",
                          "roots": {"app": "app", "site": "site"}},
            "estimate": {"carrier": "field", "label_prefix": "E:", "values": [1, 2]},
        },
        config.ROUTES_KEY: [{"label": "design", "carrier": "a-carrier"}],
        "readiness": [{"check": "label_absent", "label": "blocked"}],
    })
    label_stub.groupings = {"release": {"carrier": "label", "label_prefix": "G:",
                                        "default_map": {"top": "next", "low": "later"}}}
    named_by_stub = [label for label, _key in labels_named(label_stub)]
    check("a code root's, a grouping's, a route's and a gate's labels are named; a field's are not",
          named_by_stub == ["R:app", "R:site", "G:next", "G:later", "design", "blocked"],
          f"named {named_by_stub!r}")

    import check_host_checks
    import documents
    unfixed = [f"documents: {name}" for name, _kind, _check in documents.CHECKS
               if name not in PROPOSED_FIX["documents"]] + [
        f"host.checks: {name}" for name, _check in check_host_checks.CHECKS
        if name not in PROPOSED_FIX["host.checks"]]
    check("every facet check that reads a tree has a proposed fix", not unfixed,
          f"no fix for {unfixed!r}")
    remedy_key_set: set[str] = set()
    for remedies in PROPOSED_FIX.values():
        for remedy in remedies.values():
            for named_match in re.finditer(r"`([a-z_]+(?:\.[a-z_]+)+)`", remedy):
                remedy_key_set.add(named_match.group(1))
    remedy_keys = sorted(remedy_key_set)
    # A list's own key is declared through its entries' keys, which is how the
    # inventory carries it.
    unknown_keys = [one for one in remedy_keys if one not in declared
                    and not any(each.startswith(f"{one}.") for each in declared)]
    check("every key a remedy names is a key the surface declares",
          bool(remedy_keys) and not unknown_keys,
          f"undeclared {unknown_keys!r} of {remedy_keys!r}")

    print("\nThis project's own answer:")
    try:
        answer = state(config.REPO_ROOT)
    except (ConfigError, OSError) as exc:
        check("this project's own state reads back", False, str(exc))
    else:
        check("this project is configured and its answers hold",
              answer["configured"] and not answer["shortfall"],
              f"said {answer['shortfall'][:3]!r}")
        check("and the surface and this module agree about it",
              not answer["coverage"], f"said {answer['coverage'][:2]!r}")
        print(f"        {answer['keys_in_the_surface']} keys in the surface, "
              f"{answer['questions_standing']} question(s) standing")
        # ⚠️ Against a search root holding nothing, so what is proposed is this
        # project's own file and no machine's neighbours are read.
        own = propose(config.REPO_ROOT, search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        its_suite = config.load(config.REPO_ROOT).release_suites()
        added = [config.FULL_SUITE] if its_suite["stated"] is not True else []
        check("and it is proposed its own file whole, with the full suite where it states none: "
              "nothing asked, nothing else changed",
              not own["to_ask"] and own["plan"]["holds"] and own["plan"]["changed"] == added
              and all(each["source"] == FROM_FILE for each in own["values"]
                      if not (added and each["key"].startswith(config.FULL_SUITE))),
              f"asked {[each['key'] for each in own['to_ask']]!r}; "
              f"would change {own['plan']['changed']!r}; "
              f"sources {sorted({each['source'] for each in own['values']})!r}")
        for one in answer["interrogation"]:
            print(f"        {one['reading']}: {one['answer']} -- {one['because']}")

    print()
    if failures:
        print(f"{len(failures)} failed: " + "; ".join(failures))
        return 1
    print("all held")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Every verb, with a document the reader refuses reported as that refusal, not a traceback."""
    try:
        return _main(argv)
    except ConfigError as refused:
        print(refused, file=sys.stderr)
        return 2


def _main(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    verbs: list[str] = ["propose", "questions", "interrogate", "write", "prepare", "unmark",
                        "measure-always-loaded", "session-start"]
    parser.add_argument("what", nargs="?", choices=verbs)
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--answers", default=None)
    parser.add_argument("--search-root", default=None)
    parser.add_argument("--sibling", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--plan", default=None)
    parser.add_argument("--switch-off", action="append", default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    # What the parser read, each narrowed where it is used.
    what: object = args.what
    skills_root: object = args.skills_root
    answers_file: object = args.answers
    dry_run: object = args.dry_run
    wants_self_test: object = args.self_test

    if wants_self_test:
        return self_test()

    root = skills_root if isinstance(skills_root, str) and skills_root else os.getcwd()
    answers: Block = {}
    if isinstance(answers_file, str) and answers_file:
        with open(answers_file, encoding="utf-8") as handle:
            read = _loaded(handle.read()) or {}
        if not isinstance(read, dict):
            parser.error(f"{answers_file} is not a block of keys.")
        answers = read

    try:
        surface = config.surface_for(root)
        with config.open_surface(surface) as handle:
            surface_text = handle.read()
    except OSError as exc:
        print(exc, file=sys.stderr)
        return 2

    if what == "session-start":
        # Neither a key nor an answer: what the person's own harness hands every session here,
        # and the switch each accepted id is (§ What a project is asked).
        import session_start  # noqa: PLC0415 -- read by this verb alone

        accepted: object = args.switch_off
        if isinstance(accepted, list):
            ids: list[object] = accepted
            wrote = session_start.switch_off(root, [str(one) for one in ids])
            print(json.dumps(wrote, indent=2, ensure_ascii=False))
            return 0 if wrote["holds"] else 1
        reading = session_start.read(root)
        reported: dict[str, object] = dict(reading)
        reported["said"] = session_start.lines(reading)
        print(json.dumps(reported, indent=2, ensure_ascii=False))
        return 0

    if what == "measure-always-loaded":
        measured = measure_always_loaded(root)
        print(json.dumps(measured, indent=2, ensure_ascii=False))
        return 0 if measured.get("held") is not None else 1

    if what == "unmark":
        unmarked = unmark(root)
        print(json.dumps(unmarked, indent=2, ensure_ascii=False))
        return 0 if unmarked["holds"] else 1

    if what == "interrogate":
        print(json.dumps(interrogate(root, answers), indent=2, ensure_ascii=False))
        return 0

    if what == "prepare":
        plan_file: object = args.plan
        shown: list[Change] | None = None
        if dry_run is not True:
            # ⛔ An apply names the plan the person confirmed: the dry run's own
            # output, saved. Without it there is nothing to hold the apply to.
            if not isinstance(plan_file, str) or not plan_file:
                parser.error("`prepare` applies only the plan that was confirmed: "
                             "--plan FILE, the saved output of `prepare --dry-run`")
            with open(plan_file, encoding="utf-8") as handle:
                confirmed: object = json.load(handle)
            shown = [
                {"kind": str(one.get("kind")), "target": str(one.get("target")),
                 "key": str(one.get("key")), "because": str(one.get("because")),
                 "where": str(one.get("where") or "")}
                for one in config.as_blocks(
                    config.as_block(config.as_value(confirmed)).get("changes") or [])
            ]
        prepared = prepare(root, dry_run=dry_run is True, shown=shown)
        print(json.dumps(prepared, indent=2, ensure_ascii=False))
        return 1 if prepared["unconfirmed"] or any(
            not one["done"] for one in prepared["outcomes"]) else 0

    if what == "propose":
        search_root: object = args.search_root
        named_sibling: object = args.sibling
        out: object = args.out
        proposed = propose(
            root, answers,
            search_root=search_root if isinstance(search_root, str) and search_root else None,
            sibling=named_sibling if isinstance(named_sibling, str) and named_sibling else None,
        )
        if isinstance(out, str) and out:
            # The proposal as an answers file, for `write` to be handed. ⚠️ A
            # path the caller names, and outside the tree is the caller's to
            # choose: this step writes one file in a project and this is not it.
            with open(out, "w", encoding="utf-8") as handle:
                handle.write(_dumped(proposed["proposal"]))
        print(json.dumps(proposed, indent=2, ensure_ascii=False, default=str))
        return UNANSWERED if proposed["to_ask"] else 0

    if what == "questions":
        seen = interrogate(root, answers)
        standing = questions(
            surface_text, answers or None, seen["detected"], seen["menus"]
        )
        put: dict[str, object] = {
            "keys_in_the_surface": len(inventory(surface_text)),
            "detected": seen["detected"],
            "interrogation": seen["report"],
            "questions": standing,
        }
        print(json.dumps(put, indent=2, ensure_ascii=False))
        return 0 if not standing else UNANSWERED

    if what == "write":
        if not answers_file:
            parser.error("`write` needs the answers to write: --answers FILE")
        written = write(root, answers, dry_run=dry_run is True)
        print(json.dumps(written, indent=2, ensure_ascii=False))
        if written["holds"]:
            return 0
        return UNANSWERED if written.get("unanswered") else 1

    answer = state(root)
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    if answer["coverage"]:
        return 1
    return UNANSWERED if answer["questions_standing"] else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
