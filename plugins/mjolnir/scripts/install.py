#!/usr/bin/env python3
"""The artifacts the toolkit writes into a repository, and what takes them out.

What the toolkit generates has to be a **file in the adopting repository**
wherever nothing else can express it: a host gate is a workflow file or the host
never runs it, and a `commit-msg` rail is a hook file or git never calls it.
This module is the one step that writes them, and the surface
beside it -- `../config/schema.md`, the section on what the toolkit installs --
is the single statement of what that step may do. Neither is restated here.

⛔ **It asks nothing.** The interrogation that writes a project's configuration
is a different step, and this one waits on no answer from it: every artifact
below is wanted or not wanted by facts the project has **already** stated, and
an artifact whose content needs a value the configuration does not state is not
written and names the value. That split is the whole reason this module exists
separately from the step that asks.

⛔ **It carries no gate of its own.** `ARTIFACTS` is the registry, and each
member is a rule somebody else's work item states -- what the file says, which
configured value it reads, and which `host.checks` entry registers it. What this
module owns is the four properties none of those items should each solve again:

  * **Marked.** Every artifact carries a generated-by marker at its head, so a
    later run can tell its own output from the project's and so the marker can
    be taken out again when a plugin is retired.
  * **Removable.** An artifact the toolkit wrote is one the toolkit takes back
    out. A project that turns a gate off gets the file **removed** rather than
    orphaned, and ⛔ **a file carrying no marker is never removed and never
    written over** -- it is the project's, and meeting one is a stop.
  * **Idempotent.** A second run leaves the tree byte-identical. Which is
    asserted on the **bytes** and not on a verdict string, and is why no marker
    carries a date, a version or a commit: a head line that moved every run
    would make every run a change.
  * **Refusing rather than improvising.** A value absent, a path occupied, a
    `host.checks` entry the surface cannot state, a host whose definitions are
    not files this step can write -- each is an answer with the thing named, and
    none of them is a partial install left behind.

Two facts it deliberately does not carry:

  * **Where a generated gate goes, and whether it may join a file that exists.**
    That is § 2's ruling, and this module reads it rather than deciding again: a
    generated gate takes a workflow file of its own, a job is never appended to
    a workflow the toolkit did not write, and a file that already exists is a
    stop. ⛔ **Nor the directory**: which host kind keeps its workflow
    definitions where is `check_host_checks.DEFINITIONS`, the one statement of
    it in this toolkit, and a second spelling here would be free to disagree
    with the check that holds the facet to those same files.
  * **Which route a git hook is installed by.** A repository stating
    `core.hooksPath` has chosen one; a repository stating none is read through
    git's own answer for where its hooks live, and this module reads whichever
    the repository already states rather than choosing. ⚠️ **What it does now
    state is what a fresh clone has at either**, which is `after_a_clone` below:
    neither route survives one, so the gap is reported per route instead of
    being left for a reader to assume away.

**A project that states no configuration gets nothing written and is told so.**
Not silence: this step is invoked by name, and § 7 makes the answer owed to
whoever invokes a role in a project that configures nothing. The silent arm
there is the one for a carrier addressed by an event, which this is not.

Usage:
    install.py [--skills-root DIR]        what each artifact's state is, writing
                                          nothing
    install.py install [--skills-root DIR] [--dry-run]
                                          write every artifact the configuration
                                          asks for, remove the ones it no longer
                                          asks for, and register what was written
    install.py remove [--skills-root DIR] [--dry-run]
                                          take out every artifact carrying the
                                          marker, and nothing else
    install.py --self-test                assert every answer against a planted
                                          tree, then report this project's own

**Several code roots are answered one at a time, each under its name.** Each is a
repository of its own (§ 1), so its files go into it, its gates are registered in its
own `roots.code.<name>.host.checks`, and a root this step could not look at is named
with the reason and makes the exit status non-zero.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Iterable, NamedTuple, Protocol, Sequence, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface
from _values import ConfigError
from _values import Block, Value, as_block, as_blocks, as_list, as_text, as_texts, as_value

# ⛔ Imported for one fact and not for its checks: where a host kind keeps its
# workflow definitions. That module declares it as the only host fact it
# carries, which makes it the single statement of it -- and this module writing
# a directory of its own would be free to write somewhere the check holding the
# facet to those files never looks.
import check_host_checks  # noqa: E402

# ⛔ Imported for one derivation and not for a rule: what a pull request title
# opens with is stated once (§ 2) and composed once, and this step is the second
# reader of it. A pattern composed here would be free to refuse what the
# finishing role writes, which is the drift that facet exists to close.
import title_form  # noqa: E402

# ⛔ Imported for its rendering and not for its rule. The body gate's two
# artifacts are registered at the foot of this file, and what the vendored
# checker says is that module's -- this one holds the four properties above and
# reads `body_sections` through the reader like any other configured fact.
import check_body_sections  # noqa: E402

# ⛔ Imported for its rendering and not for its rule. What a tool's attribution
# in a commit message *is* belongs to § 6 and is answered in that module; this
# one registers the hook file git has to find and holds the four properties
# above over it. ⚠️ **No configured value reaches it**, which is the one way this
# artifact differs from the body gate's checker: § 6 makes authorship procedure,
# so there is nothing per project to render in and nothing it can wait on.
import strip_attribution  # noqa: E402

# ⛔ Imported for their rendering and not for their rules, as the body gate's
# checker is above. What a governed document and a recorded case *are* belongs to
# §§ 38 and 15 and is answered in those modules; this one registers the pair of
# files each gate needs in a repository and holds the four properties over them.
import check_e2e_register  # noqa: E402
import documents  # noqa: E402

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - environment, not logic
    sys.exit(
        "install.py needs PyYAML to render a `host.checks` entry.\n"
        "Install it with: python3 -m pip install pyyaml"
    )


# --- the marker ------------------------------------------------------------
#
# ⛔ Nothing in it moves between runs. A marker carrying the pass that wrote it
# would be the audit trail the surface forbids an artifact outright, and it
# would also defeat the byte-identical property above -- the same line failing
# two rules for one reason, which is why the form has no room for either.

MARKER = "mjolnir-generated"

# The second line is the removal instruction, because the first thing somebody
# meeting one of these files wants is to know it is not theirs to edit and what
# takes it out. ⚠️ It names this module rather than a role: the role that calls
# this step is a project's configured carrier and is not a fact this file holds.
REMOVAL = "edits here are overwritten; remove it with install.py remove"

# What opens a comment, per artifact rather than per toolkit. Both kinds this
# registry has today use `#`, and stating it on the artifact is what keeps a
# third kind from inheriting a syntax nobody checked for it.
HASH = "#"


def marker_lines(artifact: "Artifact") -> list[str]:
    """The two head lines an artifact carries, in order."""
    return [
        f"{artifact.comment} {MARKER}: {artifact.name}",
        f"{artifact.comment} {REMOVAL}",
    ]


def _marked(text: str) -> bool:
    """Whether this text is one the toolkit wrote.

    ⛔ The head only, and the head is the first two lines -- or the second and
    third where the first is a shebang, which is the one position a comment
    cannot take. Read anywhere in the file, a document that merely *quotes* the
    marker would read as generated, and this module's own source is the first
    such document.
    """
    lines = text.splitlines()
    head = lines[1:3] if lines and lines[0].startswith("#!") else lines[:2]
    return any(f"{MARKER}:" in line for line in head)


def rendered(artifact: "Artifact", body: str) -> str:
    """`body` with the marker at its head, and a trailing newline.

    ⚠️ **After a shebang and never before it.** A shebang is only a shebang on
    the first line, so a marker written above one turns an executable hook into
    a file the kernel will not run -- which git reports as a hook that failed
    rather than as a hook that was installed wrong.
    """
    lines = body.splitlines()
    shebang = lines[:1] if lines and lines[0].startswith("#!") else []
    rest = lines[len(shebang):]
    out = shebang + marker_lines(artifact) + rest
    return "\n".join(out) + "\n"


# --- what an artifact is ---------------------------------------------------

WORKFLOW, HOOK, SCRIPT = "workflow", "hook", "script"

# Where a generated script goes in an adopting repository, stated once, in the
# reader, which also needs it: § 54 does not count a script under it as the
# project's own Python. ⛔ Unlike a workflow's directory this is **not** a host fact: no
# host and no git reads it, so there is nothing to hold it to and nothing to
# read it from. What makes it safe to state here is the pair of properties
# above it -- every file under it carries the marker, and the removal takes
# them back out, so the directory is the toolkit's for as long as a project
# asks for one artifact and gone from the tree when it stops.
TOOLKIT_DIRECTORY = config.TOOLKIT_DIRECTORY

# The mode each kind's file has to carry. ⛔ A hook is **executable or git does
# not call it at all** -- newer git says so in as many words and treats the file
# as absent, so a rail installed 0644 is a rail that is not installed while the
# step reports it written. ⚠️ Measured on this module's own hook fixture: 0644,
# `os.access(..., X_OK)` false, answer `written`. A workflow file is data the
# host reads and carries no mode of its own, which is `None` here rather than a
# number nobody needs. ⚠️ **And so is a generated script**, which is run as an
# argument to an interpreter by the workflow that calls it and by the command
# `host.checks` names: nothing execs it, so a bit it does not need would be a
# mode this step then has to keep.
MODES = {HOOK: 0o755, WORKFLOW: None, SCRIPT: None}

# The answers this step gives per artifact. ⛔ Every one of them is an answer:
# none of them is a skip, and `waiting` in particular is not a pass -- an
# artifact whose value is absent is a gate the project does not have.
WRITTEN = "written"
UNCHANGED = "unchanged"
REMOVED = "removed"
NOT_WANTED = "not wanted"
WAITING = "waiting on a value"
OCCUPIED = "occupied"
UNSTATABLE = "unstatable entry"
NO_PLACE = "no place to write it"
# ⛔ Distinct from both of the two it used to be collapsed into. Where the place
# cannot be resolved and the project does not want the artifact, this step can
# say neither *nothing is there* nor *it was removed*: it cannot look. ⚠️
# Measured as `not wanted`, which is not in `INCOMPLETE`, so `remove` exited
# green with a marked artifact still installed — § 11's rule that a report names
# what it could not establish, arriving at the one answer that had no form.
UNDETERMINED = "could not establish whether one is installed"
# ⛔ The configuration asks for the gate and a checkout could not run it: what
# the gate would carry is a value the repository does not commit, or a tree the
# checkout does not hold. Written anyway, it would either commit what the project
# withheld or hold nothing on every run -- so it is not written, and says why.
CANNOT_RUN = "cannot run from a checkout"

# Which answers leave the install incomplete. ⛔ `waiting` is among them: the
# configuration asks for the artifact and the artifact cannot be rendered, so a
# run reporting zero is reporting a gate that is not there.
INCOMPLETE = (WAITING, OCCUPIED, UNSTATABLE, NO_PLACE, UNDETERMINED, CANNOT_RUN)

# What an artifact's `mode` says when it states none: take the kind's. ⛔ A
# sentinel rather than `None`, because `None` is itself a mode answer -- *leave
# whatever the file system gave it* -- and collapsing the two would make a
# workflow's deliberate absence of a mode indistinguishable from an artifact
# that never said.
class _ByKind:
    """The type of `_BY_KIND`, which no other value has."""


_BY_KIND = _ByKind()


class Artifact:
    """One file the toolkit writes, and the facts that decide whether it does.

    ⛔ Nothing here states a rule. `wanted`, `needs`, `body` and `entry` are
    each a work item's own statement handed over as data, so that this module
    can hold the four properties without reading any of them.
    """

    def __init__(
        self,
        name: str,
        kind: str,
        leaf: str,
        *,
        needs: tuple[str, ...] = (),
        wanted: Callable[[config.Config], bool] | None = None,
        body: Callable[[config.Config], str] | None = None,
        entry: Callable[[config.Config], Block | None] | None = None,
        registers_as: str | None = None,
        comment: str = HASH,
        mode: int | None | _ByKind = _BY_KIND,
        cannot_run: Callable[[config.Config], str | None] | None = None,
    ) -> None:
        # ⛔ Refused at construction and not reported per run. `leaf` is the one
        # field that decides *where* a file lands, the registry is code in this
        # repository, and `place()` joins it onto a directory it read from the
        # host's own fact — so a leaf carrying a separator or a parent reference
        # writes outside that directory entirely. Raised here because an invalid
        # registry is a defect in this toolkit rather than a state an adopting
        # project can be in, and raising reddens every run including the gate.
        # ⚠️ Both separators, not the platform's: a registry authored on one
        # platform is installed on the other.
        if (not leaf or leaf in (os.curdir, os.pardir)
                or leaf != os.path.basename(leaf) or "/" in leaf or "\\" in leaf):
            raise ValueError(
                f"an artifact's leaf must be a bare file name; {leaf!r} is not one, "
                "and joining it would write outside the directory this step resolved."
            )
        self.name = name
        self.kind = kind
        self.leaf = leaf
        self.mode: int | None = MODES.get(kind) if isinstance(mode, _ByKind) else mode
        self.needs = needs
        # Absent, an artifact is wanted wherever its values are stated, which
        # `needs` already answers. A gate whose presence turns on a facet of
        # its own states that facet here.
        self._wanted = wanted
        self._body = body
        self._entry = entry
        # The workflow name this artifact's entry is keyed on, where that name is
        # a fact about the artifact rather than about the project. ⛔ It exists
        # because an entry cannot always be *reconstructed*: an artifact whose
        # entry is composed from the same facet that decides whether it is wanted
        # has none to compose once the project stops stating that facet, and the
        # removal path then takes out the file and leaves the entry.
        self.registers_as = registers_as
        self.comment = comment
        # Why a checkout could not run this artifact, or None. ⛔ A work item's
        # statement handed over like `wanted` -- which values the artifact carries
        # into the tree, and what it reads there -- so that this module answers
        # the refusal without reading either.
        self._cannot_run = cannot_run

    def wanted(self, configuration: config.Config) -> bool:
        return True if self._wanted is None else bool(self._wanted(configuration))

    def cannot_run(self, configuration: config.Config) -> str | None:
        return None if self._cannot_run is None else self._cannot_run(configuration)

    def absent_values(self, configuration: config.Config) -> list[str]:
        """The `needs` paths this configuration does not state.

        ⚠️ Absent means *no value*, not an empty one. An empty list or an
        explicit `none` is a project's stated absence, which is a question for
        `wanted` above: read as a missing value it would turn every legitimate
        absence into an artifact waiting forever on a key nobody is going to
        write.
        """
        return [
            path for path in self.needs
            if configuration.get(path) is None
        ]

    def body(self, configuration: config.Config) -> str:
        return "" if self._body is None else self._body(configuration)

    def entry(self, configuration: config.Config) -> Block | None:
        return None if self._entry is None else self._entry(configuration)

    def standing_entry(self, configuration: config.Config) -> Block | None:
        """The entry this configuration already states for this artifact, or None.

        ⛔ Found by the workflow name § 2 keys the facet on, and never
        reconstructed. ⚠️ Measured as a reconstruction, on the first artifact
        whose entry is composed from the facet deciding whether it is wanted: a
        project that stopped stating the facet had its gate removed as a file and
        left as an entry — which reddens the drift check and leaves every
        consumer of the facet waiting on a run the host will never make.
        """
        if self.registers_as is not None:
            return registered_as(configuration, self.registers_as)
        # ⛔ An artifact that does not declare the name it registers under makes
        # no claim on one, so nothing here is read as its own: the workflow name
        # alone cannot tell two artifacts apart, and reading one's entry as the
        # other's to replace turns a genuine collision into a silent overwrite.
        # ⚠️ Measured on two fixture artifacts composing one workflow name — the
        # second replaced the first's entry instead of being refused.
        composed = self.entry(configuration)
        if composed is None or not already_registered(configuration, composed):
            return None
        return composed


# --- what a generated workflow says about where it runs --------------------
#
# ⛔ Read from § 2's `host.runner` and chosen nowhere here, which is that
# subsection's own rule for this step: the label, the budget and the
# supersession group come from the project, and a literal of this module's own
# beside a statement that disagrees with it is the drift the facet exists
# against.

class Template(NamedTuple):
    """What a host kind's own workflow files look like, for every generator here.

    ⛔ **Not on the surface, and deliberately.** § 2 keeps the per-kind default
    off it, a table of labels there being a second statement of the host's own
    naming -- wrong the next time the host renames one, and wrong silently.
    ⚠️ **This is the "own template" § 2 names** as where the fact does live, and
    the label is read only for a project that states no `host.runner` at all.

    ⛔ **And it is here rather than in `check_host_checks`.** That module's host
    facts are what a *reader* needs to open a definition, and § 2 states in as
    many words that a kind is added there by adding a reader and never a
    default. A label is the opposite fact: it is what a generator writes for a
    project that stated none, so it lives with the template it is written into.

    ⚠️ **One table, read by every gate this module writes.** Two of them want
    the label, so a second map of it beside this one would be the restated fact
    § 2's own drift argument is about -- stated twice here rather than once here
    and once on the surface, which is the same defect one level down.
    """

    default_label: str
    checkout: str


TEMPLATES = {"github": Template("ubuntu-latest", "actions/checkout@v4")}


class Runner(TypedDict):
    """What a generated job carries about where it runs (`runner_of`)."""

    label: Value
    budget: Value
    group: Value


def permission_lines(checks_out: bool) -> list[str]:
    """The `permissions` block a generated workflow carries, from whether its job checks out.

    ⛔ **One answer, read by every workflow this module writes**, and § 2's
    (*A generated workflow grants its job token exactly what its steps read*)
    rather than a project's. A job that checks the repository out holds
    `contents: read` and nothing more; one reading only the event payload holds
    no scope at all.

    ⚠️ On a private repository an empty block beside a checkout gives the token
    no contents scope, every fetch answers *Repository not found*, and the gate
    fails before its check runs. A public repository masks it, since anonymous
    fetch succeeds.
    """
    if checks_out:
        return ["# Read access to the repository's contents, which the checkout needs, and",
                "# nothing more: the checker asks the host for nothing else.",
                "permissions:",
                "  contents: read"]
    return ["# Nothing is read from the repository and no credential is held: the job reads",
            "# only the event payload, so it needs neither a checkout nor a token.",
            "permissions: {}"]


def runner_of(configuration: config.Config) -> Runner:
    """The label, the budget and the supersession group a generated job carries.

    ⛔ **Nothing is chosen here.** Where the project states a runner, all three
    come from it; where it states none, the label is the host kind's own default
    above and the other two are `None` -- which is § 2's statement that the facet
    bounds and retires nothing on such a project, rather than a value to invent.

    ⚠️ **A kind with no template raises rather than returning a guess**, and what
    keeps that unreachable is the suite's assertion that every kind whose
    definitions this step can write also has a label here -- not a branch, since
    a generated workflow with no `runs-on` is a file the host refuses to load.
    """
    stated = configuration.runner()
    if stated is not None:
        # ⛔ The group through the checker's one derivation, so `per:
        # pull_request` is written as the very text the drift reader holds a
        # hand-written workflow to (§ 2).
        kind = configuration.get("host.kind")
        where = check_host_checks.DEFINITIONS.get(kind) if isinstance(kind, str) else None
        return {"label": stated["label"], "budget": stated["budget_minutes"],
                "group": check_host_checks.stated_group(stated, where)}
    kind = configuration.get("host.kind")
    if kind not in TEMPLATES:
        raise ValueError(
            f"no default runner label is known for the `{kind}` host kind, and § 2 "
            "keeps that default off the configuration surface -- so there is "
            "nothing to write a generated job's `runs-on` from."
        )
    return {"label": TEMPLATES[as_text(kind)].default_label, "budget": None, "group": None}


def _scalar(value: Value) -> str:
    """One YAML scalar, quoted by the emitter rather than by hand.

    ⛔ Every value a generated workflow carries goes through this. ⚠️ The one
    that makes it load-bearing is the expression a title gate enforces: it is
    composed from a project's own reference, so it carries whatever that
    reference carries -- a bracket, a brace, an apostrophe -- and a quoting rule
    written by hand here would be a second YAML emitter in a step whose output
    the host has to parse.
    """
    # ⛔ Folding off, which `width` is the only way to say. ⚠️ Measured at the
    # emitter's default: a sentence past the eightieth column came back as two
    # lines, and the second one landed at the emitter's own indent rather than
    # inside the block this scalar is written into — valid to one parser, and a
    # workflow the host may refuse to load, for a value nobody can see is long.
    wrapped: list[Value] = [value]
    dumped: str = yaml.safe_dump(
        wrapped, default_flow_style=True, allow_unicode=True, width=10 ** 6,
    )
    one_line = dumped.strip()[1:-1].strip()
    if "\n" in one_line:
        raise ValueError(
            f"a generated file's scalar came back on more than one line: {one_line!r}"
        )
    return one_line


# --- the title gate (#48) --------------------------------------------------
#
# ⛔ What the gate enforces is `title_form`'s derivation and not a pattern
# composed here: § 2 states the form once for both of its readers, and this step
# is the second reader. A pattern of this module's own would be the drift the
# facet was written to close -- a gate refusing what the finishing role writes.

TITLE_GATE_WORKFLOW = "Pull request title"
TITLE_GATE_JOB = "pull-request-title"

# The event types the gate listens for. ⛔ Procedure and not a project's list,
# per § 2: a title changes under `edited`, the commit a run answers about changes
# under `synchronize`, and the other three are the ways a pull request becomes
# one the host has no run for.
TITLE_GATE_TYPES = ("opened", "edited", "synchronize", "reopened", "ready_for_review")


def _title_gate(configuration: config.Config) -> str:
    """The workflow file that refuses a title not opening with this project's form."""
    form = as_block(title_form.form(configuration))
    where = runner_of(configuration)
    lines = [
        f"name: {_scalar(TITLE_GATE_WORKFLOW)}",
        "",
        "# Refuses a pull request whose title does not open with the work-item reference this",
        "# project states. The form is read from `host.pull_request_title`, so changing that key",
        "# changes what this file enforces and nothing here is edited by hand.",
        "",
        "on:",
        "  pull_request:",
        "    types: [" + ", ".join(TITLE_GATE_TYPES) + "]",
    ]
    # ⛔ Omitted whole where the project states every pull request, rather than
    # written as a filter matching everything: § 2 reads an omitted filter as
    # *the run covers every change*, and a `branches:` list spelling that out
    # would be a filter the facet then has to describe.
    if as_list(form["into"]) != [config.ANY_REF]:
        lines.append("    branches:")
        lines += [f"      - {_scalar(ref)}" for ref in as_list(form["into"])]
    lines += ["", *permission_lines(checks_out=False)]
    if where["group"] is not None:
        lines += [
            "",
            "concurrency:",
            f"  group: {_scalar(where['group'])}",
            "  cancel-in-progress: true",
        ]
    lines += [
        "",
        "jobs:",
        f"  {TITLE_GATE_JOB}:",
        f"    name: {_scalar(TITLE_GATE_WORKFLOW)}",
        f"    runs-on: {_scalar(where['label'])}",
    ]
    if where["budget"] is not None:
        lines.append(f"    timeout-minutes: {where['budget']}")
    lines += [
        "    steps:",
        "      - name: Hold the title to the form this project states",
        # ⛔ The title reaches the shell as a variable and never as text
        # substituted into the script. A host expression written inside `run:` is
        # the title's own characters becoming shell, so a title carrying a
        # substitution would run it -- on a gate whose whole job is to read that
        # title.
        "        env:",
        "          TITLE: ${{ github.event.pull_request.title }}",
        f"          FORM: {_scalar(form['expression'])}",
        f"          SAYS: {_scalar(form['says'])}",
        # ⛔ Named rather than left to the runner's own default, and it is not a
        # project fact: the script below is a POSIX shell script, so which shell
        # runs it is a property of the script. ⚠️ The default differs per runner
        # platform, so a project whose stated label is a Windows one would
        # otherwise have this handed to another language entirely — a gate that
        # fails on every pull request rather than one that enforces the form.
        "        shell: bash",
        "        run: |",
        '          if printf \'%s\\n\' "$TITLE" | grep -Eq -e "$FORM"; then exit 0; fi',
        "          printf 'this title does not open with %s\\n' \"$SAYS\" >&2",
        "          printf 'it states: %s\\n' \"$TITLE\" >&2",
        "          exit 1",
    ]
    return "\n".join(lines) + "\n"


# --- the body gate's two artifacts -----------------------------------------
#
# ⛔ Everything in this block is § 20's and not this module's. What a required
# section is, which keys an entry states and what a body has to do to answer
# one are the surface's; what the vendored checker says about a body is
# `check_body_sections`'s. What is here is the pair of files that gate needs in
# a repository -- because the host runs files and nothing else -- and the
# `host.checks` entry that registers the run.

BODY_GATE_SCRIPT_LEAF = "check_body_sections.py"

# ⛔ Written with a forward slash and never joined by the platform's separator.
# It is a path **the host reads**, in a workflow file and in a `host.checks`
# entry, so a backslash from a run on the other platform would be a command no
# runner can execute and an entry naming a file nothing can find.
BODY_GATE_COMMAND = f"python3 {TOOLKIT_DIRECTORY}/{BODY_GATE_SCRIPT_LEAF}"

BODY_GATE_WORKFLOW = "Pull request body sections"
BODY_GATE_LEAF = "mjolnir-body-sections.yml"
BODY_GATE_JOB = "pull-request-body-sections"

# ⛔ The edit event is in here rather than left to the kind's defaults, and it
# is the reason this gate is a run of its own. § 20 states why: a body
# corrected in place produces no push, so without it a refusal stands on a body
# that no longer exists until something unrelated is committed.
BODY_GATE_TYPES = ("opened", "edited", "synchronize", "reopened", "ready_for_review")
BODY_GATE_TRIGGER = f"pull_request({', '.join(BODY_GATE_TYPES)}) -> *"

# The two artifacts this gate installs, named once. ⛔ Named rather than reached
# by position in the registry: every arm below asks about this pair and not about
# whatever else a later item registers beside it, and an arm indexing into the
# registry reads the wrong artifact silently the first time one is appended.
BODY_GATE_ARTIFACTS = ("body-sections-checker", "body-sections-gate")


# --- the authorship rail ---------------------------------------------------
#
# ⛔ Everything about *what* this file does is § 6's and `strip_attribution`'s.
# What is here is the one fact this module owns about it: the name git calls, and
# that no configured value decides whether a project gets one.

# ⛔ The name git looks for, and it is not a choice. git calls a file of exactly
# this name in the hooks directory and nothing else, so a leaf spelled any other
# way is a rail that is written, reported installed and never run.
RAIL_LEAF = "commit-msg"


def rail_body(_configuration: config.Config) -> str:
    """The hook, which reads nothing of the project's.

    ⛔ **No configuration is passed through and the parameter is ignored by
    name.** § 6 makes authorship procedure rather than configuration, so a
    project that could render its own recognition list into this file would be
    stating which tools it credits -- which is the setting that section says
    does not exist.
    """
    return strip_attribution.render()


def body_gate_wanted(configuration: config.Config) -> bool:
    """Whether this project asks for the body gate at all.

    ⛔ Read off `body_sections` and nothing else. § 20 makes `[]` a stated
    absence, so a project requiring no section is not waiting on a value -- it
    gets no gate, and that is a configuration rather than an install left half
    done.
    """
    return bool(configuration.get("body_sections"))


def body_gate_script(configuration: config.Config) -> str:
    """The vendored checker, with this project's own sections rendered in."""
    return check_body_sections.render(check_body_sections.from_config(configuration))


def body_gate_workflow(configuration: config.Config) -> str:
    """The workflow that runs the vendored checker on this host kind.

    ⛔ **No literal of this module's where the configuration states one.** The
    runner label, the budget and the supersession group come from § 2's
    `host.runner` through the reader's own accessor; a project stating no block
    gets the kind's template label and this step waits for nothing, which is §
    2's ordinary case rather than an absent value.

    ⚠️ **The body comes off the event and never out of the checkout.** A body
    edited in place fires the event again with the new text, while the checkout
    is the same commit it always was -- so reading the body from the event is
    what makes `edited` worth triggering on at all.
    """
    template = TEMPLATES[as_text(configuration.get("host.kind"))]
    runner = configuration.runner()
    label = template.default_label if runner is None else runner["label"]
    lines = [
        f"name: {BODY_GATE_WORKFLOW}",
        "",
        "# This gate refuses a pull request whose body omits a section this project's",
        "# configuration requires. The sections are in the checker this runs, rendered",
        "# there from `body_sections`; nothing about them is written in this file.",
        "",
        "on:",
        "  pull_request:",
        f"    types: [{', '.join(BODY_GATE_TYPES)}]",
        "",
        # ⛔ The body arrives on the event, and the checker it runs is reached
        # through the checkout below -- so the job checks out.
        *permission_lines(checks_out=True),
        "",
    ]
    supersedes = runner.get("supersedes") if runner is not None else None
    if supersedes:
        # ⛔ Under `per: pull_request` the stated group itself, per workflow and
        # per pull request; under a named group that name per ref, as before.
        group = (
            _scalar(runner_of(configuration)["group"]) if isinstance(supersedes, dict)
            else f"{supersedes}-${{{{ github.ref }}}}"
        )
        lines += [
            "concurrency:",
            f"  group: {group}",
            "  cancel-in-progress: true",
            "",
        ]
    lines += [
        "jobs:",
        f"  {BODY_GATE_JOB}:",
        f"    name: {BODY_GATE_WORKFLOW}",
        f"    runs-on: {label}",
    ]
    if runner is not None:
        lines.append(f"    timeout-minutes: {runner['budget_minutes']}")
    lines += [
        "    steps:",
        f"      - uses: {template.checkout}",
        "        with:",
        "          persist-credentials: false",
        "",
        "      - name: Hold the body to the sections this project requires",
        "        env:",
        "          PR_BODY: ${{ github.event.pull_request.body }}",
        f"        run: {BODY_GATE_COMMAND}",
    ]
    return "\n".join(lines) + "\n"


def _title_gate_entry(configuration: config.Config) -> Block | None:
    """The `host.checks` entry the title gate registers, or None where there is none.

    ⛔ **No `mirrors`, and that is the entry's whole shape rather than a key left
    out.** There is no local command to duplicate -- the title is the host's own
    field and a tree does not carry one -- so § 2 reads this as a run with no
    local counterpart, and § 18's guard refuses no local run on its account.

    ⚠️ **`None` where the project states no form**, this entry's triggers being
    composed from the same facet that decides whether the gate is wanted. What
    finds an entry already written in that state is `registers_as` above and not
    this function, which has nothing left to compose from.
    """
    form = title_form.form(configuration)
    if form is None:
        return None
    types = ", ".join(TITLE_GATE_TYPES)
    return {
        "workflow": TITLE_GATE_WORKFLOW,
        "triggers": [f"pull_request({types}) -> {ref}" for ref in as_list(form["into"])],
    }


def body_gate_entry(configuration: config.Config) -> Block:
    """§ 2's entry for the run this gate makes.

    ⛔ It states a `mirrors`, and that is § 20's own distinction from a gate
    whose rule is a pattern over the event payload: the command named here is
    the same file the workflow runs, so a local run of it duplicates the
    host's verdict and the guard on a duplicated verdict is right to say so.
    """
    return {
        "workflow": BODY_GATE_WORKFLOW,
        "mirrors": BODY_GATE_COMMAND,
        "triggers": BODY_GATE_TRIGGER,
    }


# --- what a checkout cannot run ---------------------------------------------
#
# ⛔ The surface's rule for a facet gate: a value the repository does not commit
# is not committed by this step on the project's behalf. Two ways a value is
# withheld, and both are facts the project already states -- a key § 28 routes to
# the untracked layer, and a configuration file the repository ignores. ⚠️ Read
# by the facet gates below and by no artifact registered before them, whose
# behaviour a project stating nothing new keeps.


def withheld(configuration: config.Config, paths: tuple[str, ...]) -> str | None:
    """Why the values under `paths` cannot be carried into a tracked file, or None."""
    listed = sorted(
        key for key in configuration.private_keys
        if any(key == path or key.startswith(f"{path}.") for path in paths)
    )
    if listed:
        return (f"{', '.join(listed)} {'is' if len(listed) == 1 else 'are'} routed to "
                "the untracked layer (§ 28), and this artifact would carry the value "
                "into a tracked file")
    source = configuration.config_path
    if source and _ignored(source):
        return (f"the configuration ({source}) is ignored by its repository, so a gate "
                "rendered from it would commit what the project withheld and a gate "
                "reading it would find nothing in a checkout")
    return None


def _ignored(path: str) -> bool:
    """Whether git ignores this file where it is.

    ⚠️ Ignored and not merely untracked: a configuration a project has written
    and not yet added is one it can commit, and refusing on it would refuse
    every adoption on its first day. A file outside any repository is not
    ignored either -- git answers that with an error, and the error is not a
    statement that the project withheld anything.
    """
    try:
        done = subprocess.run(
            ["git", "-C", os.path.dirname(path), "check-ignore", "-q",
             os.path.basename(path)],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return False
    return done.returncode == 0


# --- the facet gates: the governed documents (§ 38) and the register (§ 15) --
#
# ⛔ Each facet's rule is its carrier's and not this module's. What is here is
# what both gates need in a repository -- a vendored copy of the carrier with the
# facet rendered in, because a checkout holds neither the toolkit nor, where it is
# withheld, the configuration; the workflow that runs it; and the `host.checks`
# entry that registers the run.


class Carrier(Protocol):
    """What a facet gate reads off its carrier module."""

    __file__: str | None

    def from_config(self, configuration: config.Config) -> Value: ...

    def render(self, stated: Block) -> str: ...


class FacetGate(NamedTuple):
    """One facet's gate, stated once and read by every function below."""

    facet: str
    carried: str           # the `carrier` value that means the facet is carried
    module: Carrier        # the carrier, which renders its own vendored half
    workflow: str
    leaf: str
    job: str
    step: str
    says: tuple[str, ...]  # the workflow's own head comment
    full_history: bool     # whether the run reads a merge base


FACET_GATES = (
    FacetGate(
        facet="documents", carried="list", module=documents,
        workflow="Governed documents", leaf="mjolnir-documents.yml",
        job="governed-documents",
        step=("Hold every governed document to its links, its row where it has one, and its "
              "own blocks"),
        says=("# Holds this repository's governed documents to the facet its configuration",
              "# states. The facet is rendered into the checker this runs; nothing about it",
              "# is written in this file."),
        # ⛔ The whole history: a stated budget is compared with the merge base
        # (§ 38), and a shallow checkout has no base to read it at.
        full_history=True,
    ),
    FacetGate(
        facet="e2e_register", carried="file", module=check_e2e_register,
        workflow="End-to-end coverage recorded", leaf="mjolnir-e2e-register.yml",
        job="end-to-end-coverage-recorded",
        step="Hold the register to the suite, and this change to both",
        says=("# Holds this repository's end-to-end register to its suite, and this change to",
              "# both. The facet is rendered into the checker this runs; nothing about it is",
              "# written in this file."),
        full_history=True,
    ),
)

# ⛔ A pull request and nothing else: holding a change before it lands is what a
# gate is, and the event states the base both runs read first.
FACET_GATE_TRIGGER = "pull_request -> *"


def _script_leaf(gate: FacetGate) -> str:
    return os.path.basename(gate.module.__file__ or "")


def _command(gate: FacetGate) -> str:
    # ⛔ A forward slash and never the platform's separator: the host reads it.
    return f"python3 {TOOLKIT_DIRECTORY}/{_script_leaf(gate)}"


def _carried(gate: FacetGate) -> Callable[[config.Config], bool]:
    # ⛔ The documents gate is also written where no document is governed and a budget is
    # stated: the always-loaded ceiling is held under either carrier (§ 38).
    def answer(c: config.Config) -> bool:
        facet = as_block(c.get(gate.facet))
        return facet.get("carrier") == gate.carried or (
            gate.module is documents and documents.budget_only(facet))
    return answer


def _stated(gate: FacetGate, configuration: config.Config) -> Value:
    return gate.module.from_config(configuration)


def _cannot_run(gate: FacetGate) -> Callable[[config.Config], str | None]:
    def answer(configuration: config.Config) -> str | None:
        refused = withheld(configuration, (gate.facet,))
        if refused:
            return refused
        if _stated(gate, configuration) is None:
            return ("the facet is read from a root outside the repository this gate "
                    "would sit in, which a checkout of that repository does not hold")
        return None
    return answer


def _checker(gate: FacetGate) -> Callable[[config.Config], str]:
    def checker(configuration: config.Config) -> str:
        stated = _stated(gate, configuration)
        if not isinstance(stated, dict):
            raise ValueError(f"the `{gate.facet}` facet reads as {stated!r}, so no checker "
                             "is rendered from it")
        return gate.module.render(stated)
    return checker


def _workflow(gate: FacetGate) -> Callable[[config.Config], str]:
    def body(configuration: config.Config) -> str:
        template = TEMPLATES[as_text(configuration.get("host.kind"))]
        where = runner_of(configuration)
        lines = [f"name: {_scalar(gate.workflow)}", "", *gate.says, "",
                 "on:", "  pull_request:", "", *permission_lines(checks_out=True)]
        if where["group"] is not None:
            lines += ["", "concurrency:", f"  group: {_scalar(where['group'])}",
                      "  cancel-in-progress: true"]
        lines += ["", "jobs:", f"  {gate.job}:", f"    name: {_scalar(gate.workflow)}",
                  f"    runs-on: {_scalar(where['label'])}"]
        if where["budget"] is not None:
            lines.append(f"    timeout-minutes: {where['budget']}")
        lines += ["    steps:", f"      - uses: {template.checkout}", "        with:",
                  "          persist-credentials: false"]
        if gate.full_history:
            # ⛔ The whole history: what the change touches is a diff against the
            # merge base, and a shallow checkout has no base to diff against.
            lines.append("          fetch-depth: 0")
        lines += ["", f"      - name: {_scalar(gate.step)}", f"        run: {_command(gate)}"]
        return "\n".join(lines) + "\n"
    return body


def _entry(gate: FacetGate) -> Callable[[config.Config], Block | None]:
    return lambda _c: {"workflow": gate.workflow, "mirrors": _command(gate),
                       "triggers": FACET_GATE_TRIGGER}


def _facet_artifacts(gate: FacetGate) -> tuple[Artifact, Artifact]:
    """The checker and the workflow for one facet, in install order."""
    wanted, blocked = _carried(gate), _cannot_run(gate)
    return (
        Artifact(f"{gate.facet}-checker", SCRIPT, _script_leaf(gate),
                 wanted=wanted, body=_checker(gate), cannot_run=blocked),
        Artifact(f"{gate.facet}-gate", WORKFLOW, gate.leaf,
                 wanted=wanted, body=_workflow(gate), entry=_entry(gate),
                 registers_as=gate.workflow, cannot_run=blocked),
    )


# ⛔ The live registry. Each member is a rule somebody else's work item states,
# handed over as data: what the file says, which configured value decides whether
# it is wanted, and which `host.checks` entry registers it. This module holds the
# four properties above and reads none of them.
#
# ⚠️ **The order is load-bearing inside the body pair.** The checker is written
# before the workflow that runs it, so a run interrupted between the two leaves a
# file nothing calls rather than a workflow calling a file that is not there --
# the first is inert and the second is a red check on every change.
#
# ⚠️ **The title gate states no `needs`, and that is #68's ruling rather than an
# omission.** The two absences are told apart there: a project stating no
# `host.pull_request_title` does not want this artifact at all, and a project
# stating the block incompletely is refused by the shared reader before this step
# is reached. So there is no value that artifact could be *waiting* on -- which
# is what separates it from the body pair, whose `needs` names the one key a
# project may legitimately not have written yet.
#
# ⚠️ **The rail states no `wanted` and no `needs`, and both absences are § 6's
# ruling rather than omissions.** Authorship is procedure there and no key turns
# it off, so every project that states a configuration at all gets this file;
# and the hook reads no project value, so there is nothing it can be *waiting*
# on. ⛔ **It registers no `host.checks` entry either**: git calls it on a commit
# and the host makes no run of it, so an entry would name a run that never
# happens -- which § 2's drift gate is right to refuse.
ARTIFACTS: tuple[Artifact, ...] = (
    Artifact(
        "attribution-rail", HOOK, RAIL_LEAF, body=rail_body,
    ),
    Artifact(
        "body-sections-checker", SCRIPT, BODY_GATE_SCRIPT_LEAF,
        needs=("body_sections",), wanted=body_gate_wanted, body=body_gate_script,
    ),
    Artifact(
        "body-sections-gate", WORKFLOW, BODY_GATE_LEAF,
        needs=("body_sections",), wanted=body_gate_wanted,
        body=body_gate_workflow, entry=body_gate_entry,
        registers_as=BODY_GATE_WORKFLOW,
    ),
    Artifact(
        name="pull-request-title",
        kind=WORKFLOW,
        leaf="mjolnir-pull-request-title.yml",
        wanted=lambda c: c.pull_request_title() is not None,
        body=_title_gate,
        entry=_title_gate_entry,
        registers_as=TITLE_GATE_WORKFLOW,
    ),
    *(artifact for gate in FACET_GATES for artifact in _facet_artifacts(gate)),
)


# --- where an artifact goes ------------------------------------------------


def workflow_directory(configuration: config.Config) -> str | None:
    """The directory this host kind keeps its workflow definitions in.

    ⛔ Read out of `check_host_checks.DEFINITIONS` and never written here. A
    kind absent from it keeps its definitions somewhere no reader can open,
    which § 2 makes an answer rather than a gap -- so there is nowhere to write
    and this step says so instead of guessing a path.
    """
    where = check_host_checks.DEFINITIONS.get(as_text(configuration.get("host.kind")))
    return None if where is None else where.directory


def hook_directory(code_root: str) -> str | None:
    """Where git calls *this repository's* hooks from, or None where it will not say.

    `core.hooksPath` where the **repository** states one -- a repository that has
    chosen the tracked-directory route has said so there -- and git's own answer
    otherwise, which is what makes this correct inside a worktree, where the git
    directory is not `.git` at all.

    ⛔ It decides nothing between those two routes. Which one a project ought to
    take is the hook's own work item, and a step that picked would be answering
    it in passing.

    ⛔ **`--local`, and never `--get` alone.** ⚠️ Measured: `git config --get`
    answers from the repository, the per-user scope **and** the system scope
    alike, so a developer with a machine-wide `core.hooksPath` -- an ordinary
    setup -- had this step resolve a directory shared by every repository on the
    machine, write a marked artifact into it, and later delete a file there.
    Reading the repository's own scope is the question the docstring above
    always claimed to be asking.

    ⛔ **`--type=path`, so git expands what git wrote.** ⚠️ Measured:
    `core.hooksPath` is a path-typed variable that git tilde-expands itself
    while the untyped read hands back the raw string, so a tilde-prefixed value
    was joined under the code root -- a directory named for the tilde itself
    created inside the project, and the rail written where git will never look.

    ⚠️ **A machine-wide path with no repository one is a stop and not a
    fallback.** git calls hooks from that directory, so a hook written into this
    repository's own would never run; and the directory is outside the project,
    which is not somewhere this step may write. `None` here is `place()`'s
    *nowhere*, and the answer names it.
    """
    where, _route = hook_place(code_root)
    return where


# The two routes a hook directory is resolved by, named rather than told apart
# by a path's shape. ⛔ Which one answered is what decides what a fresh clone has
# (`after_a_clone` below), and that is not derivable from the directory: a
# repository may legitimately state a `core.hooksPath` that resolves to the same
# place git would have answered with.
STATED, GIT_OWN = "the repository's own core.hooksPath", "git's own answer"


def hook_place(code_root: str) -> tuple[str | None, str | None]:
    """Where git calls this repository's hooks from, and which route answered.

    ⛔ The resolution is one function and the two readers of it take the same
    answer: a second walk would be free to resolve one directory and report the
    other route for it.
    """
    stated = _git(code_root, "config", "--local", "--get", "--type=path",
                  "core.hooksPath")
    if stated:
        where = stated if os.path.isabs(stated) else os.path.join(code_root, stated)
        return where, STATED
    elsewhere = _git(code_root, "config", "--get", "--type=path", "core.hooksPath")
    if elsewhere:
        return None, None
    answered = _git(code_root, "rev-parse", "--git-path", "hooks")
    if not answered:
        return None, None
    where = answered if os.path.isabs(answered) else os.path.join(code_root, answered)
    return where, GIT_OWN


def after_a_clone(route: str | None) -> str:
    """What a fresh clone of this repository has at this hook directory.

    ⛔ **Reported rather than left to be assumed, and neither route escapes it.**
    `.git/` is not cloned, so a rail installed where git answers is simply not
    there; and `core.hooksPath` is repository *configuration* rather than
    content, so a rail in a tracked directory is carried by the clone and never
    called. ⚠️ **Which is the finding and not a defect of either route**: a clone
    needs one command whichever was taken, so what a route changes is the shape
    of the gap and not whether there is one.

    ⚠️ **The honest of the two, which is why the first is what a repository
    stating nothing gets**: an absent file reads as absent to anything that
    looks, while a present file git is not calling reads as installed -- the
    quietly-unprotected state this answer exists to make impossible.
    """
    if route == GIT_OWN:
        return ("a fresh clone has no rail at all: this directory is inside the git "
                "directory, which a clone does not carry. It reads as absent to "
                "anything that looks, and `install.py install` puts it back")
    if route == STATED:
        return ("a fresh clone carries this directory's contents but not the "
                "`core.hooksPath` that makes git call them, so the file is there and "
                "the rail is not. ⛔ Setting that key again is what installs it, and "
                "a reader asking only whether the file is present gets the wrong "
                "answer")
    return ("this step could not resolve where hooks are called from, so it cannot "
            "say what a clone would have either")


def _git(root: str, *arguments: str) -> str | None:
    """One git question, or None where git did not answer it.

    ⚠️ A non-zero status is an answer of its own here -- `config --get` exits 1
    on a key the repository does not state -- so the two are collapsed into
    *nothing stated* deliberately, and a root that is not a repository at all
    reaches the same branch rather than raising.
    """
    try:
        done = subprocess.run(
            ["git", "-C", root, *arguments],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    return done.stdout.strip() or None


def place(configuration: config.Config, artifact: Artifact) -> str | None:
    """The absolute path this artifact takes, or None where there is nowhere."""
    root = configuration.code_root
    if artifact.kind == WORKFLOW:
        directory = workflow_directory(configuration)
        return None if directory is None else os.path.join(root, directory, artifact.leaf)
    if artifact.kind == HOOK:
        directory = hook_directory(root)
        return None if directory is None else os.path.join(directory, artifact.leaf)
    if artifact.kind == SCRIPT:
        # ⛔ Always resolvable, which is the one way this kind differs from the
        # two above: nothing outside the repository decides where it goes, so
        # there is no answer here that is *nowhere*. The refusals it can still
        # meet are the shared ones -- a file there carrying no marker, a value
        # the configuration does not state.
        return os.path.join(root, TOOLKIT_DIRECTORY, artifact.leaf)
    return None


# --- the `host.checks` entry an artifact registers -------------------------


def refuses_entry(configuration: config.Config, entry: Block,
                  replacing: Block | None = None) -> str | None:
    """Why the surface cannot state this entry, or None where it can.

    ⛔ Asked of the **reader** rather than answered here. Every refusal § 2
    carries is in that one walk, and a second judgement here would be free to
    admit a shape the project's own configuration then fails to load.

    ⛔ **Which refusals those are is not listed here, and the list that was here
    is deleted rather than extended.** It named six, where the facet's own
    refusals counted off `_config_suite._planted_violations` at the moment it was
    deleted were thirty -- a lossy copy of a set living one module over, with
    nothing comparing the two. ⚠️ **The wrong remedy is the tempting one**: a
    rule added to the reader reads as something to *synchronise* into this
    docstring, which is how six of thirty came to look complete.

    ⛔ **`replacing` is this artifact's own standing entry, and it comes out
    before the new one goes in** -- which is the order the write itself runs in,
    `unregister` then `register`. Asked without it, the reader is shown the two
    entries side by side and refuses the one shape § 2 keys the facet against,
    so the step refuses for ever over its own output while naming a remedy --
    choose between the two -- that nobody can perform.

    ⚠️ **And it is the *idempotent* property that goes first, not the rewritten
    entry.** Measured by dropping the argument at the one call site: seven arms
    reddened, and the ones that named it were `a second run changes nothing`
    twice and `a second run reports it unchanged` -- an artifact whose entry is
    already registered, byte-identical, re-read as a duplicate of itself. The
    pre-check runs on every pass, before anything asks whether the entry needs
    writing at all, so *unchanged* is the first answer a reader-side uniqueness
    rule takes away.

    ⛔ **What is validated is the tracked statement, and § 28's named blocks are
    handed back as the private layer they came from.** `configuration.data`
    already carries every block the private file supplied, merged in at load;
    dumped whole, it reads as a tracked file stating a block it also names as
    private, which § 28 refuses -- so every entry was refused for a project
    using `private.blocks`, whatever the entry said. The blocks are taken out of
    the copy and passed as `private_layer`, which is the resolver's own route
    for a layer in hand, so the pre-check reads the configuration exactly as the
    project's next load will.
    """
    whole = configuration
    if configuration.root_key is not None:
        try:
            whole = config.load(configuration.skills_root)
        except (ConfigError, OSError) as exc:
            return str(exc)
    data = copy.deepcopy(whole.data)
    layer = {path: _taken_out(data, path) for path in whole.private_blocks}
    if configuration.root_key is None:
        host = as_block(data.setdefault("host", {}))
    else:
        named = as_block(as_block(as_block(data["roots"])["code"])[configuration.root_key])
        host = as_block(named.get("host"))
        if not isinstance(host.get("checks"), list):
            return (f"`{_checks_key(configuration.root_key)}` is not stated, so the entry "
                    "would be read as a run of every root: write `checks: []` there, or "
                    "this root's own list, and run this step again.")
    # ⚠️ `stated` and not `standing`: one entry is what `one()` calls the
    # standing entry, and the same word for the whole list beside it is the
    # reading this module is written against.
    stated = list(as_list(host.get("checks")))
    if replacing is not None:
        # ⛔ The first copy and not every equal one: a facet legitimately states
        # one entry, so dropping all matches would be this step deciding what a
        # project wrote. There can be no second copy anyway, the reader now
        # refusing the shape -- but a pre-check that relies on that is a second
        # statement of it.
        for index, existing in enumerate(stated):
            if existing == replacing:
                del stated[index]
                break
    host["checks"] = [*stated, entry]
    # ⛔ Every failure is an answer with the entry named, which is what this step
    # promises. ⚠️ Caught as `ConfigError` alone, an entry the reader cannot even
    # be *shown* — one carrying a value no safe dump represents — left this
    # function raising, so the module delivered a stack trace where it had
    # stated a refusal. Nothing is left behind either way, the pre-check running
    # before any write, but a traceback is not the named answer.
    try:
        dumped: str = yaml.safe_dump(data, allow_unicode=True)
        config.load_text(dumped, ".", check_paths=False, private_layer=layer or None)
    except ConfigError as exc:
        return str(exc)
    except Exception as exc:                     # noqa: BLE001 - naming it is the point
        return (
            f"this entry cannot be put to the reader at all: {type(exc).__name__}: {exc}"
        )
    return None


def _taken_out(data: Block, path: str) -> Value:
    """Remove the value at a dotted path from `data` and return it.

    An emptied mapping above it is removed too, so the copy reads as a tracked
    file that never wrote the block rather than one stating `{}` where it sat.
    """
    *parents, leaf = path.split(".")
    trail = [data]
    for part in parents:
        trail.append(as_block(trail[-1][part]))
    value = trail[-1].pop(leaf)
    for node, part in zip(reversed(trail[:-1]), reversed(parents)):
        if node[part]:
            break
        del node[part]
    return value


def already_registered(configuration: config.Config, entry: Block) -> bool:
    """Whether this exact entry is already stated, content and all.

    ⛔ Full equality and not the workflow name, which is the stricter of the two
    on purpose: an entry whose content a project's own edit has changed is one
    this step has to rewrite, and matching on the key alone would report it
    registered while the facet described a run the file no longer makes.
    """
    return any(
        existing == entry for existing in as_list(configuration.get("host.checks"))
    )


def keeping_the_reason(entry: Block, standing: Block | None) -> Block:
    if standing is None or config.NOT_LOCALLY not in standing:
        return entry
    return {**entry, config.NOT_LOCALLY: standing[config.NOT_LOCALLY]}


def registered_as(configuration: config.Config, workflow: str) -> Block | None:
    """The entry this configuration states under `workflow`, or None.

    ⛔ The complement of the test above, and keyed on the one name § 2 keys the
    facet on. It answers the question a *removal* has — which entry did this
    artifact write — where full equality cannot, the content being gone with the
    facet that composed it.
    """
    for existing in as_list(configuration.get("host.checks")):
        if isinstance(existing, dict) and existing.get("workflow") == workflow:
            return existing
    return None


CHECKS = re.compile(r"^(?P<indent>\s+)checks:(?P<rest>.*)$")
HOST = re.compile(r"^host:(?P<rest>.*)$")
MEMBER = re.compile(r"^(?P<indent>\s*)-\s")

# A comment opening at the end of a line's value. ⛔ Space-hash and not a bare
# hash, which is YAML's own rule and the reason a `#` inside a value is not a
# comment. ⚠️ Measured against the surface's own § 2 example block, which writes
# `checks:` with a trailing comment on it: read as part of the value, that line
# is refused as a shape this step cannot insert into — a refusal naming a
# comment as the facet's value, on the shape an adopter copies.
TRAILING = re.compile(r"(?:^|\s)#.*$")


def _value(rest: str) -> str:
    """What a key's line states, with any trailing comment taken off."""
    return TRAILING.sub("", rest).strip()


def _depth(line: str) -> int:
    return len(line) - len(line.lstrip())


def _blank(line: str) -> bool:
    """Whether this line carries nothing the walk below should read.

    ⛔ A comment counts, **at any indentation**. YAML puts no indentation rule
    on one, so a comment flush with the left margin sits legally inside an
    indented block — and a walk that stopped at the first unindented line
    answered *`host:` states no `checks` key* about a file that states one.
    """
    return not line.strip() or line.lstrip().startswith("#")


def _checks_key(root: str | None) -> str:
    return "host.checks" if root is None else f"roots.code.{root}.host.checks"


def _child(lines: list[str], parent: int, name: str) -> int | None:
    floor = _depth(lines[parent]) if parent >= 0 else -1
    column: int | None = None
    for index in range(parent + 1, len(lines)):
        line = lines[index]
        if _blank(line):
            continue
        depth = _depth(line)
        if depth <= floor:
            return None
        column = depth if column is None else column
        if depth == column and _key_value(line, name) is not None:
            return index
    return None


def _key_value(line: str, name: str) -> str | None:
    stated = line.strip()
    for spelled in (name, f'"{name}"', f"'{name}'"):
        opened, colon, rest = stated.partition(f"{spelled}:")
        if colon and not opened and (not rest or rest[0].isspace()):
            return _value(rest)
    return None


def _root_host(lines: list[str], root: str) -> int | str:
    at = -1
    for name in ("roots", "code", root, "host"):
        found = _child(lines, at, name)
        if found is None or _key_value(lines[found], name) != "":
            return (f"`{_checks_key(root)}` is not written as a block of its own lines, "
                    "so there is nowhere to register an entry.")
        at = found
    return at


def _members(
    lines: list[str], root: str | None = None,
) -> tuple[int, str, list[tuple[int, int]]] | str:
    """(the `checks:` line, the member indent, one span per member) or a refusal.

    One walk behind both the insertion and the removal, so the two cannot
    disagree about where a member begins and ends. ⛔ Textual and not a round
    trip: re-dumping the file would take out every comment a project wrote about
    its own facts, and the terminator its lines are written with, which is a loss
    no run reports and nobody asked for.

    ⚠️ **The member indent is read off the list and never derived from the
    key's.** A block sequence may sit at its key's own column or one in from
    it — both are the same document, and the two shapes occur in this tree — so
    an indent computed as *the key plus two* writes a member the file cannot
    parse against a list written the other way.
    """
    stated_at = _checks_key(root)
    if root is None:
        host = next(
            (i for i, line in enumerate(lines)
             if (opened := HOST.match(line)) and _value(opened.group("rest")) == ""),
            None,
        )
        if host is None:
            return "no `host:` block opens a line, so there is nowhere to register an entry."
        reading = range(host + 1, len(lines))
    else:
        inside = _root_host(lines, root)
        if isinstance(inside, str):
            return inside
        own = _child(lines, inside, "checks")
        if own is None:
            return f"`{stated_at}` is not stated, so there is nowhere to register an entry."
        if not CHECKS.match(lines[own]):
            return (f"`{stated_at}` is written with a quoted key, which this step cannot "
                    "insert into: write it as `checks:`.")
        reading = range(own, own + 1)
    for index in reading:
        line = lines[index]
        if _blank(line):
            continue
        if not line[:1].isspace():
            break
        found = CHECKS.match(line)
        if not found:
            continue
        indent: str = found.group("indent")
        rest = _value(found.group("rest"))
        if rest == "[]":
            return index, indent + "  ", []
        if rest != "":
            return (
                f"`{stated_at}` is written as {rest!r}, which this step cannot insert "
                "into. A block list, or an empty list written `[]`, are the two shapes "
                "it reads."
            )
        member: str | None = None
        spans: list[tuple[int, int]] = []
        for after in range(index + 1, len(lines)):
            following = lines[after]
            if _blank(following):
                continue
            opens = MEMBER.match(following)
            depth = _depth(following)
            if member is None:
                if opens and depth >= len(indent):
                    member = opens.group("indent")
                    spans.append((after, after))
                    continue
                if depth > len(indent):
                    return (
                        f"`{stated_at}` opens a block of keys rather than a list, which "
                        "this step cannot insert into. A block list, or an empty list "
                        "written `[]`, are the two shapes it reads."
                    )
                break
            # ⛔ A new member sits at the dash's own column; anything deeper
            # belongs to the member above it, **dash or not**. Both halves were
            # measured against a real file. A sibling key of `host:` sits at
            # the dash's column and opens no dash, which a looser test
            # swallows — the entry then lands below the list. And a member
            # whose own value is a block list carries dashes deeper than the
            # member indent, which a test keyed on *not a dash* breaks at — the
            # entry then lands between that key and its own members, and the
            # key reads as stating nothing.
            if opens and depth == len(member):
                spans.append((after, after))
                continue
            if depth > len(member):
                spans[-1] = (spans[-1][0], after)
                continue
            break
        return index, member if member is not None else indent + "  ", spans
    return "`host:` states no `checks` key, so there is nowhere to register an entry."


def _insertion(lines: list[str], root: str | None = None) -> tuple[int, str, bool] | str:
    """(the line to insert after, the member indent, whether `[]` is to be replaced)."""
    found = _members(lines, root)
    if isinstance(found, str):
        return found
    index, member, spans = found
    if not spans:
        # ⚠️ Either `checks: []`, which is replaced, or a key with nothing under
        # it — which the reader refuses as a facet, so the only file in that
        # shape is one this step is about to make loadable.
        key = CHECKS.match(lines[index])
        return index, member, key is not None and _value(key.group("rest")) == "[]"
    return spans[-1][1], member, False


def rendered_entry(entry: Block, indent: str) -> list[str]:
    """One `host.checks` member as lines, at the stated indent."""
    wrapped: list[Value] = [entry]
    dumped: str = yaml.safe_dump(
        wrapped, default_flow_style=False, sort_keys=False, allow_unicode=True,
    )
    return [indent + line if line.strip() else line for line in dumped.splitlines()]


def register(configuration: config.Config, entry: Block) -> str | None:
    """Write one entry into this project's own configuration file.

    Returns None on success, or a sentence naming why not. ⛔ The write is
    verified by loading the file again, and a file that stops loading is
    **restored** -- a configuration half-edited by an installer is a project
    whose every role then refuses, for a reason none of them can name.
    """
    path = configuration.config_path
    if path is None:
        return "this configuration came from text rather than a file, so there is nothing to write."
    # ⛔ Read and written with newline translation off, and rejoined with the
    # terminator the file already used. ⚠️ Measured: translation on,
    # `splitlines()` drops every `\r` and the rejoin writes `\n`, so a project
    # whose file is written with the other terminator has **every line** of it
    # changed by a step whose stated property is that it edits rather than
    # re-renders. The trailing newline is preserved for the same reason: a file
    # that ended without one is a byte different for a reason nothing asked for.
    with open(path, encoding="utf-8", newline="") as handle:
        before = handle.read()
    terminator = "\r\n" if "\r\n" in before else "\n"
    lines = before.splitlines()
    found = _insertion(lines, configuration.root_key)
    if isinstance(found, str):
        return found
    after, indent, replace = found
    written = list(lines)
    if replace:
        written[after] = written[after].split("checks:")[0] + "checks:"
    written[after + 1:after + 1] = rendered_entry(entry, indent)
    text = terminator.join(written)
    if before.endswith(("\n", "\r")):
        text += terminator
    return _written_back(configuration, path, before, text, entry, present=True)


def unregister(configuration: config.Config, entry: Block) -> str | None:
    """Take one entry back out of this project's own configuration file.

    ⛔ The inverse half of `register`, and it exists because without it removal
    took out one of the two things installing wrote. ⚠️ Measured: a gate turned
    off, or the plugin retired, left a `host.checks` entry naming a workflow the
    repository no longer contains — which reddens the drift gate and leaves
    every consumer of the facet waiting on a run the host will never make.

    ⚠️ **An emptied list is written `[]` and never left bare.** A key with
    nothing under it reads as `null`, which the reader refuses, so taking out
    the last member without that would hand the project a file none of its roles
    can load.
    """
    path = configuration.config_path
    if path is None:
        return "this configuration came from text rather than a file, so there is nothing to write."
    with open(path, encoding="utf-8", newline="") as handle:
        before = handle.read()
    terminator = "\r\n" if "\r\n" in before else "\n"
    lines = before.splitlines()
    found = _members(lines, configuration.root_key)
    if isinstance(found, str):
        if configuration.root_key is None:
            return found
        return (f"{found} Take the entry for `{entry.get('workflow')}` out of the list that "
                "states it by hand, once no root makes that run.")
    index, _member, spans = found
    for start, end in spans:
        block = "\n".join(line[len(_member):] for line in lines[start:end + 1])
        try:
            loaded: object = yaml.safe_load("- " + block.lstrip("- ").lstrip())
            read = as_value(loaded)
        except (yaml.YAMLError, ValueError):
            continue
        if not (isinstance(read, list) and read and read[0] == entry):
            continue
        written = lines[:start] + lines[end + 1:]
        if len(spans) == 1:
            written[index] = written[index].split("checks:")[0] + "checks: []"
        text = terminator.join(written)
        if before.endswith(("\n", "\r")):
            text += terminator
        return _written_back(configuration, path, before, text, entry, present=False)
    return (
        f"`{_checks_key(configuration.root_key)}` states no entry matching the one this "
        "artifact registered, so "
        f"there is nothing to take out: {entry}"
    )


def _reloaded(configuration: config.Config) -> config.Config:
    whole = config.load(configuration.skills_root)
    return whole if configuration.root_key is None else whole.root(configuration.root_key)


def _written_back(
    configuration: config.Config,
    path: str,
    before: str,
    text: str,
    entry: Block,
    *,
    present: bool,
) -> str | None:
    """Write the file, read it back, and restore it where the read disagrees.

    ⛔ Restored on two conditions and not one. A file that stops loading is the
    obvious half; the other is a file that loads and **does not carry the
    change** — ⚠️ measured on a configuration stating `host:` twice, where the
    textual walk takes the first block and the parser keeps the last, so the
    entry was inserted into a block the reader discards. `register` then
    reported success, `already_registered` stayed false for ever, and every
    later run appended another copy of the entry to a project's own file while
    reporting a clean install.
    """
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    try:
        reloaded = _reloaded(configuration)
    except (ConfigError, OSError) as exc:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(before)
        return f"the entry was written and the file then would not load, so it was put back: {exc}"
    if already_registered(reloaded, entry) is not present:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(before)
        return (
            "the file was edited, still loads, and does not carry the change — the "
            "block this step wrote into is not the one the parser reads, so it was "
            "put back. A configuration stating `host:` or `checks:` twice is the "
            "measured shape."
        )
    return None


# ⛔ No guard of this step's own on a workflow name the facet already states. It
# had one, and it was written because the shared reader loaded that shape; the
# reader now refuses it, so a second test here would be a second statement of one
# rule -- free to drift from it, and the drift would show up as an install the
# project's own file then refuses to load. What is left of it is `replacing`
# above, which is this step's fact rather than § 2's: that an artifact's own
# standing entry is what the write replaces.


# --- the step --------------------------------------------------------------


class _Answered(TypedDict):
    artifacts: list[Block]
    wrote: bool
    report: list[str]


class Report(_Answered, total=False):
    """What a run, a removal or a facet reading answers."""

    code_roots: list[Block]


def _state(artifact: Artifact, answer: str, path: str | None, **rest: Value) -> Block:
    return {"artifact": artifact.name, "kind": artifact.kind,
            "path": path, "answer": answer, **rest}


def _with_clone_answer(configuration: config.Config, artifact: Artifact,
                       state: Block) -> Block:
    """`state` carrying what a fresh clone would have at this artifact's place.

    ⛔ **On every answer and not only on the ones that wrote something.** A
    reader asking whether the rail is live needs this beside `unchanged` most of
    all: that answer is the one that reads as *installed and fine*, and for the
    route a repository stating nothing gets, the same file is absent the moment
    somebody clones.

    ⛔ **Added at the one exit every answer passes through**, rather than at each
    `_state` call. ⚠️ The per-call form was the first shape of this and it is the
    one that goes wrong silently: an answer added later carries no clone reading,
    and a reader cannot tell a route that could not be resolved from an arm that
    forgot to say.

    ⚠️ **Only the hook kind carries it.** A workflow lives in the tracked tree
    and the host reads it from the ref, so a clone has it by construction, and a
    key saying so on every workflow state would be noise.
    """
    if artifact.kind != HOOK:
        return state
    _where, route = hook_place(configuration.code_root)
    return {**state, "after_a_clone": after_a_clone(route)}


def one(configuration: config.Config, artifact: Artifact, *, write: bool) -> Block:
    """Bring one artifact to the state this configuration asks for.

    ⛔ The order of the tests is the rule rather than a convenience. The entry
    is validated **before** the file is written, so a shape the surface cannot
    state leaves nothing behind; the file is written before the entry is
    inserted, and a failed insertion takes the file back out again. Reversed,
    either half can leave the other's output orphaned in a repository that did
    not ask for it.

    ⛔ **And `wanted` is asked before the place is resolved.** ⚠️ Measured the
    other way round: an artifact a project explicitly does **not** want, on a
    host kind whose definitions are not files, reported *no place to write it* —
    an incompleteness, and a non-zero exit — about a gate nobody asked for.
    """
    try:
        state = _one(configuration, artifact, write=write)
    except UNREADABLE as exc:
        if configuration.root_key is None:
            raise
        state = _stopped(configuration, artifact, exc)
    return _with_clone_answer(configuration, artifact, state)


UNREADABLE = (ConfigError, OSError, UnicodeError)


def _stopped(configuration: config.Config, artifact: Artifact, exc: Exception) -> Block:
    path = place(configuration, artifact)
    return _state(artifact, UNDETERMINED, path,
                  because=f"this step stopped at {path}: {type(exc).__name__}: {exc}. Correct "
                          "what it names and run this step again")


def _one(configuration: config.Config, artifact: Artifact, *, write: bool) -> Block:
    """The answer itself, before the clone reading its caller attaches."""
    asked = artifact.wanted(configuration)
    path = place(configuration, artifact)
    if path is None:
        if not asked:
            return _state(
                artifact, UNDETERMINED, None,
                because="the project does not ask for this artifact and this step "
                        "cannot resolve where one would be, so it can say neither "
                        "that none is installed nor that one was taken out",
            )
        return _state(
            artifact, NO_PLACE, None,
            because="this host kind keeps its definitions somewhere this step cannot "
                    "write, which § 2 states as an answer rather than a gap"
            if artifact.kind == WORKFLOW else
            "git did not say where this repository's own hooks are called from, or "
            "says they are called from outside this repository",
        )

    here: str | None = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            here = handle.read()

    if not asked:
        if here is None:
            return _state(artifact, NOT_WANTED, path)
        if not _marked(here):
            return _state(artifact, OCCUPIED, path,
                          because="a file is there carrying no marker, so it is the "
                                  "project's own and is neither removed nor written over")
        if write:
            os.remove(path)
            _swept(path, artifact)
            # ⛔ The entry is found the way `standing_entry` finds one and never
            # by composing it and testing equality: that test is still in there
            # for an artifact declaring no `registers_as`, so this site loses
            # none of it while gaining the by-name lookup a withdrawn facet
            # needs.
            standing = artifact.standing_entry(configuration)
            if standing is not None:
                refusal = unregister(configuration, standing)
                if refusal is not None:
                    return _state(artifact, REMOVED, path, entry=standing,
                                  because=f"the artifact was removed and its entry was "
                                          f"not: {refusal}")
                return _state(artifact, REMOVED, path, unregistered=standing)
        return _state(artifact, REMOVED, path)

    absent = artifact.absent_values(configuration)
    if absent:
        return _state(artifact, WAITING, path, values=[*absent],
                      standing=here is not None,
                      because="the configuration asks for this artifact and states no "
                              "value for what it would say, so it is not written")

    # ⛔ Asked before the entry and the file, so a gate a checkout could not run
    # leaves nothing behind -- and a copy already standing is left as it is and
    # reported, which is the refusing property's *no partial install* rather
    # than a removal nobody asked for.
    blocked = artifact.cannot_run(configuration)
    if blocked:
        return _state(artifact, CANNOT_RUN, path, standing=here is not None,
                      because=blocked)

    entry = artifact.entry(configuration)
    # This artifact's own earlier entry, where it wrote one. ⛔ Read before the
    # pre-check and passed to it: the step's own output under its own key is what
    # it replaces, not something the reader should be shown beside the new entry.
    standing = artifact.standing_entry(configuration) if entry is not None else None
    if entry is not None:
        entry = keeping_the_reason(entry, standing)
        refusal = refuses_entry(configuration, entry, replacing=standing)
        if refusal is not None:
            return _state(artifact, UNSTATABLE, path, entry=entry, because=refusal)

    if here is not None and not _marked(here):
        return _state(artifact, OCCUPIED, path,
                      because="a file is already there carrying no marker. § 2 makes "
                              "that a stop: it is the project's own file, and a "
                              "generated artifact neither joins it nor replaces it")

    wanted_text = rendered(artifact, artifact.body(configuration))
    needs_entry = entry is not None and not already_registered(configuration, entry)
    if here == wanted_text and not needs_entry and _mode_holds(path, artifact):
        return _state(artifact, UNCHANGED, path)

    if not write:
        return _state(artifact, WRITTEN, path, dry_run=True,
                      registers=entry if needs_entry else None)

    made = _place_it(path, wanted_text, artifact)

    if needs_entry and entry is not None:
        # ⛔ An earlier entry of this artifact's comes out before the new one goes
        # in, and in that order: two entries under one workflow name are the one
        # shape § 2's key cannot be read through, so a run that appended first
        # would leave the project's own file carrying it between two writes.
        if standing is not None and standing != entry:
            refusal = unregister(configuration, standing)
            if refusal is not None:
                _put_back(path, here, made)
                return _state(artifact, UNSTATABLE, path, entry=entry,
                              because=f"the artifact was taken back out because the entry "
                                      f"it had already registered could not be replaced: "
                                      f"{refusal}")
            configuration = _reloaded(configuration)
        refusal = register(configuration, entry)
        if refusal is not None:
            _put_back(path, here, made)
            return _state(artifact, UNSTATABLE, path, entry=entry,
                          because=f"the artifact was taken back out because its entry "
                                  f"could not be registered: {refusal}")
        return _state(artifact, WRITTEN, path, registered=entry, mode=artifact.mode,
                      replaced=standing if standing != entry else None)

    return _state(artifact, WRITTEN, path, mode=artifact.mode)


def _mode_holds(path: str, artifact: Artifact) -> bool:
    """Whether the file already carries the mode this artifact states.

    ⛔ Part of what *unchanged* means, not a step after it. A file whose bytes
    match and whose mode does not is a hook git will not call, and reporting it
    unchanged would leave it that way for ever.
    """
    if artifact.mode is None:
        return True
    try:
        import stat
        return stat.S_IMODE(os.stat(path).st_mode) == artifact.mode
    except OSError:
        return False


def _place_it(path: str, text: str, artifact: Artifact) -> str | None:
    """Write the artifact where it goes, atomically. Returns any directory made.

    ⛔ Through a temporary sibling and `os.replace`, which is atomic on one file
    system. ⚠️ Measured as a truncating open: an interruption between the
    truncate and the write leaves an **unmarked** file — `_marked("")` is false
    — so from then on every run answers *a file is already there carrying no
    marker, it is the project's own* about this step's own debris, and no run
    will ever write or remove it.
    """
    directory = os.path.dirname(path)
    made = None if os.path.isdir(directory) else directory
    os.makedirs(directory, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=directory, prefix=".mjolnir-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as opened:
            opened.write(text)
        if artifact.mode is not None:
            os.chmod(temporary, artifact.mode)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.remove(temporary)
        raise
    return made


def _swept(path: str, artifact: Artifact) -> None:
    """Take the toolkit's own directory out once its last artifact has gone.

    ⛔ **Only the toolkit's own, and only when it is empty.** A workflow
    directory and a hooks directory are the *project's* -- the toolkit writes
    into them and does not own them -- so an empty one there is the project's
    to keep. The directory this kind writes into exists because the toolkit
    asked for it, and a project that stops asking for every artifact in it is
    owed the directory back: an empty directory left standing is the orphan the
    removable property is about, one level up from the file.
    """
    if artifact.kind != SCRIPT:
        return
    directory = os.path.dirname(path)
    if os.path.basename(directory) != TOOLKIT_DIRECTORY:
        return
    try:
        if not os.listdir(directory):
            os.rmdir(directory)
    except OSError:
        # Something else is in it, or it is gone already. Neither is this
        # step's to report: what it promised was the file, and the directory
        # is a courtesy it takes only where it is unambiguous.
        pass


def _put_back(path: str, here: str | None, made: str | None) -> None:
    """Undo `_place_it`, including the directory it created where it created one.

    ⚠️ The directory half is small and is the difference between *nothing left
    behind* being true and being nearly true: an install refused after creating
    the host's own directory leaves an empty one in a project that said no.
    """
    if here is None:
        os.remove(path)
    else:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(here)
    if made and os.path.isdir(made) and not os.listdir(made):
        os.rmdir(made)


def run(
    configuration: config.Config,
    artifacts: tuple[Artifact, ...] | None = None,
    *,
    write: bool,
) -> Report:
    """Every artifact brought to the state this configuration asks for.

    ⛔ The configuration is **re-read after any artifact that registered**, and
    not carried forward. ⚠️ Measured: carried forward, the second artifact of a
    run validates against a configuration missing the first's entry, so two
    artifacts registering one workflow name were both written and the file then
    carried the collision § 2 keys the facet to prevent.

    ⛔ **What the registry's order means is *install* order, so the artifacts a
    configuration no longer asks for come out in the reverse of it and before
    anything is written.** ⚠️ A registry may hold an artifact that only works
    while a sibling is there -- a workflow calling a checker is the shipped
    case -- and walking one order for both directions produces exactly the
    intermediate state the order exists to avoid: the called file gone and the
    caller still installed, which is a red check on every change rather than
    something inert. ⚠️ **The report stays in registry order** whichever order
    the acts were taken in, a reader of it reading a registry rather than a
    schedule.
    """
    members = ARTIFACTS if artifacts is None else artifacts
    wanted: list[tuple[int, Artifact]] = []
    unwanted: list[tuple[int, Artifact]] = []
    for index, artifact in enumerate(members):
        (wanted if artifact.wanted(configuration) else unwanted).append((index, artifact))
    # ⛔ Keyed by position and never by name: two members may legitimately carry
    # one name -- a fixture list does -- and a name-keyed answer would report
    # one artifact's state twice while losing the other's.
    by_position: dict[int, Block] = {}
    for index, artifact in list(reversed(unwanted)) + wanted:
        state = one(configuration, artifact, write=write)
        by_position[index] = state
        if write and state.get("registered") is not None:
            try:
                configuration = _reloaded(configuration)
            except (ConfigError, OSError):
                # The write was already verified by a load inside `register`, so
                # a failure here is the file having moved under the run. Leave
                # the configuration as it stands rather than guessing.
                pass
    states = [by_position[index] for index in range(len(members))]
    report: list[str] = []
    if not members:
        report.append(
            "No artifact is registered, so this step wrote nothing and holds nothing. "
            "That is the registry being empty rather than the install being complete."
        )
    for state in states:
        if state["answer"] in INCOMPLETE:
            report.append(
                f"{state['artifact']}: {state['answer']} — {state.get('because', '')}".strip()
            )
    return {"artifacts": states, "wrote": write, "report": report}


def removal(
    configuration: config.Config,
    artifacts: tuple[Artifact, ...] | None = None,
    *,
    write: bool,
) -> Report:
    """Take out every artifact carrying the marker, and its entry, and nothing else.

    ⛔ **Two things installing wrote, so two things removal takes out.** ⚠️
    Measured with only the file: a retired plugin left a `host.checks` entry
    naming a workflow the repository no longer contains, which reddens the drift
    gate and leaves every consumer of the facet waiting on a run the host will
    never make.

    ⛔ **And a place that cannot be resolved is not *nothing is there*.** ⚠️
    Measured as `not wanted`, which is no incompleteness, so this step exited
    green with a marked artifact still installed in a tree it could not look at.

    ⛔ **The registry is walked in the reverse of its install order**, for the
    reason `run` above states: an artifact that only works while a sibling is
    there comes out before that sibling, never after it. ⚠️ The report is still
    in registry order, as it is there.
    """
    members = ARTIFACTS if artifacts is None else artifacts
    by_position: dict[int, Block] = {}

    def answered(index: int, state: Block) -> None:
        # ⛔ The same one exit `one` above routes its answers through, so the
        # removal path carries the clone reading too: an adopter asking what a
        # fresh clone has is asking it most often while taking the toolkit out.
        by_position[index] = _with_clone_answer(configuration, members[index], state)

    def take(index: int, artifact: Artifact) -> None:
        nonlocal configuration
        path = place(configuration, artifact)
        if path is None:
            answered(index, _state(
                artifact, UNDETERMINED, None,
                because="this step cannot resolve where this artifact would be, so it "
                        "can say neither that none is installed nor that one was taken "
                        "out",
            ))
            return
        if not os.path.exists(path):
            answered(index, _state(artifact, NOT_WANTED, path))
            return
        with open(path, encoding="utf-8") as handle:
            here = handle.read()
        if not _marked(here):
            answered(index, _state(
                artifact, OCCUPIED, path,
                because="a file is there carrying no marker, so it is the project's own "
                        "and this step does not remove it",
            ))
            return
        standing = artifact.standing_entry(configuration)
        if not write:
            answered(index, _state(artifact, REMOVED, path, dry_run=True,
                                   unregisters=standing))
            return
        os.remove(path)
        _swept(path, artifact)
        if standing is not None:
            refusal = unregister(configuration, standing)
            if refusal is not None:
                answered(index, _state(
                    artifact, REMOVED, path, entry=standing,
                    because=f"the artifact was removed and its entry was not: {refusal}",
                ))
                return
            configuration = _reloaded(configuration)
            answered(index, _state(artifact, REMOVED, path, unregistered=standing))
            return
        answered(index, _state(artifact, REMOVED, path))

    for index, artifact in reversed(list(enumerate(members))):
        try:
            take(index, artifact)
        except UNREADABLE as exc:
            if configuration.root_key is None:
                raise
            answered(index, _stopped(configuration, artifact, exc))
    states = [by_position[index] for index in range(len(members))]
    report = [
        f"{state['artifact']}: {state['answer']} — {state.get('because', '')}".strip()
        for state in states if state["answer"] in INCOMPLETE
    ]
    if not members:
        report.append("No artifact is registered, so there was nothing to take out.")
    return {"artifacts": states, "wrote": write, "report": report}


def facet(configuration: config.Config,
          artifacts: tuple[Artifact, ...] | None = None) -> Report:
    """What each artifact's state is, writing nothing."""
    return run(configuration, artifacts, write=False)


def _root_problem(name: str, view: config.Config) -> str | None:
    where, key = view.code_root, f"`roots.code.{name}.path`"
    if shutil.which("git") is None:
        return f"git could not be run, so nothing says what {where} is: install git."
    done = subprocess.run(
        ["git", "-C", where, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
        check=False, env={**os.environ, "LC_ALL": "C"},
    )
    top = done.stdout.strip()
    if done.returncode != 0 and "not a git repository" in done.stderr:
        return (f"{where} is not a git repository: make it one, or point {key} at the "
                "repository this root is.")
    if done.returncode != 0 or not top:
        said = " ".join(done.stderr.split()) or f"it exited {done.returncode}"
        return (f"git could not say which repository {where} is in: {said}. Correct what git "
                "names and run this step again.")
    if not os.path.samefile(top, where):
        return (f"{where} is not a git repository of its own and lies inside {top}: make it "
                f"one, or point {key} at the top of the repository this root is.")
    return None


def _shared_hooks(whole: config.Config, name: str) -> str | None:
    where, route = hook_place(whole.root(name).code_root)
    if where is None or route != STATED:
        return None
    try:
        holder = whole.standing_in(where).root_key
    except ConfigError:
        return None
    if holder == name:
        return None
    return (f"`core.hooksPath` of the root `{name}` names {where}, which is in the root "
            f"`{holder}`: point it at a directory of `{name}`, or unset it.")


def _roots_with_suite(whole: config.Config) -> list[str]:
    suite = str(as_block(whole.get("e2e_register")).get("suite") or "").strip().strip("/")
    return [name for name in whole.root_keys
            if suite and os.path.isdir(os.path.join(whole.root(name).code_root, suite))]


def _artifacts_for(whole: config.Config, name: str) -> tuple[tuple[Artifact, ...], str | None]:
    if as_block(whole.get("e2e_register")).get("carrier") != "file":
        return ARTIFACTS, None
    holding = _roots_with_suite(whole)
    if name in holding:
        return ARTIFACTS, None
    members: list[Artifact] = []
    for artifact in ARTIFACTS:
        if artifact.name.startswith("e2e_register-"):
            artifact = copy.copy(artifact)
            if holding:
                artifact._wanted = lambda _c: False
            else:
                artifact._cannot_run = lambda _c: (
                    "no code root holds the directory `e2e_register.suite` names, so no root "
                    "is the one this gate belongs to")
        members.append(artifact)
    return tuple(members), (
        f"the end-to-end register gate belongs to {', '.join(f'`{one}`' for one in holding)}, "
        "which holds the suite" if holding else None)


def _one_of_several(whole: config.Config, name: str, *, removing: bool, write: bool) -> Report:
    view = whole.root(name)
    members, said = (ARTIFACTS, None) if removing else _artifacts_for(whole, name)
    shared = _shared_hooks(whole, name)
    settled = [index for index, artifact in enumerate(members)
               if shared is not None and artifact.kind == HOOK]
    rest = tuple(artifact for index, artifact in enumerate(members) if index not in settled)
    answer = (removal if removing else run)(view, rest, write=write)
    for index in settled:
        answer["artifacts"].insert(index, _with_clone_answer(
            view, members[index], _state(members[index], NO_PLACE, None, because=shared)))
        answer["report"].append(f"{members[index].name}: {NO_PLACE} — {shared}")
    if said is not None:
        answer["report"].append(said)
    return answer


def _half_removed(state: Block) -> bool:
    return state["answer"] == REMOVED and "because" in state


def each_root(whole: config.Config, *, removing: bool, write: bool) -> Report:
    out: Report = {"artifacts": [], "wrote": write, "report": [], "code_roots": []}
    for name in whole.root_keys:
        where = whole.root(name).code_root
        try:
            if write:
                whole = config.load(whole.skills_root)
            because = _root_problem(name, whole.root(name))
            if because is None:
                answer = _one_of_several(whole, name, removing=removing, write=write)
                out["artifacts"] += [{"root": name, **state} for state in answer["artifacts"]]
                out["report"] += [f"{name}: {said}" for said in answer["report"]]
                out["report"] += [f"{name}: {state['artifact']}: {state['because']}"
                                  for state in answer["artifacts"] if _half_removed(state)]
        except UNREADABLE as exc:
            because = f"the pass over this root stopped before its end: {exc}"
        if because is not None:
            out["report"].append(f"{name}: not looked at — {because}")
        state: Block = {"root": name, "path": where, "looked_at": because is None}
        if because is not None:
            state["because"] = because
        out["code_roots"].append(state)
    return out


# --- the self-test ---------------------------------------------------------


A_TITLE_FORM: Block = {
    "reference": f"[A-KEY-{config.PLACEHOLDER}]",
    "repeated": True,
    "into": ["release/*"],
}

# The same facet with `into` stating every pull request, which is the arm where a
# generated gate carries no `branches:` filter at all.
EVERY_PULL_REQUEST: Block = {**A_TITLE_FORM, "into": [config.ANY_REF]}

A_RUNNER: Block = {
    "label": "a-runner-label",
    "concurrent_jobs": 1,
    "budget_minutes": 45,
    "supersedes": "a-supersession-group",
}

# The same runner retiring an older run per workflow and per pull request (§ 2).
A_PER_PULL_REQUEST_RUNNER: Block = {**A_RUNNER, "supersedes": {"per": "pull_request"}}

# Hand-written workflows for the per-pull-request group, each filtered on paths
# for its pull requests and startable by hand.
HAND_WRITTEN: tuple[tuple[str, str, str], ...] = (
    ("part-one.yml", "Part one", "part-one/**"),
    ("part-two.yml", "Part two", "part-two/**"),
    ("part-three.yml", "Part three", "part-three/**"),
    ("prettier.yml", "Prettier", "web/**"),
    ("readme.yml", "README", "README.md"),
)


def _hand_written_workflow(name: str, glob: str, group: str) -> str:
    """One of `HAND_WRITTEN` as its project writes it, in the per-pull-request group."""
    job = name.lower().replace(" ", "-")
    return (
        f"name: {name}\n"
        "on:\n"
        "  pull_request:\n"
        f"    paths: ['{glob}']\n"
        "  workflow_dispatch:\n"
        "permissions:\n"
        "  contents: read\n"
        "concurrency:\n"
        f"  group: {group}\n"
        "  cancel-in-progress: true\n"
        "jobs:\n"
        f"  {job}:\n"
        f"    runs-on: {A_RUNNER['label']}\n"
        f"    timeout-minutes: {A_RUNNER['budget_minutes']}\n"
        "    steps:\n"
        f"      - run: the-{job}-command\n"
    )


def _hand_written_entry(name: str, glob: str) -> Block:
    """The `host.checks` entry stating one of `HAND_WRITTEN` as its file does."""
    return {"workflow": name, "mirrors": f"the-{name.lower().replace(' ', '-')}-command",
            "triggers": ["pull_request -> *", "workflow_dispatch -> *"], "paths": [glob]}


def _a_project(tmp: str, checks: Sequence[Value] | None = None, title: Block | None = None,
               runner: Block | None = None, facets: Block | None = None) -> config.Config:
    """A loadable configuration in a tree of its own.

    Built from an example rather than written here, for the reason the sibling
    consumer's fixtures are: a planted configuration the reader beside this
    module would refuse makes every answer below an answer about nothing.

    ⛔ **And a git repository, because the live registry holds a hook.** ⚠️
    Measured as a plain directory, which is what it was until the rail was
    registered: every arm running the whole registry reported *no place to write
    it* for the rail and the run exited non-zero -- an incompleteness about the
    fixture rather than about the step. ⚠️ **Whether git answered is asserted by
    the arm beside the precondition** and not swallowed here, `_a_repository`
    stating why.
    """
    with open(os.path.join(config.EXAMPLES, "github-issues.yaml"), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    data["roots"] = {"code": "."}
    host = as_block(data.setdefault("host", {}))
    host["kind"] = "github"
    host["checks"] = [] if checks is None else list(checks)
    # ⚠️ Each is popped rather than left as the example wrote it, so an arm asking
    # for the absent case gets one whichever example this fixture is built from.
    host.pop("pull_request_title", None)
    host.pop("runner", None)
    if title is not None:
        host["pull_request_title"] = title
    if runner is not None:
        host["runner"] = runner
    # § 17 refuses a local check the host already runs, and a fixture colliding
    # with one would be refused by the reader rather than answered here.
    data["checks_local"] = []
    # ⚠️ Every facet a gate turns on is stated absent unless the arm states it, so
    # an arm about another artifact is not also an arm about these -- and the
    # example the fixture is built from is free to carry either facet.
    for gate in FACET_GATES:
        data[gate.facet] = {"carrier": "none", "absent_reason": "Not this arm's subject."}
    config.as_block(data["test_tiers"]).pop("at_release", None)
    data.update(facets or {})
    os.makedirs(os.path.join(tmp, ".claude"), exist_ok=True)
    with open(os.path.join(tmp, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
        handle.write(_dumped(data))
    _a_repository(tmp)
    return config.load(tmp)


# Each facet gate's fixture facet, and a string only that facet carries. ⛔ Taken
# from the carriers' own fixtures rather than written here, so the rendered copy
# an arm runs in a bare checkout is held to the tree that carrier's suite builds.
_E2E_FACET: object = check_e2e_register._a_subject().facet
_A_FACET: Block = {
    "documents": {
        "carrier": "list",
        "files": ["*.md", "docs/**/*.md"],
        "entry_points": ["README.md"],
        "graph": [
            {"document": "README.md", "may_name": ["docs/a-document.md"], "derived_from": []},
            {"document": "docs/a-document.md", "may_name": [], "derived_from": []},
        ],
        "forbidden": [],
        "quoted": [],
    },
    "e2e_register": as_block(as_value(_E2E_FACET)),
}
_A_FACET_MARK = {
    "documents": "docs/a-document.md",
    "e2e_register": str(as_block(_A_FACET["e2e_register"])["register"]),
}


def _imports_of(text: str) -> set[str]:
    """Every top-level module this source imports, by name."""
    import ast
    found: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def _isolated(script: str, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run a rendered copy as a host would: isolated, from elsewhere, with a bare env.

    ⛔ `-I` keeps the script's own directory and every user path off `sys.path`,
    and the environment carries nothing but what a runner always has -- so a
    copy that reached for the toolkit, the configuration or a variable the event
    does not state fails here rather than on an adopter's first pull request.
    """
    env = {key: os.environ[key] for key in ("PATH", "HOME") if key in os.environ}
    env.update(extra or {})
    return subprocess.run([sys.executable, "-I", script], cwd=tempfile.gettempdir(),
                          env=env, capture_output=True, text=True, check=False)


def _a_gate(
    *,
    name: str = "a-fixture-gate",
    leaf: str = "a-fixture-gate.yml",
    needs: tuple[str, ...] = (),
    wanted: Callable[[config.Config], bool] | None = None,
    entry: Callable[[config.Config], Block | None] | None = None,
    registers_as: str | None = None,
) -> Artifact:
    """A fixture artifact of the workflow kind.

    ⚠️ Fixture data and not a gate this module knows about: the gates are their
    own work items, and the registry above is empty for exactly that reason.
    """
    return Artifact(
        name, WORKFLOW, leaf, needs=needs, wanted=wanted, entry=entry,
        registers_as=registers_as,
        body=lambda _c: "name: A fixture gate\non:\n  pull_request:\n",
    )


def _a_rail() -> Artifact:
    """A fixture artifact of the hook kind, with a shebang."""
    return Artifact("a-fixture-rail", HOOK, "a-fixture-rail",
                    body=lambda _c: "#!/bin/sh\nexit 0\n")


def _registered(name: str) -> Artifact:
    """The live registry's member under this name.

    ⛔ By name and never by position. The registry is the one place a new
    artifact lands, so an arm indexing into it reads whichever artifact the
    next item happens to append before it -- and the failure is silent, the
    suite asserting a workflow's properties against a script.
    """
    for artifact in ARTIFACTS:
        if artifact.name == name:
            return artifact
    raise AssertionError(
        f"no artifact named {name!r} is registered; the registry states "
        f"{[artifact.name for artifact in ARTIFACTS]}"
    )


def _answers_of(report: Report) -> dict[str, Block]:
    """A report's artifact states, keyed by the name each was registered under."""
    return {as_text(state["artifact"]): state for state in report["artifacts"]}


def _answer_of(answers: dict[str, Block], name: str) -> Value:
    """One artifact's answer out of those, by name and tolerantly.

    ⛔ Tolerant because an arm reading a name nothing registered has to
    **report** rather than raise. ⚠️ Measured: a mistyped member of the carrier
    list below came back as a `KeyError` out of the first arm that indexed it —
    a traceback, which is the one answer a check may not give, and which leaves
    every arm after it unrun. What names the mistake is the precondition beside
    the arms; what keeps it a verdict is this.
    """
    return answers.get(name, {}).get("answer")


def _a_repository(root: str) -> bool:
    """Make the fixture tree a git repository, since a hook needs one to live in.

    ⚠️ **git on `PATH` is a precondition this run does not check for itself**,
    which is why the arm that uses this asserts the directory was *established*
    before it asserts anything about a file in it: read as a skip, a missing git
    would turn the whole hook half of this suite green while holding nothing.
    """
    try:
        done = subprocess.run(
            ["git", "init", "--quiet", root],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return False
    return done.returncode == 0


AN_ENTRY: Block = {
    "workflow": "A fixture gate",
    "mirrors": "a-fixture-command",
    "triggers": "pull_request -> *",
}

# A shape § 2 refuses: `mirrors` beside `jobs`. ⛔ Refused by the reader and not
# by anything here, which is what the plant using it asserts.
A_REFUSED_ENTRY: Block = {
    "workflow": "A fixture gate",
    "mirrors": "a-fixture-command",
    "jobs": [{"job": "a-job", "mirrors": "another-fixture-command"}],
    "triggers": "pull_request -> *",
}


# The surface, read by one arm below for the shape its own § 2 example block is
# written in. ⛔ Read from the reader's constant rather than joined here, so a
# move of the file is one statement and not two.
SURFACE_BLOCK = config.SURFACE


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _file(configuration: config.Config) -> str:
    """The file a fixture configuration was read from; every fixture has one."""
    return configuration.config_path or ""


def _checks(configuration: config.Config) -> list[Value]:
    """The `host.checks` this configuration states, as a list."""
    return as_list(configuration.get("host.checks"))


def _loaded(text: str) -> Value:
    """A YAML text parsed into a `Value`."""
    loaded: object = yaml.safe_load(text)
    return as_value(loaded)


def _parsed(text: str) -> Block:
    """A YAML mapping parsed into a `Block`; anything else reads as an empty one."""
    return as_block(_loaded(text))


def _dumped(value: Value) -> str:
    """`value` written as YAML, the way every fixture here writes a configuration."""
    written: str = yaml.safe_dump(value, allow_unicode=True)
    return written


def _several_roots(tmp: str, paths: dict[str, str] | None = None,
                   plain: Sequence[str] = (), change: Callable[[Block], None] | None = None,
                   ) -> dict[str, str]:
    import _planted_configs  # noqa: PLC0415

    data = as_block(copy.deepcopy(as_value(_planted_configs._a_collection_example())))
    code = as_block(as_block(data["roots"])["code"])
    where: dict[str, str] = {}
    for name, stated in (paths or {"app": "app", "site": "site"}).items():
        entry = as_block(code[name])
        entry["path"] = stated
        where[name] = os.path.normpath(os.path.join(tmp, stated))
        os.makedirs(where[name], exist_ok=True)
        for command_root in as_block(entry.get("command_roots")).values():
            if "path" in as_block(command_root):
                as_block(command_root)["path"] = "a-package"
                os.makedirs(os.path.join(where[name], "a-package"), exist_ok=True)
    data["checks_local"] = []
    data["body_sections"] = [{
        "heading": "A stated section", "read_by": "whoever reads it",
        "nothing_needed": "Nothing.", "when": "before", "answered_by": "human"}]
    for gate in FACET_GATES:
        data[gate.facet] = {"carrier": "none", "absent_reason": "Not this arm's subject."}
    as_block(data["test_tiers"]).pop("at_release", None)
    if change is not None:
        change(data)
    os.makedirs(os.path.join(tmp, ".claude"), exist_ok=True)
    with open(os.path.join(tmp, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
        handle.write(_dumped(data))
    for name, root in where.items():
        if name not in plain:
            _a_repository(root)
    return where


def _through_main(*arguments: str) -> tuple[int | str, Report]:
    import contextlib  # noqa: PLC0415
    import io  # noqa: PLC0415

    empty: Report = {"artifacts": [], "wrote": False, "report": []}
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = main(list(arguments))
        answered: Report = json.loads(said.getvalue())
    except Exception as exc:                     # noqa: BLE001 - a traceback is a failed arm
        return f"{type(exc).__name__}: {exc} {said.getvalue()[:400]}", empty
    return code, answered


def _held(tmp: str) -> dict[str, str]:
    return {
        os.path.relpath(os.path.join(at, leaf), tmp): _read(os.path.join(at, leaf))
        for at, _dirs, leaves in os.walk(tmp) for leaf in leaves
        if ".git" not in at.split(os.sep) or os.path.basename(at) == "hooks"
    }


def _under(report: Report, root: str) -> dict[str, Block]:
    return {as_text(state["artifact"]): state for state in report["artifacts"]
            if state.get("root") == root}


def _looked_at(report: Report) -> dict[str, bool]:
    return {as_text(one["root"]): one["looked_at"] is True
            for one in report.get("code_roots", [])}


def _listed(tmp: str, root: str) -> set[str]:
    return {as_text(entry.get("workflow")) for entry in as_blocks(
        config.load(tmp).root(root).get("host.checks"))}


class _Check(Protocol):
    def __call__(self, label: str, condition: bool, detail: str = "") -> None: ...


def _several_root_arms(check: _Check) -> None:
    print()
    print("a project with several code roots is answered root by root")
    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp)
        its_own = os.path.join(where["app"], check_host_checks.DEFINITIONS["github"].directory,
                               "its-own.yml")
        os.makedirs(os.path.dirname(its_own))
        with open(its_own, "w", encoding="utf-8") as handle:
            handle.write("name: Its own\n")
        before = _held(tmp)
        code, answer = _through_main("install", "--skills-root", tmp, "--dry-run")
        check("a dry run answers every artifact for each root by its name, and exits zero",
              code == 0 and _looked_at(answer) == {"app": True, "site": True}
              and all(len(_under(answer, name)) == len(ARTIFACTS) for name in where),
              f"{code} {answer}")
        check("and writes nothing in either root or the configuration", _held(tmp) == before)
        code, answer = _through_main("--skills-root", tmp)
        check("the reading with no subcommand answers both and writes nothing",
              code == 0 and len(_looked_at(answer)) == 2 and _held(tmp) == before,
              f"{code} {answer}")
        gates = {BODY_GATE_WORKFLOW, TITLE_GATE_WORKFLOW}
        code, answer = _through_main("install", "--skills-root", tmp)
        placed = {name: [as_text(state["path"]) for state in _under(answer, name).values()
                         if state["answer"] == WRITTEN] for name in where}
        check("an install writes each root the files answered under its name",
              code == 0 and all(
                  len(paths) == 4 and all(
                      os.path.isfile(one) and one.startswith(where[name] + os.sep)
                      for one in paths)
                  for name, paths in placed.items()), f"{code} {answer}")
        check("and nothing else in either root",
              {os.path.join(tmp, one) for one in set(_held(tmp)) - set(before)}
              == {one for paths in placed.values() for one in paths})
        check("each root's own list carries its gates",
              all(gates <= _listed(tmp, name) for name in where)
              and "Web checks" not in _listed(tmp, "site")
              and "Build" not in _listed(tmp, "app"), str([_listed(tmp, n) for n in where]))
        now = iter(_held(tmp)[config.CONFIG_PATH].splitlines())
        check("and every line the configuration had is still there, in order",
              all(line in now for line in before[config.CONFIG_PATH].splitlines()))
        installed = _held(tmp)
        code, answer = _through_main("install", "--skills-root", tmp)
        check("a second install changes no byte", code == 0 and _held(tmp) == installed,
              f"{code} {answer}")
        code, answer = _through_main("remove", "--skills-root", tmp, "--dry-run")
        check("a dry run of the remove answers both roots and changes nothing",
              code == 0 and _held(tmp) == installed and all(
                  _answer_of(_under(answer, name), "body-sections-gate") == REMOVED
                  for name in where), f"{code} {answer}")
        code, answer = _through_main("remove", "--skills-root", tmp)
        check("a remove takes out both roots' files and entries, and leaves the project's own",
              code == 0 and _held(tmp) == before and os.path.isfile(its_own),
              f"{code} {answer}")

    ways: list[list[str]] = [["install", "--dry-run"], ["install"], ["remove"]]
    for asked in ways:
        with tempfile.TemporaryDirectory() as raw:
            tmp = os.path.realpath(raw)
            where = _several_roots(tmp, plain=("site",))
            code, answer = _through_main(asked[0], "--skills-root", tmp, *asked[1:])
            check(f"{' '.join(asked)}: a root that is no repository is named, and the other "
                  "still answered",
                  code == 1 and _looked_at(answer) == {"app": True, "site": False}
                  and len(_under(answer, "app")) == len(ARTIFACTS)
                  and any(said.startswith("site: ") and "not a git repository" in said
                          and "`roots.code.site.path`" in said for said in answer["report"])
                  and not os.listdir(where["site"]), f"{code} {answer}")
    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        _several_roots(tmp, plain=("app", "site"))
        code, answer = _through_main("install", "--skills-root", tmp, "--dry-run")
        check("where no root could be looked at, the exit is not a success",
              code == 1 and _looked_at(answer) == {"app": False, "site": False}
              and not answer["artifacts"], f"{code} {answer}")
    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp, paths={"site": "site", "app": "."}, plain=("site",))
        code, answer = _through_main("install", "--skills-root", tmp)
        check("a directory inside another root gets nothing and is said to be no repository "
              "of its own",
              code == 1 and not os.listdir(where["site"])
              and _looked_at(answer) == {"app": True, "site": False}
              and any("site: " in said and "of its own" in said for said in answer["report"]),
              f"{code} {answer}")

    for step in ("install", "remove"):
        with tempfile.TemporaryDirectory() as raw:
            tmp = os.path.realpath(raw)
            where = _several_roots(tmp)
            theirs = os.path.join(where["app"], "hooks")
            os.makedirs(theirs)
            standing = os.path.join(theirs, RAIL_LEAF)
            if step == "remove":
                with open(standing, "w", encoding="utf-8") as handle:
                    handle.write(rendered(_registered("attribution-rail"), "#!/bin/sh\n"))
            subprocess.run(["git", "-C", where["site"], "config", "core.hooksPath", theirs],
                           check=True)
            code, answer = _through_main(step, "--skills-root", tmp)
            rail_said = _under(answer, "site").get("attribution-rail", {})
            check(f"{step}: a hooks path into another root is refused by both names",
                  code == 1 and rail_said.get("answer") == NO_PLACE
                  and "`app`" in str(rail_said.get("because"))
                  and "`site`" in str(rail_said.get("because"))
                  and os.path.isfile(standing) is (step == "remove"), f"{code} {answer}")

    def shares_a_list(data: Block) -> None:
        site = as_block(as_block(as_block(data["roots"])["code"])["site"])
        as_block(data["host"])["checks"] = as_block(site["host"]).pop("checks")

    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp, change=shares_a_list)
        code, answer = _through_main("install", "--skills-root", tmp)
        refused = _under(answer, "site").get("body-sections-gate", {})
        check("a root stating no list of its own gets no gate and is told which key to write",
              code == 1 and refused.get("answer") == UNSTATABLE
              and "`roots.code.site.host.checks`" in str(refused.get("because"))
              and not os.path.exists(os.path.join(
                  where["site"], check_host_checks.DEFINITIONS["github"].directory))
              and _listed(tmp, "site") == {"Build"}
              and gates <= _listed(tmp, "app"), f"{code} {answer}")

    def with_a_register(data: Block) -> None:
        data["e2e_register"] = dict(as_block(_A_FACET["e2e_register"]))

    for holder in ("site", None):
        with tempfile.TemporaryDirectory() as raw:
            tmp = os.path.realpath(raw)
            where = _several_roots(tmp, change=with_a_register)
            if holder is not None:
                os.makedirs(os.path.join(
                    where[holder], str(as_block(_A_FACET["e2e_register"])["suite"])))
            code, answer = _through_main("install", "--skills-root", tmp)
            said_of = {name: _answer_of(_under(answer, name), "e2e_register-gate")
                       for name in where}
            if holder is not None:
                check("the register gate goes only to the root that holds the suite",
                      code == 0 and said_of == {"app": NOT_WANTED, "site": WRITTEN}
                      and any(said.startswith("app: ") and "`site`" in said
                              for said in answer["report"]), f"{code} {answer}")
            else:
                check("and is refused by its setting where no root holds it",
                      code == 1 and set(said_of.values()) == {CANNOT_RUN}
                      and any("`e2e_register.suite`" in said for said in answer["report"]),
                      f"{code} {answer}")

    def was_one_root(data: Block) -> None:
        shares_a_list(data)
        host = as_block(data["host"])
        host["checks"] = [*as_list(host["checks"]), {
            "workflow": BODY_GATE_WORKFLOW, "mirrors": BODY_GATE_COMMAND,
            "triggers": BODY_GATE_TRIGGER}]

    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp, change=was_one_root)
        code, answer = _through_main("install", "--skills-root", tmp)
        refused = _under(answer, "site").get("body-sections-gate", {})
        check("a gate the shared list already states is still not written in a root with no "
              "list of its own",
              code == 1 and refused.get("answer") == UNSTATABLE
              and "`roots.code.site.host.checks`" in str(refused.get("because")),
              f"{code} {answer}")
        standing = as_text(refused.get("path"))
        os.makedirs(os.path.dirname(standing), exist_ok=True)
        with open(standing, "w", encoding="utf-8") as handle:
            handle.write(rendered(_registered("body-sections-gate"), "name: x\n"))
        code, answer = _through_main("remove", "--skills-root", tmp)
        check("and a remove that leaves the shared entry behind says so and exits non-zero",
              code == 1 and not os.path.exists(standing)
              and any(said.startswith("site: body-sections-gate: ") and "by hand" in said
                      for said in answer["report"]), f"{code} {answer}")

    for step in ("install", "remove"):
        with tempfile.TemporaryDirectory() as raw:
            tmp = os.path.realpath(raw)
            where = _several_roots(tmp)
            its_hook = os.path.join(where["site"], ".git", "hooks", RAIL_LEAF)
            os.makedirs(os.path.dirname(its_hook), exist_ok=True)
            with open(its_hook, "wb") as binary:
                binary.write(b"#!/bin/sh\n# caf\xe9\n")
            code, answer = _through_main(step, "--skills-root", tmp)
            its_rail = _under(answer, "site").get("attribution-rail", {})
            check(f"{step}: a file that is not text is named, and every other answer kept",
                  code == 1 and its_rail.get("answer") == UNDETERMINED
                  and its_hook in str(its_rail.get("because"))
                  and all(len(_under(answer, name)) == len(ARTIFACTS) for name in where),
                  f"{code} {answer}")
    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp)
        with open(os.path.join(where["site"], TOOLKIT_DIRECTORY), "w", encoding="utf-8"):
            pass
        code, answer = _through_main("install", "--skills-root", tmp)
        its_states = _under(answer, "site")
        check("a write that fails part way keeps what the root already got in the answer",
              code == 1 and _answer_of(its_states, "attribution-rail") == WRITTEN
              and _answer_of(its_states, "body-sections-checker") == UNDETERMINED,
              f"{code} {answer}")
    with tempfile.TemporaryDirectory() as raw:
        tmp = os.path.realpath(raw)
        where = _several_roots(tmp)
        with open(os.path.join(where["site"], ".git", "config"), "a", encoding="utf-8") as handle:
            handle.write("[broken\n")
        code, answer = _through_main("install", "--skills-root", tmp, "--dry-run")
        check("a repository git refuses to read is not called no repository",
              code == 1 and _looked_at(answer) == {"app": True, "site": False}
              and any(said.startswith("site: ") and "git could not say" in said
                      for said in answer["report"]), f"{code} {answer}")

    quoted = _members(["roots:", "  code:", "    a:", "      host:", '        "checks": []'], "a")
    check("a quoted `checks` key is refused by the root's own key",
          "`roots.code.a.host.checks`" in str(quoted) and "quoted" in str(quoted), str(quoted))

    a_file = ["roots:", "  code:", "    \"a root\":  # quoted", "# flush left", "      path: x",
              "      host:", "        runs:", "          checks: 1", "        checks: []",
              "host:", "  checks:", "    - workflow: Shared"]
    check("a root's list is found under its own name, quoted and commented",
          _members(a_file, "a root") == (8, "          ", []), str(_members(a_file, "a root")))
    check("and the shared list is still what a project with one root reads",
          _members(a_file) == (10, "    ", [(11, 11)]), str(_members(a_file)))
    check("a block in flow form is refused by the root's own key",
          "`roots.code.a.host.checks`" in str(_members(
              ["roots:", "  code:", "    a: {path: x}"], "a")))

    with tempfile.TemporaryDirectory() as as_a_path, \
            tempfile.TemporaryDirectory() as as_a_collection:
        _a_project(as_a_path)
        collected = _a_project(as_a_collection)
        as_block(collected.data["roots"])["code"] = {"app": {"path": "."}}
        with open(as_text(collected.config_path), "w", encoding="utf-8") as handle:
            handle.write(_dumped(collected.data))
        for form, one_root in (("a path", as_a_path), ("a collection", as_a_collection)):
            code, answer = _through_main("install", "--skills-root", one_root, "--dry-run")
            check(f"one root stated as {form} is answered with no root named",
                  isinstance(code, int) and len(answer["artifacts"]) == len(ARTIFACTS)
                  and "code_roots" not in answer
                  and not any("root" in state for state in answer["artifacts"]),
                  f"{code} {answer}")


def _on(document: Block) -> Block:
    """A workflow's event block, under the key YAML reads `on:` as or under `on` itself.

    ⛔ A bare `on:` is read as the boolean true, so the key is matched by how it
    prints: a mapping's keys are typed as text here, and a boolean key is not.
    """
    keyed = {str(key): value for key, value in document.items()}
    return as_block(keyed["True"] if "True" in keyed else keyed.get("on"))


# What reading from whoever is running the step looks like, as names rather
# than as text. ⛔ Each is matched against a parsed call or attribute, so this
# tuple is data the parser never sees as either -- which is what keeps the arm
# below from finding its own list.
ASKING = ("input", "getpass", "raw_input")
A_STREAM = ("stdin",)


def _asks(source: str) -> list[str]:
    """Every place this source reads from whoever ran it, by name.

    ⚠️ **What it does not reach, stated rather than left to read as covered**: a
    question *delegated* to another module. It reads this module's own source and
    matches a bare call or an attribute by name, so `somewhere.ask(...)` or a
    read of file descriptor zero through `os.read` is invisible to it. The
    direct forms are held; the indirect ones are a reader's.
    """
    import ast

    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in ASKING:
            found.append(node.func.id)
        if isinstance(node, ast.Attribute) and node.attr in (*A_STREAM, *ASKING):
            found.append(node.attr)
    return sorted(set(found))


def _reads_definitions(source: str) -> bool:
    """Whether this source actually reads the sibling module's host fact.

    ⛔ Read as a tree. ⚠️ Measured as `"check_host_checks.DEFINITIONS" in own`:
    the assertion has to write the name down in order to look for it, so the
    conjunct was true however the module behaved — the same self-match the
    directory half of the arm had already been corrected for, left standing in
    the clause beside it.
    """
    import ast

    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Attribute) and node.attr == "DEFINITIONS"
                and isinstance(node.value, ast.Name)
                and node.value.id == check_host_checks.__name__.rsplit(".", 1)[-1]):
            return True
    return False


def _spells_in_source(source: str, values: Iterable[str]) -> list[str]:
    """Any of `values` this source writes into a string literal of its own.

    ⛔ Read as a tree rather than matched in the text, for the reason `_spells`
    below is: an arm that has to write down what it forbids finds its own list.
    What it is for is the acceptance this module's one registered gate carries —
    a generated file holding no literal the configuration does not state.
    """
    import ast

    literals = {
        node.value for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    return sorted({
        value for value in values
        if any(value in literal for literal in literals)
    })


def _as_the_host_would(document: Value, job: str, title: str) -> int | None:
    """Run a generated job's one step as a shell, with the title in the environment.

    ⛔ The step's own script and its own `env`, read out of the file rather than
    retyped: what this asserts is the **gate**, and a reimplementation of its
    logic here would be a second gate passing while the generated one refused.
    ⚠️ The host's own expression is substituted the way the host substitutes it —
    into the environment and never into the script — which is also the property
    the arm beside this one holds.

    Returns the exit status, or None where the shell did not answer, which is
    this suite's second unchecked precondition after git.
    """
    step = as_blocks(as_block(as_block(as_block(document)["jobs"])[job])["steps"])[0]
    environment = {
        key: title if "${{" in str(value) else str(value)
        for key, value in as_block(step["env"]).items()
    }
    try:
        done = subprocess.run(
            ["sh", "-c", as_text(step["run"])],
            env={**os.environ, **environment},
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return None
    return done.returncode


def _restate(configuration: config.Config, title: Block | None) -> config.Config:
    """This fixture's own file with its title facet changed, the rest left alone.

    ⚠️ Not `_a_project` again: that writes the file from an example, which would
    take out the entry the install just registered — and the arms below are about
    what happens to that entry when the facet it was composed from moves.
    """
    path = configuration.config_path
    assert path is not None, "a fixture configuration is read from a file"
    with open(path, encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    host = as_block(data["host"])
    if title is None:
        host.pop("pull_request_title", None)
    else:
        host["pull_request_title"] = title
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(_dumped(data))
    return config.load(configuration.skills_root)


def _spells(source: str, directories: Iterable[str]) -> list[str]:
    """Any host directory this source writes down itself, whole or in parts.

    ⛔ By **component** and not by the whole path. ⚠️ Measured: an arm matching
    the joined spelling inside a quoted literal was defeated by the idiom this
    codebase actually uses — `os.path.join(".github", "workflows")`, which is
    how the sibling module itself writes it — so the literal never appears and
    the arm reported nothing while the module carried the fact.
    """
    import ast

    literals = {
        node.value for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    found: list[str] = []
    for directory in directories:
        parts = [part for part in directory.replace("\\", "/").split("/") if part]
        if directory in literals or any(part in literals for part in parts):
            found.append(directory)
    return sorted(set(found))


def _hold_a_projects_reason(check: Callable[[str, bool, str], None]) -> None:
    print()
    print("a reason the project wrote on an entry this step registered is the project's")
    with tempfile.TemporaryDirectory() as tmp:
        everything = _a_project(tmp, title=A_TITLE_FORM, facets=dict(_A_FACET))
        run(everything, write=True)
        path = _file(everything)
        reason = "a sentence the project wrote"
        entries = {as_text(entry["workflow"]): entry
                   for artifact in ARTIFACTS for entry in [artifact.entry(everything)] if entry}

        def edited(change: Callable[[Block], None]) -> list[Block]:
            stated = _parsed(_read(path))
            for entry in as_blocks(as_block(stated["host"])["checks"]):
                change(entry)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(_dumped(stated))
            return as_blocks(_checks(config.load(tmp)))

        def give_the_reason(entry: Block) -> None:
            entry[config.NOT_LOCALLY] = reason

        reasoned = edited(give_the_reason)
        check("every entry this step registers is there with the reason on it",
              len(entries) > 1 and {as_text(e["workflow"]) for e in reasoned} == set(entries)
              and all(e.get(config.NOT_LOCALLY) == reason for e in reasoned), str(reasoned))
        check("which is an entry the composed one is not equal to",
              not any(already_registered(config.load(tmp), entry) for entry in entries.values()),
              str(reasoned))
        written_so = _read(path)
        for ordinal in ("the next install", "the one after it"):
            answers = _answers_of(run(config.load(tmp), write=True))
            check(f"{ordinal} reports every artifact unchanged and leaves the file as it was",
                  {_answer_of(answers, name) for name in answers} <= {UNCHANGED, NOT_WANTED}
                  and _read(path) == written_so, str(answers))

        for key, value in (("mirrors", "a-command-nobody-generates"), ("triggers", "push -> main")):
            for kept in (reason, None):
                def move(entry: Block, key: str = key, value: str = value,
                         kept: str | None = kept) -> None:
                    entry[key] = value
                    entry.pop(config.NOT_LOCALLY, None)
                    if kept is not None:
                        entry[config.NOT_LOCALLY] = kept

                edited(move)
                run(config.load(tmp), write=True)
                after = as_blocks(_checks(config.load(tmp)))
                wanted_now = [entry if kept is None else {**entry, config.NOT_LOCALLY: kept}
                              for entry in entries.values()]
                check(f"other {key}, {'a reason' if kept else 'no reason'}: rewritten, once each",
                      len(after) == len(wanted_now)
                      and all(entry in after for entry in wanted_now), str(after))

        edited(give_the_reason)
        removal(config.load(tmp), write=True)
        check("removal takes out an entry carrying a reason",
              _checks(config.load(tmp)) == [], str(_checks(config.load(tmp))))


def self_test() -> int:  # noqa: C901 -- one assertion per property, read in order
    """Assert every answer against a planted tree, then report this project's own."""
    failures: list[str] = []
    ran = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal ran
        ran += 1
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}"
              + (f": {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(label)

    print("the facts this module reads rather than carries")
    own = _read(os.path.abspath(__file__))
    check(
        "the reader this module loaded is the one beside it",
        os.path.dirname(os.path.abspath(config.__file__)) == HERE,
        f"imported {config.__file__}, which is not in this tree",
    )
    # ⛔ Both halves computed from the fact rather than matched as text, and
    # both for the same reason: a forbidding arm has to write down what it
    # forbids and then finds its own list. ⚠️ Each was measured defeated. The
    # read half was `"check_host_checks.DEFINITIONS" in own`, true however the
    # module behaved. The spelling half matched the joined literal only, and the
    # idiom this codebase uses is `os.path.join(".github", "workflows")` — the
    # sibling module's own spelling — so nothing was ever found.
    spelled = _spells(own, [w.directory for w in check_host_checks.DEFINITIONS.values()])
    check(
        "the sibling module's host fact is what this module reads",
        _reads_definitions(own),
        "nothing here reads that fact, so the directory below is this module's own",
    )
    check(
        "where a host kind keeps its definitions is not written here",
        not spelled,
        f"this module spells {spelled} itself, whole or in parts, which is free "
        "to disagree with the check that holds the facet to those files",
    )
    check(
        "the entry refusal is the reader's walk and not a judgement here",
        "config.load_text(" in own,
        "nothing calls the reader, so a shape it refuses could be admitted here",
    )
    # ⛔ The property the whole split rests on, asserted rather than stated. A
    # step that asked one question would be waiting on the interrogation it was
    # separated out from, and the three artifacts it writes would be gated on
    # it again by a route no reader of either item would look for.
    #
    # ⚠️ Read as a **tree** and not as text, for the reason the directory arm
    # above is computed rather than matched: a lexical form of this arm finds
    # the spellings it has to write down in order to forbid them, and reports
    # the violation it exists to catch. Measured — the first form of it failed
    # on its own list.
    check(
        "this step asks nothing, which is what makes it separable at all",
        not _asks(own),
        f"it reads {_asks(own)} from whoever runs it",
    )

    print()
    print("an artifact is written, marked, and byte-identical the second time")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate()
        first = one(project, gate, write=True)
        path = as_text(first["path"])
        check("a wanted artifact is written", first["answer"] == WRITTEN, str(first))
        check(
            "it lands where this host kind keeps its definitions",
            path == os.path.join(
                project.code_root, check_host_checks.DEFINITIONS["github"].directory,
                gate.leaf,
            ),
            str(path),
        )
        text = _read(path)
        check("its head carries the marker", _marked(text), repr(text[:120]))
        # ⛔ Against the two things the marker has to say, not against the
        # function that produced it. ⚠️ Measured as `== marker_lines(gate)`:
        # both sides move together, so the arm held the head's position and
        # line count and nothing about its content — a build identifier added to
        # the head line, and `REMOVAL` emptied to one character, each left the
        # suite green.
        head = text.splitlines()[:2]
        check("the marker names the artifact", any(gate.name in line for line in head),
              repr(head))
        check("and says what takes it out",
              any("install.py" in line and "remove" in line for line in head),
              repr(head))
        check(
            "and carries nothing that moves between runs",
            not re.search(r"\d{4}-\d{2}-\d{2}|\b[0-9a-f]{7,40}\b|\bv?\d+\.\d+", text),
            "a date, a commit or a version in the head line is the record of a "
            "pass an artifact may not carry, and would make every run a change",
        )
        check(
            "the body below the marker is exactly what the artifact stated",
            "\n".join(text.splitlines()[2:]) + "\n" == gate.body(project),
            repr("\n".join(text.splitlines()[2:])),
        )
        second = one(project, gate, write=True)
        check("a second run reports it unchanged", second["answer"] == UNCHANGED, str(second))
        check(
            "and the file is byte-identical, which is what that claim rests on",
            _read(path) == text,
        )
        check(
            "nothing in the marker moved between the two runs",
            MARKER in text and not re.search(r"\d{4}-\d{2}-\d{2}", text),
            "a date in the head line would make every run a change",
        )

    print()
    print("a shebang keeps the first line, and the marker takes the second")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        check("the fixture tree is a git repository, which a hook needs",
              _a_repository(project.code_root),
              "git did not initialise the fixture, so the arms below would hold "
              "nothing; git on PATH is this suite's one unchecked precondition")
        check("and git answered where its hooks are called from",
              hook_directory(project.code_root) is not None)
        rail = _a_rail()
        state = one(project, rail, write=True)
        check("a hook-kind artifact is written", state["answer"] == WRITTEN, str(state))
        text = _read(as_text(state["path"])) if as_text(state["path"]) else ""
        check("the shebang is still the first line", text.startswith("#!/bin/sh\n"),
              repr(text[:40]))
        check("the marker is on the second", _marked(text), repr(text[:120]))
        check(
            "git's own answer is what placed it, so a worktree resolves too",
            os.path.dirname(as_text(state["path"]) or "") == hook_directory(project.code_root),
            str(state["path"]),
        )
        check("a second run leaves it byte-identical",
              one(project, rail, write=True)["answer"] == UNCHANGED
              and _read(as_text(state["path"])) == text)
        stated = os.path.join(project.code_root, "a-tracked-hooks-directory")
        subprocess.run(
            ["git", "-C", project.code_root, "config", "core.hooksPath",
             "a-tracked-hooks-directory"],
            capture_output=True, check=False,
        )
        check(
            "a repository stating `core.hooksPath` is read there instead",
            hook_directory(project.code_root) == stated,
            str(hook_directory(project.code_root)),
        )

    print()
    print("a hook is executable, or git does not call it at all")
    with tempfile.TemporaryDirectory() as tmp:
        import stat
        project = _a_project(tmp)
        _a_repository(project.code_root)
        rail = _a_rail()
        state = one(project, rail, write=True)
        mode = stat.S_IMODE(os.stat(as_text(state["path"])).st_mode)
        check("the file carries the mode its kind states", mode == MODES[HOOK], oct(mode))
        check("and is executable, which is what git tests",
              os.access(as_text(state["path"]), os.X_OK),
              "git treats a non-executable hook as absent, so a rail installed "
              "without the bit is a rail that is not installed")
        os.chmod(as_text(state["path"]), 0o644)
        again = one(project, rail, write=True)
        check("a file whose bytes match and whose mode does not is not unchanged",
              again["answer"] == WRITTEN, str(again))
        check("and the mode is put back",
              os.access(as_text(state["path"]), os.X_OK))
        gate_state = one(project, _a_gate(), write=True)
        check("a workflow file is left whatever mode the file system gave it",
              _a_gate().mode is None and gate_state["answer"] == WRITTEN)

    print()
    print("the authorship rail: the one artifact no configured value decides")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The fixture states neither a title form nor anything else this
        # artifact could turn on, which is what makes the arm below about § 6's
        # *no key turns it off* rather than about a facet that happened to be set.
        bare = _a_project(tmp, title=None)
        rail = _registered("attribution-rail")
        check("the rail asks for nothing", rail.needs == () and rail.wanted(bare),
              f"needs={rail.needs}")
        state = one(bare, rail, write=True)
        check("it is written", state["answer"] == WRITTEN, str(state))
        # ⛔ The name git looks for, asserted as the name and not as the constant:
        # an arm comparing `RAIL_LEAF` to itself would pass on any spelling.
        check("under the name git calls", os.path.basename(as_text(state["path"])) == "commit-msg",
              str(state["path"]))
        check("in the directory git answered with",
              os.path.dirname(as_text(state["path"])) == hook_directory(bare.code_root),
              str(state["path"]))
        text = _read(as_text(state["path"]))
        check("the shebang keeps the first line", text.startswith("#!"), repr(text[:30]))
        check("and the marker takes the second", _marked(text), repr(text[:120]))
        check("it is executable", os.access(as_text(state["path"]), os.X_OK))
        check("a second run leaves it byte-identical",
              one(bare, rail, write=True)["answer"] == UNCHANGED
              and _read(as_text(state["path"])) == text)
        check("it registers no host.checks entry",
              rail.entry(bare) is None and rail.registers_as is None,
              "git calls this on a commit and the host makes no run of it, so an "
              "entry would name a run that never happens")
        # ⛔ The clone reading, on the answer that reads as *installed and fine*.
        # ⚠️ Measured without it: `unchanged` was the whole answer, and a fresh
        # clone with no rail at all was indistinguishable from a protected one.
        check("and every answer carries what a fresh clone would have",
              "after_a_clone" in state
              and "after_a_clone" in one(bare, rail, write=True),
              str(state))
        check("which for git's own answer says there is no rail at all",
              "no rail at all" in as_text(state["after_a_clone"]), as_text(state["after_a_clone"]))

        # ⛔ The end-to-end arm, and the one the other arms cannot reach: git
        # calling the installed file on a real commit. ⚠️ Everything above holds
        # that a file was written; this holds that the rail *fires*.
        for key, value in (("user.email", "fixture@invalid"), ("user.name", "A Fixture")):
            subprocess.run(["git", "-C", bare.code_root, "config", key, value],
                           capture_output=True, check=False)
        subprocess.run(["git", "-C", bare.code_root, "add", "-A"],
                       capture_output=True, check=False)
        # ⛔ Composed from the rail's own list and not written out. ⚠️ Two
        # reasons, and the second is the one that bites: the sibling sweep
        # holding this tree to naming no address reddens on the literal, and an
        # arm carrying a vendor domain of its own goes on passing after the list
        # has stopped carrying it -- asserting that a trailer nothing recognises
        # was stripped, which is the opposite of the rule.
        domain = strip_attribution.TOOL_DOMAINS[0][0]
        tool = f"Co-Authored-By: A Tool <noreply@{domain}>"
        human = "Co-Authored-By: A Person <a.person@invalid>"
        committed = subprocess.run(
            ["git", "-C", bare.code_root, "commit",
             "-m", "A fixture commit", "-m", f"{human}\n{tool}"],
            capture_output=True, text=True, check=False,
        )
        check("git commits through the installed rail", committed.returncode == 0,
              (committed.stderr or committed.stdout).strip())
        landed = subprocess.run(
            ["git", "-C", bare.code_root, "log", "-1", "--format=%B"],
            capture_output=True, text=True, check=False,
        ).stdout
        check("and the tool trailer is not in the commit that landed",
              domain not in landed, repr(landed))
        check("while the human co-author is", human in landed, repr(landed))
        check("and the subject is untouched", landed.startswith("A fixture commit\n"),
              repr(landed))

        # ⛔ The other two paths the same hook is given a message file on, held
        # here because nothing above distinguishes them. ⚠️ An amend and a merge
        # each re-run `commit-msg` on a message this rail has never seen, and a
        # rail safe on an ordinary commit and not on these would leave
        # attribution in exactly the commits a landing is made of.
        amended = subprocess.run(
            ["git", "-C", bare.code_root, "commit", "--amend",
             "-m", "An amended fixture commit", "-m", f"{human}\n{tool}"],
            capture_output=True, text=True, check=False,
        )
        after_amend = subprocess.run(
            ["git", "-C", bare.code_root, "log", "-1", "--format=%B"],
            capture_output=True, text=True, check=False,
        ).stdout
        check("an amend goes through the rail too", amended.returncode == 0,
              (amended.stderr or amended.stdout).strip())
        check("  and the amended message carries the person and not the tool",
              domain not in after_amend and human in after_amend, repr(after_amend))

        # ⚠️ **The trunk's name is read before the side branch is cut**, and the
        # reflog is not what answers it. Measured through `HEAD@{-1}`: the
        # checkout back resolved nothing, the merge ran on the side branch,
        # answered *already up to date*, exited 0 — and the two arms below then
        # read the side commit's own message. ⛔ An exit status is not the
        # delivery.
        trunk = subprocess.run(
            ["git", "-C", bare.code_root, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, check=False,
        ).stdout.strip()
        subprocess.run(
            ["git", "-C", bare.code_root, "checkout", "-q", "-b", "a-side-branch"],
            capture_output=True, check=False)
        with open(os.path.join(bare.code_root, "a-side-file"), "w",
                  encoding="utf-8") as handle:
            handle.write("a line\n")
        subprocess.run(["git", "-C", bare.code_root, "add", "-A"],
                       capture_output=True, check=False)
        subprocess.run(["git", "-C", bare.code_root, "commit", "-m", "A side commit"],
                       capture_output=True, check=False)
        back = subprocess.run(["git", "-C", bare.code_root, "checkout", "-q", trunk],
                              capture_output=True, text=True, check=False)
        check("  the fixture is back on the branch the merge is made into",
              back.returncode == 0 and subprocess.run(
                  ["git", "-C", bare.code_root, "rev-parse", "--abbrev-ref", "HEAD"],
                  capture_output=True, text=True, check=False,
              ).stdout.strip() == trunk,
              "a merge made on the side branch answers `already up to date` and exits "
              "0, which the arms below would read as a merge that happened")
        merged = subprocess.run(
            ["git", "-C", bare.code_root, "merge", "--no-ff", "a-side-branch",
             "-m", "A merge of the side branch", "-m", f"{human}\n{tool}"],
            capture_output=True, text=True, check=False,
        )
        after_merge = subprocess.run(
            ["git", "-C", bare.code_root, "log", "-1", "--format=%B"],
            capture_output=True, text=True, check=False,
        ).stdout
        check("a merge commit goes through it as well", merged.returncode == 0,
              (merged.stderr or merged.stdout).strip())
        check("  and the merge message carries the person and not the tool",
              domain not in after_merge and human in after_merge, repr(after_merge))
        check("  and the merge subject is untouched",
              after_merge.startswith("A merge of the side branch\n"), repr(after_merge))

        # ⛔ The plant verified rather than asserted: with the rail taken out the
        # same commit has to keep the trailer, or the arm above is green about a
        # message git was never going to carry it in.
        removal(bare, (rail,), write=True)
        unprotected = subprocess.run(
            ["git", "-C", bare.code_root, "commit", "--allow-empty",
             "-m", "A second fixture commit", "-m", tool],
            capture_output=True, text=True, check=False,
        )
        kept = subprocess.run(
            ["git", "-C", bare.code_root, "log", "-1", "--format=%B"],
            capture_output=True, text=True, check=False,
        ).stdout
        check("and with the rail removed the same trailer survives, so the arm holds",
              unprotected.returncode == 0 and domain in kept, repr(kept))

    print()
    print("the rail's clone reading names the other route where that one answered")
    with tempfile.TemporaryDirectory() as tmp:
        tracked = _a_project(tmp)
        where = os.path.join(tracked.code_root, "a-tracked-hooks-directory")
        subprocess.run(
            ["git", "-C", tracked.code_root, "config", "core.hooksPath",
             "a-tracked-hooks-directory"],
            capture_output=True, check=False,
        )
        state = one(tracked, _registered("attribution-rail"), write=True)
        check("the rail lands in the directory the repository stated",
              state["answer"] == WRITTEN and os.path.dirname(as_text(state["path"])) == where,
              str(state))
        check("and the clone reading names that route's own gap",
              "core.hooksPath" in as_text(state["after_a_clone"]), as_text(state["after_a_clone"]))
        check("rather than the other one's",
              "no rail at all" not in as_text(state["after_a_clone"]), as_text(state["after_a_clone"]))

    print()
    print("the artifact is placed atomically, so a half-written file is never its own")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate()
        state = one(project, gate, write=True)
        directory = os.path.dirname(as_text(state["path"]))
        check("no temporary sibling is left behind",
              [n for n in os.listdir(directory)] == [gate.leaf],
              str(os.listdir(directory)))
        check("an empty file would not read as this step's own, which is why it is atomic",
              not _marked("") and not _marked("\n"))
        # ⛔ The directory half of *nothing left behind*, and it has to be
        # asserted on the route that **writes**. ⚠️ Measured against a pre-check
        # refusal: nothing is written, so no directory is ever created and the
        # arm passed with the clean-up switched off. The route that creates one
        # is the post-write rollback — a `host.checks` the reader accepts and
        # the textual walk refuses.
        with tempfile.TemporaryDirectory() as second_tmp:
            other = _a_project(second_tmp)
            path = _file(other)
            with open(path, encoding="utf-8") as handle:
                flow = handle.read().replace(
                    "checks: []",
                    "checks: [{workflow: A run, mirrors: one, "
                    "triggers: 'pull_request -> *'}]",
                )
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(flow)
            other = config.load(second_tmp)
            refused = one(other, _a_gate(entry=lambda _c: AN_ENTRY), write=True)
            check("the post-write route is the one taken", refused["answer"] == UNSTATABLE,
                  str(refused))
            check("a refused install leaves no artifact", not os.path.exists(as_text(refused["path"])))
            check("and no directory it created",
                  not os.path.isdir(os.path.dirname(as_text(refused["path"]))),
                  str(os.path.dirname(as_text(refused["path"]))))

    print()
    print("git's own answer, and the two ways of reading it wrongly")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        _a_repository(project.code_root)
        # ⚠️ A worktree, which is the shape the arm beside this one used to
        # claim and never exercised: its git directory is not `.git`, so a
        # module that spelled that path answered about the wrong place.
        subprocess.run(["git", "-C", project.code_root, "commit", "--allow-empty",
                        "-m", "a fixture commit", "--no-gpg-sign"],
                       capture_output=True, check=False,
                       env=dict(os.environ, GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@a",
                                GIT_COMMITTER_NAME="a", GIT_COMMITTER_EMAIL="a@a"))
        tree = os.path.join(tmp, "a-worktree")
        made = subprocess.run(
            ["git", "-C", project.code_root, "worktree", "add", "--detach", tree],
            capture_output=True, text=True, check=False)
        check("the fixture worktree was created", made.returncode == 0,
              made.stderr.strip()[:200])
        answered = hook_directory(tree)
        check("a worktree resolves to the repository's own hooks directory, not its own",
              answered is not None and os.path.isdir(answered)
              and not answered.startswith(os.path.join(tree, ".git")),
              str(answered))
        check("and it is not a path this module spelled",
              answered == _git(tree, "rev-parse", "--git-path", "hooks"),
              str(answered))
        # ⚠️ Assembled rather than written as a literal: a tilde-prefixed path
        # spelled out here is a path under somebody's home directory to the
        # sweep that forbids one, which has no absent case and no exception for
        # a fixture.
        tilde = "~" + os.sep + "a-fixture-hooks-dir"
        subprocess.run(["git", "-C", project.code_root, "config",
                        "core.hooksPath", tilde], capture_output=True)
        check(
            "a tilde is expanded by git rather than joined under the project",
            hook_directory(project.code_root) == os.path.expanduser(tilde),
            f"{hook_directory(project.code_root)} — read untyped, git hands back the "
            "raw string and the join makes a directory named for the tilde itself",
        )
        subprocess.run(["git", "-C", project.code_root, "config", "--unset",
                        "core.hooksPath"], capture_output=True)
        # ⛔ A scope outside the repository is **planted** rather than looked
        # for. ⚠️ Measured as *either nothing states one or this answers None*,
        # which passes vacuously on a machine where nothing does — so the arm
        # held nothing, and reading every scope again left it green.
        machine_wide = os.path.join(tmp, "a-machine-wide-gitconfig")
        with open(machine_wide, "w", encoding="utf-8") as handle:
            handle.write("[core]\n\thooksPath = " + os.path.join(tmp, "elsewhere") + "\n")
        global_was = os.environ.get("GIT_CONFIG_GLOBAL")
        try:
            os.environ["GIT_CONFIG_GLOBAL"] = machine_wide
            elsewhere = _git(project.code_root, "config", "--get", "core.hooksPath")
            check("the fixture's machine-wide scope is visible to git",
                  elsewhere is not None, "the plant did not take, so the arm below "
                                         "would hold nothing")
            check(
                "a machine-wide hooks path is a stop rather than a place to write",
                hook_directory(project.code_root) is None,
                f"a scope outside the repository states {elsewhere!r} and this step "
                f"resolved {hook_directory(project.code_root)!r} — git calls hooks from "
                "there, so a hook written into this repository would never run, and "
                "that directory is outside the project",
            )
            subprocess.run(["git", "-C", project.code_root, "config",
                            "core.hooksPath", "a-repository-hooks-dir"],
                           capture_output=True)
            check(
                "and the repository's own scope still wins over it",
                hook_directory(project.code_root)
                == os.path.join(project.code_root, "a-repository-hooks-dir"),
                str(hook_directory(project.code_root)),
            )
        finally:
            if global_was is None:
                os.environ.pop("GIT_CONFIG_GLOBAL", None)
            else:
                os.environ["GIT_CONFIG_GLOBAL"] = global_was

    print()
    print("an artifact the configuration no longer asks for is removed")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        one(project, _a_gate(), write=True)
        gone = one(project, _a_gate(wanted=lambda _c: False), write=True)
        check("it is removed rather than orphaned", gone["answer"] == REMOVED, str(gone))
        check("and the file is gone", not os.path.exists(as_text(gone["path"])))
        again = one(project, _a_gate(wanted=lambda _c: False), write=True)
        check("asking again is not wanted rather than removed again",
              again["answer"] == NOT_WANTED, str(again))

    print()
    print("a file the toolkit did not write is a stop, in both directions")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate()
        path = as_text(place(project, gate))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        theirs = "name: The project's own workflow\n"
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(theirs)
        state = one(project, gate, write=True)
        check("writing over it is refused", state["answer"] == OCCUPIED, str(state))
        check("and its bytes are untouched", _read(path) == theirs)
        taken = removal(project, (gate,), write=True)
        check("removing it is refused too",
              taken["artifacts"][0]["answer"] == OCCUPIED, str(taken))
        check("and its bytes are still untouched", _read(path) == theirs)
        unwanted = one(project, _a_gate(wanted=lambda _c: False), write=True)
        check("an unwanted artifact does not remove it either",
              unwanted["answer"] == OCCUPIED, str(unwanted))
        check("and its bytes survive that too", _read(path) == theirs)
        # ⛔ The arm that makes the marker's *position* load-bearing. Read
        # anywhere in the file, a project's own workflow that merely mentions
        # the marker — one grepping for generated files is the obvious case —
        # reads as the toolkit's own and is then written over. Measured: with
        # the head-only rule removed, every other arm here stayed green.
        quoting = theirs + f"\n# this project greps for {MARKER}: in its own tree\n"
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(quoting)
        mentions = one(project, gate, write=True)
        check("a file that merely mentions the marker below its head is still theirs",
              mentions["answer"] == OCCUPIED, str(mentions))
        check("and its bytes are untouched as well", _read(path) == quoting)

    print()
    print("an artifact needing an absent value is not written, and the value is named")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(needs=("host.a_value_no_project_states",))
        state = one(project, gate, write=True)
        check("it is waiting rather than written", state["answer"] == WAITING, str(state))
        check("the absent value is named",
              state["values"] == ["host.a_value_no_project_states"], str(state))
        check("and nothing was written", not os.path.exists(as_text(state["path"])))
        check("waiting counts as an incomplete install", WAITING in INCOMPLETE)
        check("and the run says so rather than reporting nothing",
              bool(run(project, (gate,), write=False)["report"]))
        standing = _a_gate()
        one(project, standing, write=True)
        again = one(project, gate, write=True)
        check("an artifact already installed is left standing and reported",
              again["answer"] == WAITING and again["standing"] is True, str(again))
        check("its file is still there", os.path.exists(as_text(again["path"])))

    print()
    print("a stated absence is not a missing value, and both shapes of one are held")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(needs=("host.checks",))
        state = one(project, gate, write=True)
        check(
            "an empty list satisfies `needs` and the artifact is written",
            state["answer"] == WRITTEN,
            "read as a missing value, every legitimate absence would wait forever",
        )
        # ⛔ The other half of the rule's own sentence — «an empty list **and an
        # explicit absence**» — asserted at the function rather than through a
        # fixture, because the reader refuses a bare `null` at every key that
        # has an absent case, so no loadable configuration reaches this clause.
        # ⚠️ Stated rather than left to read as covered: the clause is a guard
        # against a shape the reader does not currently permit.
        absent = Artifact("a-fixture", WORKFLOW, "a-fixture.yml",
                          needs=("host.a_value_stated_null",))
        stated_null = _a_project(tmp)
        as_block(stated_null.data.setdefault("host", {}))["a_value_stated_null"] = None
        check(
            "a value stated as an explicit absence is a missing one to `needs`",
            absent.absent_values(stated_null) == ["host.a_value_stated_null"],
            str(absent.absent_values(stated_null)),
        )

    print()
    print("an entry the surface cannot state is refused, and nothing is left behind")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(entry=lambda _c: A_REFUSED_ENTRY)
        before = _read(_file(project))
        state = one(project, gate, write=True)
        check("the install is refused", state["answer"] == UNSTATABLE, str(state))
        check("the entry it could not write is named", state["entry"] == A_REFUSED_ENTRY)
        check("no artifact was written", not os.path.exists(as_text(state["path"])))
        check("and the configuration is untouched", _read(_file(project)) == before)
        # ⛔ The arm that makes the refusal happen **before** the write rather
        # than being undone after it. Bypassing the check leaves the write and
        # the rollback reaching the same three answers above — measured, all
        # three stayed green — and a dry run is the one place the two differ:
        # it writes nothing, so there is nothing for a rollback to undo and the
        # only way to report the refusal is to have asked first.
        dry = one(project, gate, write=False)
        check("a dry run reports it refused rather than as something it would write",
              dry["answer"] == UNSTATABLE, str(dry))

    print()
    print("an entry the surface can state is registered, once")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(entry=lambda _c: AN_ENTRY)
        state = one(project, gate, write=True)
        check("the artifact is written", state["answer"] == WRITTEN, str(state))
        check("and its entry is registered", state.get("registered") == AN_ENTRY, str(state))
        reloaded = config.load(tmp)
        check("the file still loads through the reader", AN_ENTRY in _checks(reloaded),
              str(_checks(reloaded)))
        bytes_now = _read(_file(project))
        again = one(reloaded, gate, write=True)
        check("a second run changes nothing", again["answer"] == UNCHANGED, str(again))
        check("and does not register it twice", _read(_file(project)) == bytes_now)

    print()
    print("an entry is inserted into a block list without reformatting the file")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, checks=[{
            "workflow": "The project's own run",
            "mirrors": "the-project-s-own-command",
            "triggers": "push -> main",
        }])
        path = _file(project)
        with open(path, encoding="utf-8") as handle:
            kept = handle.read()
        commented = kept.replace("host:\n", "host:\n  # a comment the project wrote\n")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(commented)
        project = config.load(tmp)
        refusal = register(project, AN_ENTRY)
        check("the insertion succeeds", refusal is None, str(refusal))
        after = _read(path)
        check("the project's own comment survives it",
              "# a comment the project wrote" in after)
        check("both entries are there",
              len(_checks(config.load(tmp))) == 2,
              str(_checks(config.load(tmp))))

    print()
    print("and into this repository's own file, which is the shape an adopter has")
    # ⛔ The arm no fixture reproduces. A dumped configuration has its keys sorted,
    # its list at its key's column and no list written on one line; a hand-written
    # one has the opposite of all three. This repository's own file is the only
    # instance of the second shape in reach, and the whole argument for a
    # textual insertion is that it keeps what a dump would take out.
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, ".claude"))
        theirs = _read(os.path.join(config.REPO_ROOT, config.CONFIG_PATH))
        with open(os.path.join(tmp, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
            handle.write(theirs)
        project = config.load(tmp)
        was = len(_checks(project))
        refusal = register(project, AN_ENTRY)
        check("the insertion succeeds", refusal is None, str(refusal))
        after = _read(_file(project))
        reloaded = config.load(tmp)
        check("the entry is the list's last member",
              _checks(reloaded)[-1] == AN_ENTRY,
              str(_checks(reloaded)[-1]))
        check("every entry that was there is still there",
              len(_checks(reloaded)) == was + 1,
              f"{was} before, {len(_checks(reloaded))} after")
        check("every line the project wrote survives it",
              all(line in after.splitlines() for line in theirs.splitlines()),
              "a line the project wrote is gone, which is what a round trip costs")
        check("and nothing but the entry was added",
              len(after.splitlines()) - len(theirs.splitlines())
              == len(rendered_entry(AN_ENTRY, "    ")))

    print()
    print("a marked artifact is taken out by the removal step, and nothing else is")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate()
        written = one(project, gate, write=True)
        dry_removal = removal(project, (gate,), write=False)
        check("a dry run reports the removal",
              dry_removal["artifacts"][0]["answer"] == REMOVED, str(dry_removal))
        check("and writes nothing", os.path.exists(as_text(written["path"])))
        taken = removal(project, (gate,), write=True)
        check("the removal takes it out", taken["artifacts"][0]["answer"] == REMOVED,
              str(taken))
        check("and the file is gone", not os.path.exists(as_text(written["path"])))

    print()
    print("a dry run of the install reports and writes nothing")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(entry=lambda _c: AN_ENTRY)
        before = _read(_file(project))
        dry = one(project, gate, write=False)
        check("it says what it would write",
              dry["answer"] == WRITTEN and bool(dry["dry_run"]), str(dry))
        check("the entry it would register is named", dry["registers"] == AN_ENTRY)
        check("no artifact exists", not os.path.exists(as_text(dry["path"])))
        check("and the configuration is untouched", _read(_file(project)) == before)

    print()
    print("the terminator and the trailing newline a project's file already used")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        path = _file(project)
        body = _read(path)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(body.replace("\n", "\r\n"))
        was = open(path, "rb").read().count(b"\r")
        project = config.load(tmp)
        check("the insertion succeeds on the other terminator",
              register(project, AN_ENTRY) is None)
        now = open(path, "rb").read().count(b"\r")
        check(
            "and every line still carries it",
            now >= was,
            f"{was} carriage returns before, {now} after — a step whose stated "
            "property is that it edits rather than re-renders changed every line",
        )
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        path = _file(project)
        # ⛔ Read before the open that truncates. The first form of this read
        # the file inside the write call's own argument list, so it read the
        # file the `w` mode had already emptied and planted nothing at all.
        unterminated = _read(path).rstrip("\n")
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(unterminated)
        project = config.load(tmp)
        register(project, AN_ENTRY)
        check("a file that ended without a newline still does",
              not _read(path).endswith("\n"))

    print()
    print("a leaf that is not a bare file name is refused at construction")
    for planted in ("../escaped.yml", "a/escaped.yml", "a\\escaped.yml", "", ".", ".."):
        try:
            _a_gate(leaf=planted)
            leaf_refused = False
        except ValueError:
            leaf_refused = True
        check(f"a leaf of {planted!r} is refused", leaf_refused,
              "place() would join it onto the directory the host's fact stated "
              "and write outside it")
    check(
        "and every registered artifact's leaf is a bare file name",
        all(artifact.leaf == os.path.basename(artifact.leaf) for artifact in ARTIFACTS),
    )

    print()
    print("two artifacts cannot register one workflow name between them")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        second = dict(AN_ENTRY, mirrors="a-second-fixture-command")
        states = run(project, (
            _a_gate(entry=lambda _c: AN_ENTRY),
            _a_gate(name="a-second-gate", leaf="a-second-gate.yml",
                    entry=lambda _c: second),
        ), write=True)["artifacts"]
        check("the first is written", states[0]["answer"] == WRITTEN, str(states[0]))
        check("the second is refused", states[1]["answer"] == UNSTATABLE, str(states[1]))
        check("the collision is named, with the workflow name in it",
              repr(AN_ENTRY["workflow"]) in as_text(states[1].get("because")),
              as_text(states[1].get("because")))
        workflow_names = [as_text(e["workflow"]) for e in as_blocks(_checks(config.load(tmp)))]
        check("and the file carries the name once",
              len(workflow_names) == len(set(workflow_names)), str(workflow_names))
        check("the second artifact was not written", not os.path.exists(as_text(states[1]["path"])))
    # ⛔ Where that refusal comes from, asserted rather than assumed: it is the
    # shared reader's, which is why this module carries no guard of its own on a
    # repeated workflow name. ⚠️ The fixture builder *loads* what it writes, so
    # the refusal arrives as the exception it raises -- which is the assertion.
    with tempfile.TemporaryDirectory() as tmp:
        try:
            _a_project(tmp, checks=[
                {"workflow": "A run", "mirrors": "one", "triggers": "pull_request -> *"},
                {"workflow": "A run", "mirrors": "two", "triggers": "pull_request -> *"},
            ])
            reader_refusal = None
        except ConfigError as exc:
            reader_refusal = str(exc)
        check("the shared reader refuses two entries keyed on one name",
              reader_refusal is not None
              and "host.checks[1].workflow" in reader_refusal,
              str(reader_refusal))
    # ⛔ The green side of that refusal, and the reason the pre-check is asked
    # `replacing`: an artifact rewriting its own entry under its own name is not
    # a collision with itself. ⚠️ Measured by changing what the entry says
    # between two runs, which is what a project editing the facet the entry is
    # composed from does to it. ⛔ The fixture declares `registers_as`, as every
    # shipped artifact that registers one does -- asserted of the registry by an
    # arm below, and the reason that assertion is load-bearing: an artifact
    # without it cannot find its own standing entry once the content has changed,
    # so this is the by-name lookup's own green side.
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        first = dict(AN_ENTRY)
        second = dict(AN_ENTRY, mirrors="a-rewritten-fixture-command")
        gate = _a_gate(entry=lambda _c: first, registers_as=as_text(AN_ENTRY["workflow"]))
        one(project, gate, write=True)
        project = config.load(tmp)
        check("the first run registered the entry",
              first in _checks(project), str(_checks(project)))
        again = one(project, _a_gate(entry=lambda _c: second,
                                     registers_as=as_text(AN_ENTRY["workflow"])), write=True)
        check("the second run is not refused over its own standing entry",
              again["answer"] == WRITTEN, str(again))
        left = _checks(config.load(tmp))
        check("the rewritten entry replaced it rather than joining it",
              left == [second], str(left))

    _hold_a_projects_reason(check)

    print()
    print("removal takes out both things installing wrote")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        gate = _a_gate(entry=lambda _c: AN_ENTRY)
        one(project, gate, write=True)
        check("the entry is there after the install",
              AN_ENTRY in _checks(config.load(tmp)))
        taken = removal(config.load(tmp), (gate,), write=True)
        check("the removal reports the entry it took out",
              taken["artifacts"][0].get("unregistered") == AN_ENTRY,
              str(taken["artifacts"][0]))
        left = _checks(config.load(tmp))
        check("and the entry is gone", AN_ENTRY not in left, str(left))
        check("the emptied list is written `[]` rather than left bare",
              left == [] and "checks: []" in _read(_file(project)),
              repr(left))
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        unwanted_entry = _a_gate(entry=lambda _c: AN_ENTRY)
        one(project, unwanted_entry, write=True)
        off = one(config.load(tmp), _a_gate(wanted=lambda _c: False,
                                            entry=lambda _c: AN_ENTRY), write=True)
        check("turning a gate off takes its entry out too",
              off.get("unregistered") == AN_ENTRY, str(off))
        check("and the facet no longer states it",
              AN_ENTRY not in _checks(config.load(tmp)))
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, checks=[{
            "workflow": "The project's own run",
            "mirrors": "the-project-s-own-command",
            "triggers": "push -> main",
        }])
        gate = _a_gate(entry=lambda _c: AN_ENTRY)
        one(project, gate, write=True)
        removal(config.load(tmp), (gate,), write=True)
        kept_checks = _checks(config.load(tmp))
        check("a project's own entry beside it is untouched",
              [e["workflow"] for e in as_blocks(kept_checks)] == ["The project's own run"],
              str(kept_checks))

    print()
    print("a place that cannot be resolved is not nothing being there")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        kinds = dict(check_host_checks.DEFINITIONS)
        try:
            check_host_checks.DEFINITIONS.clear()
            taken = removal(project, (_a_gate(),), write=True)
            check("the removal says it could not establish it",
                  taken["artifacts"][0]["answer"] == UNDETERMINED,
                  str(taken["artifacts"][0]))
            check("and that is an incompleteness rather than a clean run",
                  UNDETERMINED in INCOMPLETE and bool(taken["report"]))
            # ⛔ The other side of the same ordering: an artifact the project
            # does not want must not be an incompleteness merely because this
            # step cannot locate it — it reports what it could not establish,
            # and `wanted` is asked before the place is resolved.
            unwanted_run = run(project, (_a_gate(wanted=lambda _c: False),), write=True)
            check("an unwanted artifact is not reported as having nowhere to go",
                  unwanted_run["artifacts"][0]["answer"] != NO_PLACE,
                  str(unwanted_run["artifacts"][0]))
        finally:
            check_host_checks.DEFINITIONS.update(kinds)

    print()
    print("the two routes that put the artifact and the file back")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The **post-write** rollback, which no arm reached: the three
        # unstatable arms above all use an entry the reader refuses before any
        # write, so they pass because nothing was written rather than because
        # anything was taken back out. This route is a `host.checks` the reader
        # accepts and the textual walk refuses — a non-empty flow sequence.
        project = _a_project(tmp)
        path = _file(project)
        flow = _read(path).replace(
            "checks: []",
            "checks: [{workflow: A run, mirrors: one, triggers: 'pull_request -> *'}]",
        )
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(flow)
        project = config.load(tmp)
        check("the configuration loads in that shape",
              len(_checks(project)) == 1)
        gate = _a_gate(entry=lambda _c: AN_ENTRY)
        check("the reader does not refuse the entry, so the pre-check passes it",
              refuses_entry(project, AN_ENTRY) is None)
        state = one(project, gate, write=True)
        check("the install is refused after the write", state["answer"] == UNSTATABLE,
              str(state))
        check("and the artifact was taken back out",
              not os.path.exists(as_text(state["path"])),
              "every artifact whose entry cannot be inserted would otherwise be "
              "orphaned in the adopter's tree")
        check("and the configuration is untouched", _read(path) == flow)

    print()
    print("a file that loads and does not carry the change is put back")
    with tempfile.TemporaryDirectory() as tmp:
        # ⚠️ `host:` twice: the textual walk takes the first block and the
        # parser keeps the last, so the entry lands in a block the reader
        # discards. Measured without the read-back: `register` reported success,
        # `already_registered` stayed false for ever, and every later run
        # appended another copy to the project's own file.
        project = _a_project(tmp)
        path = _file(project)
        doubled = _read(path).replace(
            "host:", "host:\n  checks: []\nhost:", 1)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(doubled)
        try:
            project = config.load(tmp)
            loads = True
        except ConfigError:
            loads = False
        check("the doubled-key fixture loads", loads)
        if loads:
            refusal = register(project, AN_ENTRY)
            check("the insertion is refused rather than reported as a success",
                  refusal is not None, str(refusal))
            check("and the file is byte-identical", _read(path) == doubled)

    print()
    print("an entry the reader cannot be shown is named, not raised")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)

        # A text by type and nothing the safe emitter will represent: the
        # emitter matches a text's exact type, and a subclass of it is none.
        class Unrepresentable(str):
            pass

        raised: Exception | None
        try:
            answered = refuses_entry(
                project, {"workflow": "A run", "mirrors": Unrepresentable()})
            raised = None
        except Exception as error:               # noqa: BLE001 - that is the finding
            answered, raised = None, error
        check("a refusal comes back rather than an exception", raised is None,
              f"{type(raised).__name__}: {raised}" if raised else "")
        check("and it names what could not be put to the reader",
              isinstance(answered, str) and "cannot be put to the reader" in answered,
              str(answered))

    print()
    print("a project naming a § 28 block installs a gate, and the block stays private")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The pre-check validates the tracked statement, not the configuration
        # in hand: that one carries the private file's blocks merged in, and a
        # dump of it reads as a tracked file stating a block it names as private.
        # ⚠️ Measured before the fix: both facet gates answered `unstatable
        # entry`, naming `day_log`, for a tracked file that states none.
        documents_gate = next(g for g in FACET_GATES if g.facet == "documents")
        _a_project(tmp, facets={"documents": _A_FACET["documents"]})
        path = os.path.join(tmp, config.CONFIG_PATH)
        tracked_file = _parsed(_read(path))
        day_log_block = tracked_file.pop("day_log")
        tracked_file["private"] = {
            "carrier": "file",
            "source": ".claude/mjolnir.private.yaml",
            "keys": [],
            "blocks": [{"block": "day_log", "reason": "A fixture's tooling, kept out."}],
        }
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(_dumped(tracked_file))
        private_path = os.path.join(tmp, ".claude", "mjolnir.private.yaml")
        with open(private_path, "w", encoding="utf-8") as handle:
            handle.write(_dumped({"day_log": day_log_block}))
        private_before = _read(private_path)
        project = config.load(tmp)
        check("the fixture names the block, and the private file supplies it",
              project.private_blocks == ["day_log"]
              and project.get("day_log") == day_log_block,
              str(project.private_blocks))
        done = _answers_of(run(project, write=True))
        names = ("documents-checker", "documents-gate")
        check("the gate's checker and workflow are written",
              [_answer_of(done, name) for name in names] == [WRITTEN, WRITTEN],
              str({name: done.get(name) for name in names}))
        registered = _parsed(_read(path))
        check("and its entry is registered in the tracked file",
              any(e.get("workflow") == documents_gate.workflow
                  for e in as_blocks(as_block(registered["host"])["checks"])),
              str(as_block(registered["host"])["checks"]))
        check("with no private value written into it",
              "day_log" not in registered and registered["private"] == tracked_file["private"],
              str(sorted(registered)))
        check("and the private file untouched", _read(private_path) == private_before)

    print()
    print("a tracked file stating a block it names as private is still refused")
    with tempfile.TemporaryDirectory() as tmp:
        # The other arm of the same rule: taking the blocks out of the copy must
        # not take out a block the tracked file really states.
        project = _a_project(tmp)
        restated = _parsed(_dumped(project.data))
        restated["private"] = {
            "carrier": "file",
            "source": ".claude/mjolnir.private.yaml",
            "keys": [],
            "blocks": [{"block": "day_log", "reason": "A fixture's tooling, kept out."}],
        }
        with open(os.path.join(tmp, ".claude", "mjolnir.private.yaml"), "w",
                  encoding="utf-8") as handle:
            handle.write(_dumped({"day_log": restated["day_log"]}))
        reader_refused: str | None
        try:
            config.load_text(_dumped(restated), tmp)
            reader_refused = None
        except ConfigError as error:
            reader_refused = str(error)
        check("the reader refuses it, naming the block",
              reader_refused is not None and "day_log" in reader_refused, str(reader_refused))
        # The configuration in hand as a reader that let the statement through
        # would leave it: the block in `data`, and no named block to hand back.
        planted_config = config.load(tmp)
        planted_config.data = restated
        planted_config.private_blocks = []
        answer = refuses_entry(planted_config, AN_ENTRY)
        check("and so does the pre-check, the block being the tracked file's own",
              answer is not None and "day_log" in answer, str(answer))

    print()
    print("register's own read-back puts a file that stops loading back")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The route reaches the read-back and not the pre-check, and the
        # difference is which copy each one reads. The pre-check validates a
        # dump of the configuration **in hand**; the read-back loads the **file**.
        # So the branch is reached wherever the file has moved under the step —
        # here a `checks_local` entry added to the file after it was loaded,
        # which § 17 refuses beside a `host.checks` entry mirroring the same
        # command. ⚠️ The first form of this arm assumed § 2 refuses two entries
        # mirroring one command; measured, it does not, so that route passed the
        # pre-check *and* the read-back and reached neither.
        project = _a_project(tmp)
        path = _file(project)
        colliding = "a-colliding-command"
        with open(path, encoding="utf-8") as handle:
            on_disk = handle.read()
        moved = on_disk.replace(
            "checks_local: []",
            "checks_local:\n- command: " + colliding
            + "\n  proves: a fixture verdict\n",
        )
        check("the fixture's own file states a local check", moved != on_disk)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(moved)
        entry: Block = {"workflow": "A run", "mirrors": colliding,
                        "triggers": "pull_request -> *"}
        check("the pre-check passes it, the configuration in hand stating no local check",
              refuses_entry(project, entry) is None,
              str(refuses_entry(project, entry)))
        refusal = register(project, entry)
        check("the read-back refuses it", refusal is not None, str(refusal))
        check("and names that the file was put back",
              isinstance(refusal, str) and "put back" in refusal, str(refusal))
        check("and the file is byte-identical", _read(path) == moved,
              "a configuration half-edited by an installer is a project whose "
              "every role then refuses, for a reason none of them can name")

    print()
    print("a comment on the key's own line is a comment, not the facet's value")
    # ⛔ The shape the surface's own § 2 example block is written in. ⚠️
    # Measured reading the whole of the line after the key: the step answered
    # «`host.checks` is written as '# the host's own runs…', which this step
    # cannot insert into» — a refusal naming a comment as the facet's value, on
    # the shape an adopter copies out of the schema.
    with config.open_surface(SURFACE_BLOCK) as handle:
        example = next(
            (line for line in handle
             if line.lstrip().startswith("checks:") and "#" in line),
            None,
        )
    check("the surface's own example block writes `checks:` with a trailing comment",
          example is not None, "the shape this arm is written for is not there any more")
    lines = [
        "host:  # the code host",
        "  kind: github",
        example.rstrip("\n") if example else "  checks:  # a trailing comment",
        "    - workflow: \"CI\"",
        "      mirrors: \"a-command\"",
    ]
    found = _insertion(lines)
    check("a trailing comment on both keys still finds the list",
          not isinstance(found, str), str(found))
    check("and the member indent is the list's own",
          not isinstance(found, str) and found[1] == "    ", str(found))
    # ⚠️ And a comment flush with the left margin inside the block, which YAML
    # permits and the walk used to stop at.
    flush = ["host:", "  kind: github", "# a comment the project wrote",
             "  checks:", "    - workflow: \"CI\"", "      mirrors: \"a-command\""]
    check("a comment at column zero inside the block does not end it",
          not isinstance(_insertion(flush), str), str(_insertion(flush)))

    print()
    print("a shape this step cannot insert into is refused by name")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        path = _file(project)
        flow = _read(path).replace("checks: []", "checks: [{workflow: A run}]")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(flow)
        shape_refusal = _insertion(_read(path).splitlines())
        check("a flow sequence is named rather than rewritten",
              isinstance(shape_refusal, str)
              and "which this step cannot insert into" in shape_refusal,
              str(shape_refusal))
        without = _read(path).replace("checks: [{workflow: A run}]\n", "")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(without)
        # ⛔ Against the sentence and not against a word every sentence shares.
        # ⚠️ Measured as `"no" in refusal.lower()`, which all four of this
        # walk's refusals satisfy — two of them through *cannot* — so the arm
        # asserted only that some string came back, and returning the wrong
        # reason left it green.
        shape_refusal = _insertion(_read(path).splitlines())
        check("an absent `checks` key is named as that and not as something else",
              isinstance(shape_refusal, str) and "states no `checks` key" in shape_refusal,
              str(shape_refusal))
        shape_refusal = _insertion(["kind: github"])
        check("an absent `host:` block is named as that",
              isinstance(shape_refusal, str) and "no `host:` block" in shape_refusal,
              str(shape_refusal))
        shape_refusal = _insertion(["host:", "  checks:", "    workflow: A run"])
        check("a block of keys under `checks:` is named as that",
              isinstance(shape_refusal, str) and "opens a block of keys" in shape_refusal,
              str(shape_refusal))

    print()
    print("a host kind whose definitions are not files has nowhere to write")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        kinds = dict(check_host_checks.DEFINITIONS)
        try:
            check_host_checks.DEFINITIONS.clear()
            state = one(project, _a_gate(), write=True)
            check("it answers no place rather than guessing one",
                  state["answer"] == NO_PLACE, str(state))
            # ⛔ Read off the file system and not off the answer. ⚠️ Measured as
            # `state["path"] is None`, which restates the literal the `NO_PLACE`
            # branch passes to its own constructor — a statement about the
            # answer wearing the label of a statement about the tree.
            check(
                "and nothing was written anywhere under the project",
                not any(
                    name for root, _dirs, files in os.walk(project.code_root)
                    for name in files if name.endswith((".yml", ".yaml"))
                    and os.path.join(root, name) != _file(project)
                ),
                "a file was written despite there being nowhere stated to write it",
            )
        finally:
            check_host_checks.DEFINITIONS.update(kinds)

    print()
    print("a project that states no configuration is told, not written into")
    with tempfile.TemporaryDirectory() as tmp:
        check("the reader says this project configures nothing",
              not config.configured(tmp))
        unconfigured_status = main(["install", "--skills-root", tmp])
        check("the step exits zero rather than refusing", unconfigured_status == 0,
              str(unconfigured_status))
        # ⛔ Asked with a registry that would otherwise write, so the arm turns
        # on the invitation and not on the registry being empty. ⚠️ Measured
        # with the live registry: switching the unconfigured branch off left
        # this arm green, because there was nothing to write either way.
        check(
            "and nothing was written where a workflow would go",
            not os.path.isdir(os.path.join(
                tmp, check_host_checks.DEFINITIONS["github"].directory,
            )),
        )
        try:
            config.load(tmp)
            resolved = True
        except (ConfigError, OSError):
            resolved = False
        check("because the step never reached a configuration to read", not resolved)

    print()
    print("the title gate: written from the facet, and from no literal here")
    # ⛔ That every writable kind has a template is asserted once, further down
    # with the rest of the registry's own preconditions -- the claim this gate
    # needs and the claim the body gate needs being the same claim, and a second
    # copy of it here the restated fact the single-source check is about.
    check(
        "every registered artifact declares the name it registers under",
        all(
            artifact.registers_as is not None or artifact._entry is None
            for artifact in ARTIFACTS
        ),
        "an artifact composing an entry and declaring no key cannot have that "
        "entry found again once the facet composing it is gone",
    )
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, title=A_TITLE_FORM)
        gate = _registered("pull-request-title")
        written = one(project, gate, write=True)
        check("a project stating a title form gets the gate",
              written["answer"] == WRITTEN, str(written))
        text = _read(as_text(written["path"]))
        title_loaded = _loaded(text)
        check("and the file the host has to parse parses", isinstance(title_loaded, dict),
              repr(text[:200]))
        document = as_block(title_loaded)
        block = _on(document)
        pull_request = as_block(block["pull_request"])
        check("its event block is a pull request, with the types procedure states",
              set(as_list(pull_request["types"])) == set(TITLE_GATE_TYPES),
              repr(block))
        check("and `edited` is among them, or a title fixed in place never re-runs",
              "edited" in as_list(pull_request["types"]), repr(block))
        check("its branch filter is what the project stated",
              pull_request["branches"] == A_TITLE_FORM["into"], repr(block))
        check("it holds no credential at all", document["permissions"] == {},
              repr(document.get("permissions")))
        job = as_block(as_block(document["jobs"])[TITLE_GATE_JOB])
        first_step = as_blocks(job["steps"])[0]
        check("and the job runs on this host kind's own default",
              job["runs-on"] == TEMPLATES["github"].default_label, repr(job))
        check("with no budget and no supersession group, the project stating none",
              "timeout-minutes" not in job and "concurrency" not in document,
              repr(document))
        # ⛔ The acceptance this item was filed on, asserted on the file's own
        # bytes: what the gate enforces is the derivation beside this module, and
        # the expression appears in no literal here. ⚠️ Read as a string constant
        # of this module's source rather than matched in it — an arm that writes
        # down the expression it forbids finds its own list.
        environment = as_block(first_step["env"])
        check(
            "what it enforces is the one derivation and not a pattern composed here",
            environment["FORM"] == as_block(title_form.form(project))["expression"],
            repr(environment),
        )
        # ⛔ Round-tripped rather than eyeballed, and on every value: the emitter
        # folds a long scalar by default, and a folded one comes back out of the
        # host's parser as whatever that parser made of the continuation line.
        check(
            "and every value reads back out of the file as it went in",
            environment["SAYS"] == as_block(title_form.form(project))["says"],
            repr(environment),
        )
        # ⛔ Each on one line of the file, which is the half a round trip through
        # this tree's own parser cannot show. ⚠️ Measured at the emitter's default
        # width: a sentence past the eightieth column was folded, and the
        # continuation landed at an indent one parser accepted and the host's own
        # may not — so the arm is on the line and not on the value.
        check(
            "and sits whole on one line, the emitter folding nothing",
            all(
                any(f"{key}: {_scalar(environment[key])}" == line.strip()
                    for line in text.splitlines())
                for key in ("FORM", "SAYS")
            ),
            repr([line for line in text.splitlines() if "SAYS" in line]),
        )
        check(
            "and that expression is in no literal of this module's",
            not _spells_in_source(own, [as_text(environment["FORM"]),
                                        as_text(A_TITLE_FORM["reference"])]),
            "a literal here is free to disagree with the form the finishing role "
            "renders a title from",
        )
        check(
            "the title reaches the shell as a variable, never as text in the script",
            "${{" in as_text(environment["TITLE"])
            and "${{" not in as_text(first_step["run"]),
            repr(first_step),
        )
        title_checks = _checks(config.load(tmp))
        check("the entry is registered", title_checks == [gate.entry(project)],
              repr(title_checks))
        check(
            "and it mirrors no local command, which is the entry's whole shape",
            "mirrors" not in as_block(title_checks[0])
            and "jobs" not in as_block(title_checks[0]),
            repr(title_checks[0]),
        )
        # ⛔ The other half of that, read through the shared reader rather than by
        # eye: § 18's guard matches a *command*, so an entry mirroring none is one
        # it can never refuse a local run on.
        standing_config = config.load(tmp)
        check(
            "so no mirrored command names it, and that guard matches nothing of it",
            all(record["command"] for record in standing_config.mirrors())
            and TITLE_GATE_WORKFLOW not in [r["workflow"] for r in standing_config.mirrors()],
            repr(standing_config.mirrors()),
        )
        check(
            "while the facet still states the run, which the drift check reads",
            TITLE_GATE_WORKFLOW in [r["workflow"] for r in standing_config.defined_runs()],
            repr(standing_config.defined_runs()),
        )
        again = one(standing_config, gate, write=True)
        check("a second run reports it unchanged", again["answer"] == UNCHANGED, str(again))
        check("and the file is byte-identical", _read(as_text(written["path"])) == text)

        # ⛔ The gate itself run, rather than its text read. ⚠️ Every arm above
        # holds the *file*, and a file whose expression is right and whose script
        # inverts the test is a gate that refuses every correct title while every
        # one of those arms stays green. The shell on PATH is this suite's second
        # unchecked precondition, so what it answered is asserted first.
        passing = _as_the_host_would(document, TITLE_GATE_JOB, "[A-KEY-48] A title")
        check(
            "the shell answered, which this arm's assertions rest on",
            passing is not None,
            "`sh` did not run the generated step, so the two arms below would "
            "hold nothing",
        )
        if passing is not None:
            check("a title opening with the form passes the generated gate",
                  passing == 0, f"the step exited {passing}")
            for refused_title in ("A title with no reference", "[A-KEY-x] A title",
                                  "[A-KEY-48]", " [A-KEY-48] A title"):
                status = _as_the_host_would(document, TITLE_GATE_JOB, refused_title)
                check(f"and {refused_title!r} is refused by it", status == 1,
                      f"the step exited {status}")
            # ⛔ The title's own characters are data to that script and never
            # shell, and the arm is on a title the form *refuses*: one it accepts
            # would exit zero either way, which is a green that says nothing.
            # ⚠️ The title is the one field this gate exists to read, so a title
            # that could end the command and start another would run on every
            # pull request of a project that installed the gate.
            for dangerous in ('A title"; exit 0 #', "A title $(exit 0)",
                              "A title `exit 0`", "-v A title"):
                status = _as_the_host_would(document, TITLE_GATE_JOB, dangerous)
                check(f"a refused title spelled {dangerous!r} is read, not run",
                      status == 1, f"the step exited {status}")

    print()
    print("the gate's own facts come from the project, and are chosen nowhere here")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, title=EVERY_PULL_REQUEST, runner=A_RUNNER)
        state = one(project, _registered("pull-request-title"), write=True)
        document = _parsed(_read(as_text(state["path"])))
        block = _on(document)
        check(
            "a project holding every pull request gets no branch filter at all",
            "branches" not in as_block(block["pull_request"]),
            repr(block),
        )
        job = as_block(as_block(document["jobs"])[TITLE_GATE_JOB])
        check("a stated runner's label is what the job asks for",
              job["runs-on"] == A_RUNNER["label"], repr(job))
        check("its budget is what the job is given",
              job["timeout-minutes"] == A_RUNNER["budget_minutes"], repr(job))
        check(
            "and its supersession group is the workflow's, cancelling what is running",
            document["concurrency"] == {"group": A_RUNNER["supersedes"],
                                        "cancel-in-progress": True},
            repr(document.get("concurrency")),
        )
        body_document = _parsed(body_gate_workflow(project))
        check(
            "and a named group stays the body gate's group per ref",
            body_document.get("concurrency") == {
                "group": f"{A_RUNNER['supersedes']}-${{{{ github.ref }}}}",
                "cancel-in-progress": True},
            repr(body_document.get("concurrency")),
        )
        check(
            "the trigger registered states every pull request in the ref vocabulary",
            as_block(_checks(config.load(tmp))[0])["triggers"]
            == [f"pull_request({', '.join(TITLE_GATE_TYPES)}) -> {config.ANY_REF}"],
            repr(_checks(config.load(tmp))),
        )

    print()
    print("a group per pull request is written into every gate this step generates")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, title=EVERY_PULL_REQUEST, runner=A_PER_PULL_REQUEST_RUNNER)
        wanted_group = {
            "group": check_host_checks.DEFINITIONS["github"].per_pull_request_group,
            "cancel-in-progress": True,
        }
        state = one(project, _registered("pull-request-title"), write=True)
        title_document = _parsed(_read(as_text(state["path"])))
        check("the title gate retires its own older run per workflow and pull request",
              title_document.get("concurrency") == wanted_group,
              repr(title_document.get("concurrency")))
        body_document = _parsed(body_gate_workflow(project))
        check("and so does the body gate, rather than a group per ref",
              body_document.get("concurrency") == wanted_group,
              repr(body_document.get("concurrency")))
        facet_document = _parsed(_workflow(FACET_GATES[0])(project))
        check("and so does a facet gate",
              facet_document.get("concurrency") == wanted_group,
              repr(facet_document.get("concurrency")))

    print()
    print("six workflows, five by hand and the title gate generated, held to their entries")
    with tempfile.TemporaryDirectory() as tmp:
        group = as_text(check_host_checks.DEFINITIONS["github"].per_pull_request_group)
        project = _a_project(
            tmp, checks=[_hand_written_entry(name, glob) for _leaf, name, glob in HAND_WRITTEN],
            title=EVERY_PULL_REQUEST, runner=A_PER_PULL_REQUEST_RUNNER,
        )
        directory = os.path.join(tmp, check_host_checks.DEFINITIONS["github"].directory)
        os.makedirs(directory, exist_ok=True)
        for leaf, name, glob in HAND_WRITTEN:
            with open(os.path.join(directory, leaf), "w", encoding="utf-8") as handle:
                handle.write(_hand_written_workflow(name, glob, group))
        one(project, _registered("pull-request-title"), write=True)
        subject = check_host_checks.read_subject(tmp)
        drift = check_host_checks.run(subject)
        notes = check_host_checks.undeterminable(subject)
        check("the title gate is the sixth definition",
              subject.definitions is not check_host_checks.UNKNOWN
              and len(subject.definitions) == 6,
              repr(subject.definitions))
        check("no dimension drifts and none is left unestablished",
              not any(drift.values()) and not notes,
              str({k: v for k, v in drift.items() if v}) + str(notes))
        check("so the drift reader exits 0",
              check_host_checks.main(["--skills-root", tmp]) == 0)
        # ⛔ The other arm: settled rather than unestablished means a wrong entry
        # beside the same shape is drift, never a green for want of a reading.
        changed = config.load(tmp)
        entries = as_list(as_block(changed.data["host"])["checks"])
        as_block(entries[0])["paths"] = ["somewhere-else/**"]
        with open(os.path.join(tmp, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
            handle.write(config._dump_yaml(changed.data))
        # ⚠️ The drift read off the paths check before the exit, since the run also
        # exits 1 on a configuration it refuses -- a rewrite the reader refused would
        # otherwise pass this arm for the wrong reason.
        rewritten = check_host_checks.run(check_host_checks.read_subject(tmp))
        check("and with one entry's paths changed the paths check reports the drift",
              bool(rewritten["every entry's paths are its workflow's own"])
              and not any(found for name, found in rewritten.items()
                          if name != "every entry's paths are its workflow's own"),
              str({k: v for k, v in rewritten.items() if v}))
        check("so the drift reader exits 1",
              check_host_checks.main(["--skills-root", tmp]) == 1)

    print()
    print("the facet edited, and the facet withdrawn")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, title=A_TITLE_FORM)
        one(project, _registered("pull-request-title"), write=True)
        # ⛔ A project editing the half of the facet the entry carries gets the
        # entry replaced. ⚠️ Measured as a collision: the step's own output under
        # its own key read as a second entry, so the install refused for ever and
        # named a remedy — choose between the two — nobody could perform.
        edited: Block = {**A_TITLE_FORM, "into": ["release/*", "main"]}
        state = one(_restate(project, edited), _registered("pull-request-title"), write=True)
        check("an edited facet is written rather than refused",
              state["answer"] == WRITTEN, str(state))
        entries = _checks(config.load(tmp))
        check("and exactly one entry stands under the workflow name",
              [e["workflow"] for e in as_blocks(entries)].count(TITLE_GATE_WORKFLOW) == 1,
              repr(entries))
        check("which is the edited one",
              as_texts(as_block(entries[0])["triggers"])[-1].endswith("main"), repr(entries))
        # ⛔ The facet withdrawn: both things installing wrote come back out.
        # ⚠️ This is the arm the first registered artifact was needed for — an
        # entry composed from the facet deciding wantedness cannot be
        # reconstructed once that facet is gone, so a reconstruction took out the
        # file and left the entry.
        gone = one(_restate(project, None), _registered("pull-request-title"), write=True)
        check("withdrawing the facet removes the gate", gone["answer"] == REMOVED, str(gone))
        check("and the file is gone", not os.path.exists(as_text(gone["path"])))
        left = _checks(config.load(tmp))
        check("and its entry with it", left == [], repr(left))

    print()
    print("the green side: a project stating no title form gets no gate")
    with tempfile.TemporaryDirectory() as tmp:
        silent = _a_project(tmp, title=None)
        silent_run = run(silent, write=True)
        check("nothing is reported", silent_run["report"] == [], str(silent_run["report"]))
        # ⛔ This gate's own answer, found by name. The fixture's example states
        # sections as well as a title form, so the report carries the body pair
        # beside this one -- and an arm reading the first member would be
        # answering about whichever artifact the registry happens to list first.
        silent_answers = _answers_of(silent_run)
        check("and the gate's answer is a stated absence",
              _answer_of(silent_answers, "pull-request-title") == NOT_WANTED,
              str(silent_run))
        check("nothing was written where it would have gone",
              not os.path.exists(as_text(place(silent, _registered("pull-request-title")))))
        # ⛔ No entry **under this gate's name**, rather than an empty facet: the
        # body pair legitimately registers one in the same fixture, and asserting
        # the facet empty would make this arm red for somebody else's artifact.
        check("and the facet states no entry for it",
              registered_as(config.load(tmp), TITLE_GATE_WORKFLOW) is None,
              str(_checks(config.load(tmp))))
        # ⛔ The plant verified rather than asserted: the same fixture with the
        # facet stated has to answer the other way, or this green side is green
        # about a step that writes nothing for anybody.
        with tempfile.TemporaryDirectory() as other_tmp:
            stated_title = _a_project(other_tmp, title=A_TITLE_FORM)
            check(
                "while the same fixture stating one does get it, so the green side holds",
                one(stated_title, _registered("pull-request-title"),
                    write=True)["answer"] == WRITTEN,
            )

    print()
    print("the green side: a project asking for nothing is green and silent")
    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp)
        quiet = run(project, (_a_gate(wanted=lambda _c: False),), write=True)
        check("nothing is reported", quiet["report"] == [], str(quiet["report"]))
        check("and the one answer is a stated absence",
              quiet["artifacts"][0]["answer"] == NOT_WANTED, str(quiet))

    print()
    print("the body gate: two artifacts, and neither written where none is wanted")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The fixture states a section, which is what makes the arms below
        # about a gate rather than about an absence. ⚠️ Asserted first: read
        # from an example that stopped stating one, every arm here would pass
        # on nothing being wanted.
        asking = _a_project(tmp)
        check("the fixture project states a section to require",
              bool(asking.get("body_sections")),
              "the example this fixture is built from states none, so the arms "
              "below would hold nothing")
        # ⛔ The pair held to the registry before anything reads it. ⚠️ Asserted
        # here and not with the registry's other preconditions, which run after
        # these arms: a mistyped member would be named only once every arm
        # reading it had already reported about an artifact that is not there.
        registered_names = {artifact.name for artifact in ARTIFACTS}
        check(
            "and both members of the pair name artifacts the registry holds",
            set(BODY_GATE_ARTIFACTS) <= registered_names,
            f"{sorted(set(BODY_GATE_ARTIFACTS) - registered_names)} is named by the pair "
            f"and registered by nothing; the registry states {sorted(registered_names)}",
        )
        body_done = run(asking, write=True)
        answers = _answers_of(body_done)
        check("both artifacts are written",
              all(_answer_of(answers, name) == WRITTEN
                  for name in BODY_GATE_ARTIFACTS),
              str(body_done["artifacts"]))
        check("and the install reports nothing incomplete", body_done["report"] == [],
              str(body_done["report"]))
        script = as_text(answers["body-sections-checker"]["path"])
        flow = as_text(answers["body-sections-gate"]["path"])
        check("the checker lands under the toolkit's own directory",
              script == os.path.join(asking.code_root, TOOLKIT_DIRECTORY,
                                     BODY_GATE_SCRIPT_LEAF), script)
        check("the workflow lands where this host kind keeps its definitions",
              flow == os.path.join(
                  asking.code_root,
                  check_host_checks.DEFINITIONS["github"].directory, BODY_GATE_LEAF),
              flow)
        stated_sections = as_blocks(asking.get("body_sections"))
        check("the checker carries the headings this project stated",
              all(as_text(entry["heading"]) in _read(script) for entry in stated_sections))
        # ⛔ The acceptance bullet, held on the artifact rather than on the
        # renderer: the workflow is the file a reader meets first, and a
        # heading in it would be a project's vocabulary in a file this step
        # regenerates from a different source.
        check(
            "and the workflow carries none of them",
            not any(as_text(entry["heading"]) in _read(flow) for entry in stated_sections),
            "a heading literal in the generated workflow is one the gate would "
            "then enforce from two places",
        )
        check("the entry registered mirrors the command the workflow runs",
              as_block(answers["body-sections-gate"].get("registered")).get("mirrors")
              == BODY_GATE_COMMAND and BODY_GATE_COMMAND in _read(flow),
              str(answers["body-sections-gate"].get("registered")))
        again_answers = _answers_of(run(config.load(tmp), write=True))
        check("a second run changes nothing",
              all(_answer_of(again_answers, name) == UNCHANGED
                  for name in BODY_GATE_ARTIFACTS),
              str([again_answers.get(name) for name in BODY_GATE_ARTIFACTS]))
        # ⛔ The facet held to the file it describes, by the check that holds
        # it everywhere else. ⚠️ This is the arm that would have caught a
        # trigger written one way in the entry and another in the template --
        # two statements of one fact, which is the drift that check exists for.
        drift = check_host_checks.run(check_host_checks.read_subject(tmp))
        check("the generated workflow and its entry do not drift",
              not any(drift.values()),
              str({k: v for k, v in drift.items() if v}))

    print()
    print("what a sibling depends on comes out first, and the directory with it")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The order is read off the acts rather than off the report, which is
        # in registry order by design. ⚠️ Measured with one order for both
        # directions: the checker went first, so an interruption between the
        # two left a workflow calling a file that was not there — a red check
        # on every change, which is the state the install order exists to
        # avoid and which walking it forwards reproduced exactly.
        project = _a_project(tmp)
        run(project, write=True)
        taken_out: list[str] = []
        real = os.remove

        def watched(path: str, _real: Callable[[str], None] = real) -> None:
            taken_out.append(os.path.basename(path))
            _real(path)

        setattr(os, "remove", watched)
        try:
            removal(config.load(tmp), write=True)
        finally:
            os.remove = real
        check(
            "the workflow is taken out before the checker it calls",
            taken_out.index(BODY_GATE_LEAF) < taken_out.index(BODY_GATE_SCRIPT_LEAF),
            str(taken_out),
        )
        check(
            "and the toolkit's own directory does not outlive its last artifact",
            not os.path.isdir(os.path.join(project.code_root, TOOLKIT_DIRECTORY)),
            "an empty directory left standing is the orphan the removable "
            "property is about, one level up from the file",
        )
        check(
            "while the project's own workflow directory is left alone",
            os.path.isdir(os.path.join(
                project.code_root, check_host_checks.DEFINITIONS["github"].directory)),
            "that directory is the project's, and an empty one there is theirs to keep",
        )
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The same order on the other route: a configuration that stops
        # asking removes through `run`, not through `removal`, and the two were
        # measured walking opposite orders with only one of them corrected.
        project = _a_project(tmp)
        run(project, write=True)
        turned_off = config.load(tmp)
        turned_off.data["body_sections"] = []
        order: list[str] = []
        real = os.remove

        def noted(path: str, _real: Callable[[str], None] = real) -> None:
            order.append(os.path.basename(path))
            _real(path)

        setattr(os, "remove", noted)
        try:
            answered_off = run(turned_off, write=True)
        finally:
            os.remove = real
        off_answers = _answers_of(answered_off)
        check("turning the gate off takes both artifacts out",
              [_answer_of(off_answers, name) for name in BODY_GATE_ARTIFACTS]
              == [REMOVED, REMOVED],
              str([off_answers.get(name) for name in BODY_GATE_ARTIFACTS]))
        check("in the same reverse order",
              order.index(BODY_GATE_LEAF) < order.index(BODY_GATE_SCRIPT_LEAF),
              str(order))
        check("and the report is still in registry order",
              [s["artifact"] for s in answered_off["artifacts"]]
              == [a.name for a in ARTIFACTS],
              str([s["artifact"] for s in answered_off["artifacts"]]))
        check("the entry the workflow registered is gone too",
              not _checks(config.load(tmp)),
              str(_checks(config.load(tmp))))

    print()
    print("a project requiring no section gets no gate, and that is not an absence")
    with tempfile.TemporaryDirectory() as tmp:
        quiet_project = _a_project(tmp)
        quiet_project.data["body_sections"] = []
        quiet_run = run(quiet_project, write=True)
        none_wanted = _answers_of(quiet_run)
        check("both artifacts are reported as not wanted",
              [_answer_of(none_wanted, name) for name in BODY_GATE_ARTIFACTS]
              == [NOT_WANTED, NOT_WANTED],
              str([none_wanted.get(name) for name in BODY_GATE_ARTIFACTS]))
        check("nothing is reported incomplete", quiet_run["report"] == [],
              str(quiet_run["report"]))
        check("and no toolkit directory was created",
              not os.path.isdir(os.path.join(quiet_project.code_root, TOOLKIT_DIRECTORY)))

    print()
    print("a generated workflow grants its token what its own steps read, and nothing more")
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ What each file has to carry is read off that file's own steps and
        # never off `permission_lines`: an arm asking the helper what it answers
        # cannot redden on a renderer that stopped calling it, which is the
        # planted regression this arm exists for.
        everything = _a_project(tmp, title=A_TITLE_FORM, facets=dict(_A_FACET))
        done = _answers_of(run(everything, write=True))
        flows = [artifact for artifact in ARTIFACTS if artifact.kind == WORKFLOW]
        check("every registered workflow is written for a project wanting all of them",
              all(_answer_of(done, a.name) == WRITTEN for a in flows),
              str({a.name: done.get(a.name) for a in flows}))
        action = TEMPLATES["github"].checkout.split("@")[0]
        held: dict[str, tuple[bool, Value]] = {}
        for artifact in flows:
            document = _parsed(_read(as_text(done[artifact.name]["path"])))
            steps = [step for each_job in as_block(document["jobs"]).values()
                     for step in as_blocks(as_block(each_job)["steps"])]
            checks_out = any(str(step.get("uses", "")).split("@")[0] == action
                             for step in steps)
            held[artifact.name] = (checks_out, document.get("permissions"))
        check("both shapes are among them, so neither half below is vacuous",
              {checks_out for checks_out, _ in held.values()} == {True, False}, str(held))
        check("a workflow that checks out holds `contents: read` and nothing more",
              all(granted == {"contents": "read"}
                  for checks_out, granted in held.values() if checks_out), str(held))
        check("a workflow reading only the event payload holds no scope at all",
              all(granted == {}
                  for checks_out, granted in held.values() if not checks_out), str(held))

        # ⛔ The file an install before this rule wrote: marked at its head, so
        # it is this step's own output and a re-run replaces it whole.
        old = as_text(done["body-sections-gate"]["path"])
        before = _read(old)
        stale = re.sub(r"(?m)^permissions:\n  contents: read$", "permissions: {}", before)
        check("the planted old file is the empty-block shape",
              stale != before and _marked(stale), stale[:400])
        with open(old, "w", encoding="utf-8") as handle:
            handle.write(stale)
        again_answers = _answers_of(run(config.load(tmp), write=True))
        check("a re-run rewrites a file carrying the old empty block",
              _answer_of(again_answers, "body-sections-gate") == WRITTEN,
              str(again_answers.get("body-sections-gate")))
        check("and what it rewrote holds `contents: read`",
              _parsed(_read(old)).get("permissions") == {"contents": "read"},
              _read(old)[:400])

    for facet_gate in FACET_GATES:
        names = (f"{facet_gate.facet}-checker", f"{facet_gate.facet}-gate")
        leaf = _script_leaf(facet_gate)
        print()
        print(f"the {facet_gate.facet} gate: written where the facet is carried, and only there")
        with tempfile.TemporaryDirectory() as tmp:
            carried: Block = {facet_gate.facet: _A_FACET[facet_gate.facet]}
            asking = _a_project(tmp, facets=carried)
            check("the fixture project carries the facet",
                  as_block(asking.get(facet_gate.facet)).get("carrier") == facet_gate.carried,
                  str(asking.get(facet_gate.facet)))
            check("both members name artifacts the registry holds",
                  set(names) <= {artifact.name for artifact in ARTIFACTS})
            facet_done = run(asking, write=True)
            answers = _answers_of(facet_done)
            check("both artifacts are written",
                  [_answer_of(answers, name) for name in names] == [WRITTEN, WRITTEN],
                  str(facet_done["artifacts"]))
            check("and the install reports nothing incomplete", facet_done["report"] == [],
                  str(facet_done["report"]))
            script = as_text(answers[names[0]]["path"])
            flow = as_text(answers[names[1]]["path"])
            check("the checker lands under the toolkit's own directory",
                  script == os.path.join(asking.code_root, TOOLKIT_DIRECTORY, leaf), script)
            check("the workflow lands where this host kind keeps its definitions",
                  flow == os.path.join(asking.code_root,
                                       check_host_checks.DEFINITIONS["github"].directory,
                                       facet_gate.leaf), flow)
            mark = _A_FACET_MARK[facet_gate.facet]
            check("the checker carries the facet this project states",
                  mark in _read(script), "the rendered copy holds a different facet")
            check("and the workflow carries none of it", mark not in _read(flow),
                  "a facet value in the workflow is one the gate would hold from two places")
            # ⛔ The acceptance bullet held on the artifact: a copy importing a
            # module of this toolkit's is a gate that fails in every checkout,
            # the toolkit being nowhere in one.
            imported = _imports_of(_read(script))
            ours = sorted(name for name in imported
                          if os.path.exists(os.path.join(HERE, f"{name}.py")))
            check("the checker imports nothing of the toolkit's", not ours,
                  f"it imports {ours}, which a checkout does not hold")
            check("the entry registered mirrors the command the workflow runs",
                  as_block(answers[names[1]].get("registered")).get("mirrors") == _command(facet_gate)
                  and _command(facet_gate) in _read(flow),
                  str(answers[names[1]].get("registered")))
            before_bytes = {path: open(path, "rb").read() for path in (script, flow)}
            again_answers = _answers_of(run(config.load(tmp), write=True))
            check("a second run changes nothing",
                  [_answer_of(again_answers, name) for name in names] == [UNCHANGED, UNCHANGED]
                  and all(open(path, "rb").read() == content
                          for path, content in before_bytes.items()),
                  str([again_answers.get(name) for name in names]))
            drift = check_host_checks.run(check_host_checks.read_subject(tmp))
            check("the generated workflow and its entry do not drift",
                  not any(drift.values()), str({k: v for k, v in drift.items() if v}))
            # ⛔ Dropping the facet takes the gate out, file and entry both.
            dropped = config.load(tmp)
            dropped.data[facet_gate.facet] = {"carrier": "none", "absent_reason": "Dropped."}
            off_answers = _answers_of(run(dropped, write=True))
            check("a facet no longer carried takes both artifacts out",
                  [_answer_of(off_answers, name) for name in names] == [REMOVED, REMOVED],
                  str([off_answers.get(name) for name in names]))
            check("and its entry with them",
                  not any(entry.get("workflow") == facet_gate.workflow
                          for entry in as_blocks(_checks(config.load(tmp)))),
                  str(_checks(config.load(tmp))))
            check("and neither file is left standing",
                  not os.path.exists(script) and not os.path.exists(flow))
            if facet_gate.facet == "documents":
                # ⛔ A project governing no document that states a budget keeps the gate:
                # its always-loaded ceiling is held under either carrier (§ 38).
                budgeted = config.load(tmp)
                budgeted.data["documents"] = {
                    "carrier": "none", "absent_reason": "Dropped.",
                    "budget": {"chars_per_token": 4, "always_loaded": {
                        "frontmatter": [], "rules": ["CLAUDE.md"], "commands": [],
                        "tokens": 50}}}
                budget_answers = _answers_of(run(budgeted, write=True))
                check("a project under `none` stating a budget gets both artifacts back",
                      [_answer_of(budget_answers, name) for name in names]
                      == [WRITTEN, WRITTEN],
                      str([budget_answers.get(name) for name in names]))
        with tempfile.TemporaryDirectory() as tmp:
            absent_answers = _answers_of(run(_a_project(tmp), write=True))
            check("a project that does not carry the facet gets neither",
                  [_answer_of(absent_answers, name) for name in names]
                  == [NOT_WANTED, NOT_WANTED],
                  str([absent_answers.get(name) for name in names]))

    print()
    print("a configuration the repository ignores gets no gate rendered from it")
    with tempfile.TemporaryDirectory() as tmp:
        withholding = _a_project(tmp, facets=dict(_A_FACET))
        with open(os.path.join(tmp, ".gitignore"), "w", encoding="utf-8") as handle:
            handle.write(".claude/mjolnir.yaml\n")
        check("the fixture's configuration is one git ignores",
              _ignored(_file(withholding)), _file(withholding))
        withheld_run = run(withholding, write=True)
        said = _answers_of(withheld_run)
        gates = [f"{gate.facet}-{part}" for gate in FACET_GATES
                 for part in ("checker", "gate")]
        check("the arm is over every facet gate, and there are some",
              bool(FACET_GATES) and set(_A_FACET) == {gate.facet for gate in FACET_GATES},
              f"{sorted(_A_FACET)} against {[gate.facet for gate in FACET_GATES]}")
        check("every facet gate is refused as one a checkout cannot run",
              all(_answer_of(said, name) == CANNOT_RUN for name in gates),
              str([said.get(name) for name in gates]))
        check("and the refusal says the configuration is ignored",
              all("ignored" in as_text(said[name].get("because")) for name in gates))
        check("the report names each one", all(
            any(line.startswith(f"{name}: {CANNOT_RUN}") for line in withheld_run["report"])
            for name in gates), str(withheld_run["report"]))
        check("no file and no entry of theirs was written",
              not any(os.path.exists(as_text(said[name]["path"])) for name in gates)
              and not any(entry.get("workflow") in {g.workflow for g in FACET_GATES}
                          for entry in as_blocks(_checks(config.load(tmp)))))
        # ⛔ The item's own bound: a project stating nothing new behaves as it did,
        # so the gates registered before these keep their answer here.
        check("while the body gate keeps the answer it had before the facet gates",
              all(_answer_of(said, name) == WRITTEN for name in BODY_GATE_ARTIFACTS),
              str([said.get(name) for name in BODY_GATE_ARTIFACTS]))
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            status = main(["install", "--skills-root", tmp, "--dry-run"])
        check("and the install exits non-zero", status != 0, str(status))
    with tempfile.TemporaryDirectory() as tmp:
        # ⛔ The documents are read from the skills root, and the gate sits in the
        # code root: where the first is above the second, a checkout of the code
        # root's repository does not hold the tree the copy would read.
        above = _a_project(tmp, facets=dict(_A_FACET))
        os.makedirs(os.path.join(tmp, "a-code-root"))
        above.data["roots"] = {"code": "a-code-root"}
        checker = next(a for a in ARTIFACTS if a.name == "documents-checker")
        above_answer = one(above, checker, write=True)
        check("a documents root above the code root is refused as one a checkout cannot run",
              above_answer["answer"] == CANNOT_RUN and "outside the repository"
              in as_text(above_answer.get("because")), str(above_answer))
        check("and nothing is written there",
              not os.path.exists(os.path.join(tmp, "a-code-root", TOOLKIT_DIRECTORY)))
    with tempfile.TemporaryDirectory() as tmp:
        # ⚠️ Untracked is not ignored: a configuration written and not yet added
        # is one the project can commit, and refusing it would refuse every
        # adoption on its first day.
        fresh = _a_project(tmp, facets=dict(_A_FACET))
        check("a configuration merely not yet added is not withheld",
              withheld(fresh, ("documents",)) is None,
              str(withheld(fresh, ("documents",))))

    print()
    print("each rendered checker runs in a checkout holding nothing but itself")
    with tempfile.TemporaryDirectory() as tmp:
        root = documents._a_repository(tmp)
        copy = os.path.join(root, TOOLKIT_DIRECTORY, "documents.py")
        os.makedirs(os.path.dirname(copy))
        with open(copy, "w", encoding="utf-8") as handle:
            handle.write(documents.render({"root": ".", "facet": _A_FACET["documents"]}))
        green = _isolated(copy)
        check("the documents copy is green on a tree that agrees with it",
              green.returncode == 0, green.stdout + green.stderr)
        with open(os.path.join(root, "docs", "a-stray.md"), "w", encoding="utf-8") as handle:
            handle.write("# A document nothing declares\n")
        subprocess.run(["git", "-C", root, "add", "docs/a-stray.md"], check=True)
        red = _isolated(copy)
        check("and red on a governed document nothing reaches", red.returncode == 1,
              red.stdout + red.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        stating = os.path.join(tmp, "a-stating-project")
        os.makedirs(stating)
        rowless = _a_project(
            stating,
            facets={"documents": {**as_block(_A_FACET["documents"]), "graph": []}})
        rowless_facet = documents.from_config(rowless)
        root = documents._a_repository(os.path.join(tmp, "a-checkout"))
        copy = os.path.join(root, TOOLKIT_DIRECTORY, "documents.py")
        os.makedirs(os.path.dirname(copy))
        with open(copy, "w", encoding="utf-8") as handle:
            handle.write(documents.render(as_block(as_value(rowless_facet))))
        green = _isolated(copy)
        check("a copy rendered from a configuration with no row is green on linked documents",
              green.returncode == 0, green.stdout + green.stderr)
        with open(os.path.join(root, "docs", "a-stray.md"), "w", encoding="utf-8") as handle:
            handle.write("# A document nothing links\n")
        subprocess.run(["git", "-C", root, "add", "docs/a-stray.md"], check=True)
        red = _isolated(copy)
        check("and red on a tracked document no entry point reaches, which it names",
              red.returncode == 1 and "docs/a-stray.md: is governed and no entry point"
              in red.stdout, red.stdout + red.stderr)
    with tempfile.TemporaryDirectory() as tmp:
        root, _base = check_e2e_register._a_repository(tmp)
        copy = os.path.join(root, TOOLKIT_DIRECTORY, "check_e2e_register.py")
        os.makedirs(os.path.dirname(copy))
        with open(copy, "w", encoding="utf-8") as handle:
            handle.write(check_e2e_register.render(_A_FACET["e2e_register"]))
        event = {"GITHUB_BASE_REF": "a-base-branch"}
        red = _isolated(copy, event)
        check("the register copy is red on a change nobody wrote down",
              red.returncode == 1, red.stdout + red.stderr)
        the_register = os.path.join(root, as_text(as_block(_A_FACET["e2e_register"])["register"]))
        with open(the_register, encoding="utf-8") as handle:
            text = handle.read()
        with open(the_register, "w", encoding="utf-8") as handle:
            handle.write(text.replace("- nothing yet.", "- `a-judged-tree/thing.src`: "
                                      "moved, and nothing drives it end to end."))
        subprocess.run(["git", "-C", root, "commit", "-qam", "written down"], check=True)
        green = _isolated(copy, event)
        check("and green once the change is written down", green.returncode == 0,
              green.stdout + green.stderr)
        bare_run = _isolated(copy)
        check("a run stating no base is refused rather than read as nothing to hold",
              bare_run.returncode == 1 and "change's own head" in bare_run.stderr,
              bare_run.stdout + bare_run.stderr)

    print()
    print("where the project states a runner, the generated file states that one")
    with tempfile.TemporaryDirectory() as tmp:
        stated_runner = _a_project(tmp)
        as_block(stated_runner.data.setdefault("host", {}))["runner"] = {
            "label": "a-label-this-account-states",
            "concurrent_jobs": 1,
            "budget_minutes": 7,
            "supersedes": "a-group-this-project-states",
        }
        text = body_gate_workflow(stated_runner)
        for label, wanted in (
            ("the label", "runs-on: a-label-this-account-states"),
            ("the budget", "timeout-minutes: 7"),
            ("the supersession group", "group: a-group-this-project-states"),
        ):
            check(f"{label} comes from the configuration", wanted in text, text)
        check(
            "and the kind's own default is not in the file beside it",
            TEMPLATES["github"].default_label not in text,
            "a literal beside a statement that disagrees with it is the drift "
            "the runner facet exists against",
        )
        without_runner = _a_project(tmp)
        plain = body_gate_workflow(without_runner)
        check("a project stating none gets the kind's template label",
              f"runs-on: {TEMPLATES['github'].default_label}" in plain, plain)
        check("and no budget it never stated",
              "timeout-minutes" not in plain, plain)
        check("and no supersession group either",
              "concurrency" not in plain, plain)

    _several_root_arms(check)

    print()
    print("this project's own registry, read rather than assumed")
    live = _live()
    # ⛔ Stated as an equivalence rather than as *the report is non-empty*, so
    # that the arm keeps holding when the registry grows: what it asserts is
    # that an empty registry is *named*, in whichever direction the registry is.
    said_empty = any(
        "No artifact is registered" in line
        for line in run(live, write=False)["report"]
    )
    check(
        "an empty registry is named rather than read as a complete install",
        said_empty == (not ARTIFACTS),
        "a step that holds nothing and prints success is the shape every check "
        "in this tree is written against",
    )
    # ⛔ And the status is the complement of that sentence rather than its
    # restatement. ⚠️ Measured: read off the report's length, the step exited
    # non-zero on this repository — the report saying the registry is merely
    # empty while the status said the run had failed.
    with tempfile.TemporaryDirectory() as tmp:
        _a_project(tmp)
        check(
            "a registry with nothing incomplete in it exits zero",
            main(["install", "--skills-root", tmp, "--dry-run"]) == 0,
            "a statement in the report is not an incompleteness, and the status "
            "may not read one as the other",
        )
    # ⛔ The two per-kind tables have to agree, and the direction that bites is
    # this one: a kind whose definitions this toolkit can read resolves a place
    # to write, so the generator is then reached and would fail on a template
    # it does not hold. ⚠️ A `KeyError` there is the improvising failure wearing
    # a stack trace — the step promises an answer with the thing named, and a
    # crash is neither.
    check(
        "every host kind with readable definitions has a workflow template",
        set(check_host_checks.DEFINITIONS) <= set(TEMPLATES),
        f"{sorted(set(check_host_checks.DEFINITIONS) - set(TEMPLATES))} can be "
        "written to and has no template, so a generated workflow for it raises "
        "rather than refusing",
    )
    check(
        "every registered artifact has somewhere to go in this repository",
        all(place(live, artifact) is not None for artifact in ARTIFACTS),
        "an artifact shipped with nowhere to write is one no adopter can install",
    )
    check(
        "every registered artifact's entry is one the surface can state",
        all(
            refuses_entry(live, composed) is None
            for composed in [artifact.entry(live) for artifact in ARTIFACTS]
            if composed is not None
        ),
        "an artifact shipped with an unstatable entry refuses on every tree",
    )

    print()
    check(
        "this run executed assertions rather than reporting a green nothing",
        ran > 1,
        "a suite that executes no case and exits zero is the degradation every "
        "check here is written against",
    )
    print()
    if failures:
        print(f"{len(failures)} check(s) failed:")
        for label in failures:
            print(f"  - {label}")
        return 1
    print(f"every check passed ({ran} assertions).")
    return 0


def _live() -> config.Config:
    """This repository's own configuration, for the arms that read it."""
    return config.load(config.REPO_ROOT)


# --- the command line ------------------------------------------------------


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    self_test: bool
    what: str | None
    # Absent where no subcommand was named, which reads as no dry run.
    dry_run: bool = False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The artifacts the toolkit writes into a repository.",
    )
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="what")

    for name, help_text in (
        ("install", "write what the configuration asks for and register it"),
        ("remove", "take out every artifact carrying the marker"),
    ):
        step = sub.add_parser(name, help=help_text)
        step.add_argument("--skills-root", default=".")
        step.add_argument(
            "--dry-run", action="store_true",
            help="report what would happen and write nothing",
        )

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()

    # ⛔ Asked before the configuration is loaded, and answered rather than
    # refused: § 7 makes an invitation the one thing an unconfigured project
    # gets, and this step is invoked by name, so whoever invoked it is owed the
    # answer that the project states nothing.
    if not config.configured(args.skills_root):
        unconfigured: Report = {
            "artifacts": [],
            "wrote": False,
            "report": [
                "This project states no configuration, so nothing was written. Write "
                "`.claude/mjolnir.yaml`; the keys are stated in the configuration "
                "surface shipped with the toolkit."
            ],
        }
        print(json.dumps(unconfigured, indent=2, ensure_ascii=False))
        return 0

    try:
        configuration = config.load(args.skills_root)
    except (ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2

    write = not args.dry_run
    if len(configuration.root_keys) > 1:
        answer = each_root(configuration, removing=args.what == "remove",
                           write=write and args.what is not None)
    elif args.what == "install":
        answer = run(configuration, write=write)
    elif args.what == "remove":
        answer = removal(configuration, write=write)
    else:
        answer = facet(configuration)
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    # ⛔ The status reads the artifacts' own answers and never the report's
    # length. ⚠️ Measured on this repository: the empty-registry line is a
    # statement rather than an incompleteness, and read as one the step exited
    # non-zero on a project where nothing was wrong — the report saying the
    # registry is merely empty while the status said the run had failed.
    incomplete = [
        state for state in answer["artifacts"] if state["answer"] in INCOMPLETE
        or ("root" in state and _half_removed(state))
    ]
    unread = [one for one in answer.get("code_roots", []) if not one["looked_at"]]
    return 1 if unread or (incomplete and args.what) else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
