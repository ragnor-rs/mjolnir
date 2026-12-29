#!/usr/bin/env python3
"""Hold `host.checks` to the host's own workflow definitions.

The rule is
`plugins/mjolnir/config/schema.md § 2 -> The facet against the host's own definitions`,
which states it and carries the argument behind it. Neither is restated here.

⛔ Six dimensions are compared, the first four in both directions, because
neither direction shows from the other's output: the **name** an entry is keyed
on, the **triggers** that start the run, the **paths** it covers and in which of
§ 2's two senses, the **change filter** where checks are selected, the **jobs**
an entry names where it states them, and the **runner** the project states its
jobs run on. A renamed workflow leaves an entry naming a run the host does not
make *and* a run no entry names, and a check reading one side only reports half
of it.

⚠️ **The runner dimension is the project's rather than an entry's**, and is the
one dimension a project may legitimately have nothing on either side of: § 2
keeps the host kind's default label off the surface, so a project stating no
`host.runner` has nothing for a file to be held to, and this check stands silent
on it rather than guessing a label and reporting drift on a correct project.

⛔ Nothing here is a verdict about the code. A drifted facet misdirects every
consumer that reads it -- the guards that refuse a local run on the strength of a
host run, the reviewing role driving those runs green, the finishing role
refusing to merge without them -- so what this holds is the statement, not the
change.

⛔ **It states facts and never edits.** Neither the facet nor a workflow file is
written, moved or reformatted: which of the two sides is wrong is a person's
call, and a check that picked one would have to be believed about a repository's
continuous integration.

⚠️ **Three answers, and only one of them is green.** The facet and the
definitions agree; they disagree, which is drift; or a dimension could not be
established, which is reported as itself and is never read as agreement -- § 2's
rule that absence of signal is not an answer, arriving at the facet instead of at
a run. `checks: []` is the fourth reading and the one with nothing to compare:
the project has stated that every verdict is local, so this check has no subject
rather than a green one.

⚠️ **Port-shaped.** A host kind whose workflow definitions are not files a reader
can open has no subject here either, and the dimension is undeterminable rather
than absent. What each kind keeps where is `DEFINITIONS` below and is the only
host fact in this file.

⚠️ **What the configuration reader has already refused is not re-refused.**
`config.py` holds every entry to being a mapping with a non-blank `workflow`, to
stating `mirrors` or `jobs` and never both, to one command per `mirrors`, and to
a trigger list and a path filter of the right shape (§ 2). This file reads those
values and compares them; an entry it would have to defend against never
reaches it.

Usage:
    check_host_checks.py              hold the facet to the host's own definitions
    check_host_checks.py --self-test  assert each check reddens on each planted
                                      violation, that each planted absence is
                                      reported rather than passed, that each
                                      planted exemption stays green and that the
                                      reader is linear, then hold the facet
"""

from __future__ import annotations

import argparse
import copy
import enum
import os
import sys
import time
from typing import Callable, Final, FrozenSet, NamedTuple, Optional, Tuple, Union

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader of the surface, and the one trigger grammar

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - environment, not logic
    sys.exit(
        "check_host_checks.py needs PyYAML to read a workflow definition.\n"
        "Install it with: python3 -m pip install pyyaml"
    )


class Where(NamedTuple):
    """Where a host kind keeps its workflow definitions, and what a job of one carries."""

    directory: str
    extensions: tuple[str, ...]
    # Whether a job of a workflow carries a path filter of its own. ⛔ § 2 lets a
    # `jobs` member state `paths`, for a host whose jobs are filtered one by one;
    # a kind whose jobs carry none cannot be asked, so a member stating one is
    # reported undeterminable rather than compared against nothing.
    job_paths: bool
    # The group § 2's `supersedes: {per: pull_request}` stands for on this kind:
    # one per workflow and per pull request, a run no pull request started
    # falling back to its own id. ⛔ A host fact held here once, so the installer
    # writing a workflow and this reader comparing one read the same text.
    per_pull_request_group: str
    # The events this kind starts on no change and filters on no path. ⛔ An
    # event named here that carries no path key is left out of the one-filter
    # comparison: it cannot state the filter its siblings carry, so its absence
    # is the host's grammar and not a second filter. Matched by exact name.
    unfiltered_events: frozenset[str]


# ⛔ The only host facts in this file, and a kind absent from it keeps its
# definitions somewhere this reader cannot open -- which is an answer (§ 2) and
# not a gap. Adding a kind here is adding a reader for its files, never a default.
DEFINITIONS: dict[str, Where] = {
    "github": Where(
        os.path.join(".github", "workflows"), (".yml", ".yaml"), job_paths=False,
        per_pull_request_group=(
            "${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}"
        ),
        unfiltered_events=frozenset({"workflow_dispatch"}),
    ),
}

# A dimension this reader could not establish. ⛔ Distinct from `None`, which is
# a dimension read and found empty: a workflow stating no path filter and a
# workflow whose filter could not be read are the two readings § 2 refuses to
# collapse, and one object for both is how they collapse.
class Unknown(enum.Enum):
    """The type of `UNKNOWN`, its one member, so a field can say it may hold it."""

    UNKNOWN = "unknown"


UNKNOWN: Final = Unknown.UNKNOWN

# The keys a host event block may carry that no trigger pattern and no path
# filter can state, each against the dimension it leaves undeterminable. ⛔ The
# dimension is *killed* and not merely annotated: a workflow excluding a set of
# refs fires on refs the facet cannot enumerate, so comparing the triggers it
# **can** state reports drift on an entry that is as right as the facet lets it
# be -- the one outcome ruling 15 of `docs/divergences-and-rulings.md` rules out.
UNSTATABLE = {
    "branches-ignore": "triggers",
    "tags": "triggers",
    "tags-ignore": "triggers",
}

# The two keys a host event block writes a path filter under, each against the
# sense § 2 states it in -- `True` being the excluding sense. ⛔ The host's own
# spellings, which belong in this file and nowhere else: this is the reader of
# the host's own definitions, while the facet carries the sense in its value's
# *shape* and names no key of the host's at all.
#
# ⚠️ `paths-ignore` was in the table above until the facet had a form for it,
# which is the one entry of that table a configuration could do something about:
# the others name refs the facet cannot enumerate, and this one named a sense it
# simply did not state.
PATH_KEYS = {"paths": False, "paths-ignore": True}

# What opens a host expression, evaluated when the run starts rather than when
# the file is read. ⛔ A runner label, a budget or a supersession group written
# with one in it is a fact about the run and not about the file, so the
# dimension is reported undeterminable rather than compared as text: a project
# whose jobs do land where it says would otherwise read as drifted, which is the
# one outcome ruling 15 of `docs/divergences-and-rulings.md` rules out.
AN_EXPRESSION = "${{"


def stated_group(runner: reader.Block | None, where: Where | None) -> str | None:
    """The concurrency group `host.runner.supersedes` states on this kind, or `None`.

    A named group is its own text; `per: pull_request` is the kind's
    `per_pull_request_group`; an omitted key, an omitted block or a kind this
    file has no facts for is `None`. ⛔ The one derivation of the group, read by
    the installer writing a gate and by the comparison below alike.
    """
    if runner is None:
        return None
    supersedes = runner.get("supersedes")
    if isinstance(supersedes, str):
        return supersedes
    if isinstance(supersedes, dict):
        return where.per_pull_request_group if where is not None else None
    return None


def _per_pull_request(runner: reader.Block | None) -> bool:
    """Whether the facet states the mapping form of `supersedes` (§ 2)."""
    return runner is not None and isinstance(runner.get("supersedes"), dict)


def _without_expression_spacing(group: str) -> str:
    """`group` with the whitespace inside each `${{ }}` dropped, for an evaluated group."""
    pieces: list[str] = []
    rest = group.strip()
    while AN_EXPRESSION in rest:
        before, _, after = rest.partition(AN_EXPRESSION)
        inside, closed, rest = after.partition("}}")
        pieces.append(before + AN_EXPRESSION + "".join(inside.split()) + closed)
    return "".join(pieces) + rest

# What a trigger states as its ref where the event block filters on none (§ 2).
# ⛔ Read from the module that holds the trigger grammar rather than spelled
# again here: a second literal for one vocabulary is this surface's own defect
# class, and the facet beside `triggers` that states its refs in this same
# vocabulary reads it from there too.
ANY_REF = reader.ANY_REF


# One trigger as § 2 states it and the comparison holds it: the event, its types
# as a set or `None` where the event block states no `types:`, and the ref.
Trigger = Tuple[str, Optional[FrozenSet[str]], str]

# A path filter in the record shape the reader normalises an entry's own into --
# its sense under `reader.EXCLUDING` and its globs.
Filter = reader.Block

# What one workflow file states as its event block's path filter: the filter,
# `None` where it states none, or `UNKNOWN`.
FilterReading = Union[Filter, None, Unknown]


class Unstatable(RuntimeError):
    """A dimension this reader could not establish, with the reason named.

    ⛔ Never a pass and never drift. An entry whose trigger does not parse and a
    workflow whose event block cannot be walked each leave a comparison holding
    nothing, which § 2 makes *no answer* rather than agreement.
    """


# --- reading one workflow definition ---------------------------------------


class Definition:
    """One workflow file, read for the four things an entry states about it.

    Every field is either the value the file states, `None` where it states
    none, or `UNKNOWN` where this reader could not establish it. ⚠️ `unstatable`
    carries the reasons, one per fact, so a report names the key rather than the
    file alone.
    """

    def __init__(self, path: str):
        self.path = path
        self.name: str | Unknown = UNKNOWN
        self.triggers: set[Trigger] | Unknown = UNKNOWN
        self.paths: FilterReading = UNKNOWN
        self.filters: dict[str, Filter | None] = {}
        self.split = ""
        self.jobs: set[str] | Unknown = UNKNOWN
        self.steps: dict[str, list[reader.Block]] = {}
        self.shown: dict[str, str] = {}
        # § 2's runner dimension, read per job rather than per file: a label is
        # a job's key and a workflow may spread its jobs across runners, so a
        # single value here would answer about whichever job came first.
        # `UNKNOWN` against a job is that job's own undeterminable reading, and
        # `None` is the job stating nothing -- the two § 2 refuses to collapse.
        self.runners: dict[str, str | None | Unknown] = {}
        self.budgets: dict[str, int | None | Unknown] = {}
        # The supersession group is the workflow's, the host putting it on the
        # document. ⚠️ Two facts rather than one: a group that does not cancel
        # what is in progress supersedes nothing, so the pair is what the facet's
        # `supersedes` is compared against.
        self.group: str | None | Unknown = UNKNOWN
        self.cancels_in_progress: bool | Unknown = UNKNOWN
        # Whether the group is an expression the host evaluates when the run
        # starts. ⛔ Kept with its text rather than read as unknown: under § 2's
        # `per: pull_request` the stated group is itself one, and the text is
        # what agrees or drifts; under a named group it stays unestablished.
        self.group_evaluated = False
        self.unstatable: list[str] = []
        # ⛔ The runner dimension's reasons are kept apart from the four above,
        # and that is not tidiness: a project stating no `host.runner` has
        # nothing for a file to be held to, so a job whose label is an
        # expression leaves *nothing* undeterminable there. Folded into
        # `unstatable` these would deny such a project its green forever, over a
        # comparison it never asked for. Each is tagged with the key it kills,
        # and `undeterminable` emits only the ones the facet states.
        self.runner_unstatable: list[tuple[str, str]] = []

    def __repr__(self) -> str:  # pragma: no cover - diagnostics
        return f"<Definition {self.path} name={self.name!r}>"


def _sequence(value: reader.Value, key: str) -> list[str]:
    """A host key's value as the list of strings it states, in either shape.

    A host writes `branches: [main]` and `branches:` with a block sequence under
    it to mean one thing, and a single pattern as a bare scalar. ⛔ A shape that
    is neither is raised rather than coerced: a mapping read as a one-element
    list is the plausible-looking wrong answer this whole file is against.

    ⛔ **The key is named in the refusal and is required of every caller**, which
    `Definition`'s own contract already promised -- one reason per fact, naming
    the key rather than the file alone. ⚠️ Measured by review: an unreadable
    path value reported *states {'a': 1}, which is neither a pattern nor a list
    of them* against the file, with neither the key nor the dimension in it, and
    the note was unactionable for the person who had to go and look.
    """
    if value is None:
        return []
    if isinstance(value, (str, int, float, bool)):
        return [str(value)]
    if isinstance(value, list) and all(
        isinstance(member, (str, int, float, bool)) for member in value
    ):
        return [str(member) for member in value]
    raise Unstatable(
        f"states `{key}:` as {value!r}, which is neither a pattern nor a list of them"
    )


def read_definition(
    text: str | Exception, path: str, where: Where | None = None
) -> Definition:
    """One workflow file's four facts, read from its text -- or from why it has none.

    ⛔ A file this cannot read yields a `Definition` whose fields are `UNKNOWN`
    and whose reasons are named -- never an empty one. An unreadable definition
    takes every entry keyed on it out of the comparison, and a comparison with
    nothing in it reports green.

    ⚠️ The event block arrives under `True` rather than under `"on"`: `on` is a
    boolean in the YAML version the parser implements, so the host's own key
    spelling resolves to one. Both are looked up, because a file that quotes the
    key states the string.

    `where` is the kind's facts, for the events its grammar starts on no change;
    without it every event is held to the one-filter comparison.
    """
    found = Definition(path)

    if isinstance(text, Exception):
        # ⛔ A definition the sweep could not open, kept as the reason rather
        # than dropped from the set: a file left out reads as a file that is not
        # there, which is the one reading that turns an unheld entry into a
        # green one.
        found.unstatable.append(f"is there and could not be read ({text})")
        return found

    try:
        loaded: object = yaml.safe_load(text)
    except yaml.YAMLError as error:
        found.unstatable.append(f"is not valid YAML -- {' '.join(str(error).split())}")
        return found
    try:
        parsed = reader.as_value(loaded)
    except ValueError as error:
        found.unstatable.append(f"holds a value this reader cannot walk -- {error}")
        return found
    if not isinstance(parsed, dict):
        found.unstatable.append("is empty, or is not a block of keys")
        return found
    document = parsed

    name = document.get("name")
    if isinstance(name, str) and name.strip():
        found.name = name.strip()
    else:
        # ⛔ Reported rather than derived from the path. The host names such a
        # workflow by its file path, and writing that derivation here would put a
        # second statement of the host's own naming rule in this file -- wrong the
        # next time the host changes it, and wrong silently.
        found.unstatable.append(
            "states no `name:`, so the name every entry is keyed on cannot be read from it"
        )

    jobs = document.get("jobs")
    if isinstance(jobs, dict):
        # ⛔ The keys of the `jobs` block and never of the document: a top-level
        # key read as a job id makes `concurrency` a job, and an entry naming one
        # then passes a check that was supposed to catch it.
        found.jobs = {str(job) for job in jobs}
        for job, body in jobs.items():
            _runner_of(str(job), body, found)
            if isinstance(body, dict):
                found.steps[str(job)] = reader.as_blocks(body.get("steps"))
                found.shown[str(job)] = reader.as_text(body.get("name")) or str(job)
    else:
        found.unstatable.append("states no `jobs:` block this reader can walk")

    # ⛔ After the jobs walk and not before it: the host lets a job carry a
    # `concurrency` of its own, and a file written that way states a group this
    # reader is looking for one level up. Read at the document alone it comes
    # back as *no group*, which is drift reported against a project that is
    # correct -- red forever with no edit that clears it.
    _supersession(document, jobs if isinstance(jobs, dict) else {}, found)

    # ⚠️ Keyed as the parser read the keys, which is how `True` reaches here at
    # all: the reader's `Block` names its keys as text, and this one is not.
    keyed: dict[object, reader.Value] = {key: value for key, value in document.items()}
    if True in keyed:
        block = keyed[True]
    elif "on" in keyed:
        block = keyed["on"]
    else:
        found.unstatable.append(
            "states no event block, so nothing in it says what starts the run"
        )
        return found

    try:
        found.triggers, found.paths = _derive(
            block, found, where.unfiltered_events if where is not None else frozenset()
        )
    except Unstatable as reason:
        found.unstatable.append(str(reason))
    return found


def _runner_of(job: str, body: reader.Value, found: Definition) -> None:
    """One job's runner label and budget, or why neither could be established.

    ⛔ Three readings per key and not two, which is § 2's rule arriving at a
    job: the value the file states, `None` where the job states none -- which is
    drift against a facet that states one, the host's own fallback being
    whatever it is -- and `UNKNOWN` where the file says something this reader
    may not compare as text.

    ⚠️ A list of labels is `UNKNOWN` rather than drift. The host admits one, and
    § 2's `label` is singular, so a job written that way states something the
    facet has no form for -- and reporting drift against it is red forever with
    no edit that clears it.
    """
    if not isinstance(body, dict):
        found.runners[job] = UNKNOWN
        found.budgets[job] = UNKNOWN
        for key in ("label", "budget"):
            found.runner_unstatable.append((
                key,
                f"states the `{job}` job as {body!r}, which this reader cannot walk for "
                f"the runner it asks for",
            ))
        return

    label = body.get("runs-on")
    if label is None:
        found.runners[job] = None
    elif isinstance(label, str) and AN_EXPRESSION not in label:
        found.runners[job] = label.strip()
    else:
        found.runners[job] = UNKNOWN
        found.runner_unstatable.append((
            "label",
            f"states the `{job}` job's `runs-on:` as {label!r}, which is a fact about the "
            f"run rather than about the file -- an expression the host evaluates, or a set "
            f"of labels where § 2 states one",
        ))

    budget = body.get("timeout-minutes")
    if budget is None:
        found.budgets[job] = None
    elif isinstance(budget, bool) or not isinstance(budget, int):
        found.budgets[job] = UNKNOWN
        found.runner_unstatable.append((
            "budget",
            f"states the `{job}` job's `timeout-minutes:` as {budget!r}, which is not a "
            f"whole number of minutes this reader can compare against a stated budget",
        ))
    else:
        found.budgets[job] = budget


def _supersession(document: reader.Block, jobs: reader.Block, found: Definition) -> None:
    """The workflow's concurrency group, and whether it retires what is running.

    ⛔ Two facts and not one. A group with nothing cancelling in progress
    supersedes nothing, so a file that states the stated group and lets both
    runs finish is drift against a facet saying a newer run retires an older --
    and a comparison on the group alone would call that agreement.

    ⛔ **A job carrying a `concurrency` of its own kills the dimension.** The
    host puts the key at both levels and the facet states one group for the
    workflow, so a file that supersedes per job states something the facet has
    no form for. ⚠️ Measured as a false drift: read at the document alone such a
    file comes back as stating *no group*, and the comparison then reports a
    correct project wrong, with no edit that clears it.
    """
    per_job = sorted(
        str(job) for job, body in jobs.items()
        if isinstance(body, dict) and "concurrency" in body
    )
    if per_job:
        found.runner_unstatable.append((
            "supersedes",
            "states a `concurrency:` on the "
            + ", ".join(f"`{job}`" for job in per_job)
            + f" job{'s' if len(per_job) > 1 else ''}, and § 2 states one group for the "
            f"whole workflow -- so what a newer run would retire cannot be compared "
            f"against what the facet states",
        ))
        return
    block: reader.Value = document.get("concurrency")
    if block is None:
        found.group, found.cancels_in_progress = None, False
        return
    if isinstance(block, str):
        block = {"group": block}
    if not isinstance(block, dict):
        found.runner_unstatable.append((
            "supersedes",
            f"states `concurrency:` as {block!r}, which this reader cannot walk for the "
            f"group a newer run would retire an older one in",
        ))
        return
    group = block.get("group")
    if not isinstance(group, str):
        found.runner_unstatable.append((
            "supersedes",
            f"states its concurrency group as {group!r}, which this reader cannot walk for "
            f"the group a newer run would retire an older one in",
        ))
        return
    found.group = group.strip()
    found.cancels_in_progress = bool(block.get("cancel-in-progress"))
    if AN_EXPRESSION in group:
        # ⛔ Filed under a key of its own: an evaluated group is unestablished
        # only against a named group, and agrees or drifts as text against
        # `per: pull_request`, whose group is itself an expression (§ 2).
        found.group_evaluated = True
        found.runner_unstatable.append((
            "group-expression",
            f"states its concurrency group as {group!r}, which is a fact about the run "
            f"rather than about the file -- an expression the host evaluates when it starts, "
            f"held against the named group `host.runner.supersedes` states",
        ))


def _derive(
    block: reader.Value, found: Definition, unfiltered: frozenset[str] = frozenset()
) -> tuple[set[Trigger] | Unknown, FilterReading]:
    """(triggers, the event block's path filter) from a host's own `on:` block.

    The trigger set is § 2's: one member per (event, types, ref), with `*` for an
    event the block filters on no ref. ⚠️ A `branches:` list of several patterns
    is several triggers of one event sharing its types, which is the list the
    facet already exists for rather than a shape it cannot state.

    The filter comes back in the record shape the reader normalises an entry's
    own into -- its sense and its globs -- so the comparison below holds one
    shape against another. ⛔ A block stating **both** of the host's path keys
    for one event kills the dimension rather than being read on the one the
    facet can spell: § 2 makes an entry's filter one sense or the other, so such
    a file states something no entry has a form for, and comparing half of it
    would report drift on the strength of what was not read.

    ⛔ An event named in `unfiltered` -- one the kind starts on no change and
    filters on no path -- that carries no path key is left out of the one-filter
    comparison: it cannot state its siblings' filter, so its bare form is not a
    second filter. Written with a path key it is compared as written.
    """
    events: dict[str, reader.Value]
    if isinstance(block, str):
        events = {block: None}
    elif isinstance(block, list) and all(isinstance(event, str) for event in block):
        events = {event: None for event in reader.as_texts(block)}
    elif isinstance(block, dict):
        events = {str(event): value for event, value in block.items()}
    else:
        raise Unstatable(f"states an event block this reader cannot walk ({block!r})")

    triggers: set[Trigger] = set()
    filters: list[tuple[bool, tuple[str, ...]] | None] = []
    killed: set[str] = set()
    for event, value in events.items():
        types: frozenset[str] | None = None
        refs: list[str] = [ANY_REF]
        filtered: tuple[bool, tuple[str, ...]] | None = None
        if isinstance(value, dict):
            for key, dimension in UNSTATABLE.items():
                if key in value:
                    killed.add(dimension)
                    found.unstatable.append(
                        f"filters `{event}` on `{key}:`, which no entry has a form for, so its "
                        f"{dimension} cannot be compared against what the facet states"
                    )
            if "types" in value:
                types = frozenset(_sequence(value["types"], "types"))
            if "branches" in value:
                refs = _sequence(value["branches"], "branches") or [ANY_REF]
            written = [key for key in PATH_KEYS if key in value]
            if len(written) > 1:
                killed.add("paths")
                found.unstatable.append(
                    f"filters `{event}` on "
                    + " and ".join(f"`{key}:`" for key in written)
                    + ", and an entry states one sense of a path filter or the other (§ 2) -- so "
                    f"what the run watches cannot be compared against what the facet states"
                )
            elif written:
                globs = tuple(_sequence(value[written[0]], written[0]))
                # ⛔ A path key carrying no glob kills the dimension rather than
                # being compared as a filter that names nothing. ⚠️ Measured by
                # review: read as a filter, such a file is drift **no edit
                # clears** -- the entry that would match it states a filter with
                # an empty list, which the reader refuses at that key in either
                # sense, so there is no configuration that agrees with the file.
                if not globs:
                    killed.add("paths")
                    found.unstatable.append(
                        f"filters `{event}` on `{written[0]}:` with no glob in it, and § 2 "
                        f"states each sense of a filter as a list of globs -- an entry has no "
                        f"form for a filter naming none, so what the run covers cannot be "
                        f"compared against what the facet states"
                    )
                else:
                    filtered = (PATH_KEYS[written[0]], globs)
        elif value is not None:
            raise Unstatable(f"states `{event}` as {value!r}, which this reader cannot walk")
        for ref in refs:
            triggers.add((event, types, ref))
        if event in unfiltered and not (
            isinstance(value, dict) and any(key in value for key in PATH_KEYS)
        ):
            continue
        filters.append(filtered)
        found.filters[event] = (
            None if filtered is None else {reader.EXCLUDING: filtered[0], "globs": [*filtered[1]]})

    # ⛔ One filter for the whole event block, because an entry carries one
    # `paths` for the whole entry (§ 2). A workflow filtering its events
    # differently states something the facet has no form for, so the dimension is
    # undeterminable rather than compared against whichever event came first.
    distinct = set(filters)
    if len(distinct) > 1:
        killed.add("paths")
        found.split = (
            "filters its events differently from one another, and an entry states one "
            "`paths` for the whole event block"
        )
    only = distinct.pop() if len(distinct) == 1 else None
    stated: FilterReading = (
        None if only is None
        else {reader.EXCLUDING: only[0], "globs": [*only[1]]}
    )
    return (
        UNKNOWN if "triggers" in killed else triggers,
        UNKNOWN if "paths" in killed else stated,
    )


# --- reading the facet's own side ------------------------------------------


def stated_triggers(run: reader.Block) -> set[Trigger] | Unknown:
    """The (event, types, ref) set one entry states, or `UNKNOWN` where it states none.

    ⛔ Through the one grammar (§ 2), imported rather than spelled again: a
    second parse of this pattern is the two vocabularies § 17 refuses for the
    half of the mapping it owns, arriving as behaviour instead of as text.

    ⚠️ An entry with no `triggers` key leaves the dimension **unstated**, which is
    reported and never read as agreement -- unlike `paths`, whose omission § 2
    gives a meaning to. ⛔ `None` on the record is that absence and nothing else:
    the reader refuses a `triggers` written blank, so the key being there and
    holding nothing never reaches this. A pattern the grammar does not parse is
    no answer about the run by § 2's own rule, and is raised naming the pattern.
    """
    stated = run["triggers"]
    if stated is None:
        return UNKNOWN
    patterns = reader.as_texts(stated) if isinstance(stated, list) else [reader.as_text(stated)]
    out: set[Trigger] = set()
    for pattern in patterns:
        parsed = reader.parse_trigger(pattern)
        if parsed is None:
            raise Unstatable(f"states the trigger {pattern!r}, which § 2's grammar does not parse")
        event, types, ref = parsed
        out.add((event, None if types is None else frozenset(types), ref))
    return out


def shown(trigger: Trigger) -> str:
    """One trigger back in the form § 2 states it in, for a report a reader can act on."""
    event, types, ref = trigger
    clause = "" if types is None else "(" + ", ".join(sorted(types)) + ")"
    return f"{event}{clause} -> {ref}"


# --- the subject ------------------------------------------------------------


class Subject:
    """The facet, the host's own definitions, and where each came from.

    ⛔ Both sides are held as what was **written** and read on first use: the
    facet as the entries a project stated, the definitions as their text. A
    plant below therefore goes through the real readers rather than through a
    hand-built result, which is what keeps the two parts of this file that have
    ever been got wrong -- the facet's walk and the definition's parse -- under
    the assertions.
    """

    def __init__(self, kind: reader.Value, entries: list[reader.Value],
                 texts: dict[str, str | Exception] | Unknown, where: Where | None,
                 runner: reader.Block | None = None,
                 roots: dict[str, reader.Block] | None = None,
                 settings: reader.Block | None = None):
        self.settings = settings or {}
        self.kind = kind
        self.entries = entries
        # § 1's command roots of the code root these entries are that root's, or
        # `{}` where it declares none. ⛔ Held beside the entries because the walk
        # below resolves every `command_root` an entry names against them, and an
        # entry walked without them refuses a name the reader accepted.
        self.roots = roots or {}
        self.texts = texts
        self.where = where
        # § 2's `host.runner` as the reader walked it, or `None` where the
        # project states none. ⛔ Held as the walked record rather than as the
        # raw block, so this file compares what every other consumer reads --
        # and so a block the reader would refuse never reaches a comparison.
        self.runner = runner
        self._checks: list[reader.Block] | None = None
        self._definitions: list[Definition] | None = None

    @property
    def directory(self) -> str:
        return self.where.directory if self.where else "the host's own definitions"

    @property
    def checks(self) -> list[reader.Block]:
        """One record per entry, through the reader's own walk of the facet.

        ⛔ `config.defined_runs` and never a walk of the entries here: § 2 makes
        this facet one statement, and a second reading of it in this file would
        be allowed to disagree with the one every other consumer reads. ⚠️ It is
        the per-**entry** accessor rather than the per-command one, because an
        entry mirroring nothing is a run the host makes and this check's whole
        second direction is about runs no entry names.
        """
        if self._checks is None:
            host: reader.Block = {"checks": self.entries}
            if "selection" in self.settings:
                host["selection"] = self.settings["selection"]
            stated: reader.Block = {"host": host, "levels": self.settings.get("levels")}
            if self.roots:
                stated[reader.COMMAND_ROOTS] = {name: root for name, root in self.roots.items()}
            self._checks = reader.defined_runs(stated)
        return self._checks

    @property
    def definitions(self) -> list[Definition] | Unknown:
        """The definitions, read once, or `UNKNOWN` where the kind keeps none in files."""
        texts = self.texts
        if texts is UNKNOWN:
            return UNKNOWN
        if self._definitions is None:
            self._definitions = [
                read_definition(texts[path], path, self.where) for path in sorted(texts)
            ]
        return self._definitions

    def copy(self) -> "Subject":
        # ⛔ Deep, so a plant that reaches into an entry's `jobs` list or its
        # trigger list cannot reach the next plant's baseline through it. A
        # shallow copy makes the assertions below order-dependent, which is the
        # shape that passes while asserting the wrong thing.
        texts = UNKNOWN if self.texts is UNKNOWN else dict(self.texts)
        return Subject(
            self.kind, copy.deepcopy(self.entries), texts, self.where,
            copy.deepcopy(self.runner), copy.deepcopy(self.roots),
            copy.deepcopy(self.settings),
        )


def read_subject(skills_root: str, root: str | None = None) -> Subject:
    """A project's facet and its host's own definitions, resolved through the reader (§ 1).

    `root` names one of § 1's roots, for a collection of several that state the
    facet per root; where it is absent the reader answers for the project, which
    for a collection of one root is that root. ⛔ A collection of several read
    without it is the reader's own stop naming the roots, never the first of them.

    ⚠️ A `github` project with no workflow directory has **zero** definitions
    rather than undeterminable ones: no directory is the host's own answer that
    it runs nothing, which is readable and definite. What is undeterminable is a
    host kind whose definitions are not files at all.
    """
    config = reader.load(skills_root)
    if root is not None:
        config = config.root(root)
    kind = config.get("host.kind")
    entries = reader.as_list(config.get("host.checks"))
    roots = config.command_roots()
    # ⛔ Through the reader's own accessor and never off the dict: § 2 makes
    # this one statement, and a second walk of it here would be allowed to
    # disagree with what the installer writing a workflow file reads.
    runner = config.runner()
    settings: reader.Block = {"levels": {"radius": {"mode": config.get(reader.RADIUS_MODE)}}}
    selection = config.get(reader.SELECTION_KEY)
    if selection is not None:
        settings["selection"] = selection
    where = DEFINITIONS.get(kind) if isinstance(kind, str) else None
    if where is None:
        return _walked(Subject(kind, entries, UNKNOWN, None, runner, roots, settings))
    root = os.path.join(config.code_root, where.directory)
    texts: dict[str, str | Exception] = {}
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        if not name.endswith(where.extensions):
            continue
        path = os.path.join(where.directory, name)
        try:
            with open(os.path.join(root, name), encoding="utf-8") as handle:
                texts[path] = handle.read()
        except (OSError, UnicodeDecodeError) as error:
            texts[path] = error
    return _walked(Subject(kind, entries, texts, where, runner, roots, settings))


def _walked(subject: Subject) -> Subject:
    """`subject`, its facet walked now rather than on first use.

    ⛔ A facet the reader refuses is refused here, inside the read, so the caller
    reports it as the configuration's stop rather than a traceback from
    whichever check happened to read the facet first.
    """
    subject.checks  # noqa: B018 -- read for its refusal; the walk is cached
    return subject


def _named(subject: Subject) -> dict[str, Definition]:
    """The definitions whose name could be read, keyed by it (§ 2's only key)."""
    definitions = subject.definitions
    if definitions is UNKNOWN:
        return {}
    return {
        found.name: found
        for found in definitions
        if found.name is not UNKNOWN
    }


def _unnamed(subject: Subject) -> list[Definition]:
    """The definitions whose own name could not be read.

    ⛔ One of these suspends the name comparison rather than failing it. An entry
    matching no name this reader could read is drift only where every definition
    *was* read: while one file's name is unestablished, that file could be the
    one the entry names, and reporting drift would be this check calling the
    facet wrong on the strength of what it could not establish. The absence is
    reported instead, naming the file, and is fixed by the file stating a name.
    """
    definitions = subject.definitions
    if definitions is UNKNOWN:
        return []
    return [found for found in definitions if found.name is UNKNOWN]


# --- the checks -------------------------------------------------------------


def check_every_entry_names_a_workflow_the_host_defines(subject: Subject) -> list[str]:
    """An entry whose key names no definition answers about a run the host does not make."""
    if subject.definitions is UNKNOWN or _unnamed(subject):
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        workflow = run["workflow"]
        if workflow in named:
            continue
        problems.append(
            f"{run['where']} names the `{workflow}` workflow and no definition under "
            f"{subject.directory} states that name. Every consumer reads this facet by that "
            f"name (§ 2), so the entry answers about a run the host does not make. The names "
            f"that are there: {', '.join(repr(name) for name in sorted(named)) or 'none'}."
        )
    return problems


def check_every_workflow_the_host_defines_has_an_entry(subject: Subject) -> list[str]:
    """A definition no entry names is a run the facet does not state (§ 2)."""
    if subject.definitions is UNKNOWN:
        return []
    stated = {run["workflow"] for run in subject.checks}
    problems: list[str] = []
    for found in subject.definitions:
        if found.name is UNKNOWN or found.name in stated:
            continue
        problems.append(
            f"{found.path} defines the `{found.name}` workflow and no entry of `host.checks` "
            f"names it. The facet is the single statement of which runs exist (§ 2), so a run "
            f"missing from it is a run no consumer knows about -- including a workflow that "
            f"mirrors no local command, which is an entry stating neither `mirrors` nor `jobs`."
        )
    return problems


def check_every_entrys_triggers_are_its_workflows_own(subject: Subject) -> list[str]:
    """The events, their types and their refs, compared as sets in both directions."""
    if subject.definitions is UNKNOWN:
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        found = named.get(reader.as_text(run["workflow"]))
        if found is None or found.triggers is UNKNOWN:
            continue
        try:
            stated = stated_triggers(run)
        except Unstatable:
            continue
        if stated is UNKNOWN:
            continue
        for trigger in sorted(stated - found.triggers, key=shown):
            problems.append(
                f"{run['where']} states the trigger `{shown(trigger)}` for the "
                f"`{found.name}` workflow and {found.path} does not fire on it. A consumer "
                f"waiting for that run waits for one the host will never make (§ 2)."
            )
        for trigger in sorted(found.triggers - stated, key=shown):
            problems.append(
                f"{found.path} fires the `{found.name}` workflow on `{shown(trigger)}` and "
                f"{run['where']} states no such trigger. A second event kind is a second "
                f"member of the list (§ 2), never a trigger left out of it."
            )
    return problems


def _shown_filter(filters: Filter) -> str:
    """One path filter as a phrase naming its sense and its globs (§ 2).

    ⛔ The sense is in every line this check writes about a filter, because the
    globs alone read as the watching sense to anybody who has not been told
    there are two: *filters on `['docs/**']`* is the same sentence for a run
    that covers only those paths and for one that covers everything else.
    """
    globs = sorted(reader.as_texts(filters["globs"]))
    return (
        f"the paths it excludes, {globs!r}" if filters[reader.EXCLUDING]
        else f"the paths it watches, {globs!r}"
    )


def check_every_entrys_paths_are_its_workflows_own(subject: Subject) -> list[str]:
    """The filter and its sense, both directions -- its absence being a statement (§ 2)."""
    if subject.definitions is UNKNOWN:
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        found = named.get(reader.as_text(run["workflow"]))
        if found is None or found.paths is UNKNOWN:
            continue
        on_file = found.paths
        stated = run["paths"]
        stated_filter = reader.as_block(stated)
        if stated is None and on_file is None:
            continue
        if stated is None:
            problems.append(
                f"{run['where']} states no `paths` for the `{found.name}` workflow and "
                f"{found.path} filters on {_shown_filter(reader.as_block(on_file))}. "
                f"An omitted filter means "
                f"the workflow runs on every change (§ 2), so the entry reads as covering changes "
                f"its run is filtered out of -- which is the direction that ships unchecked code."
            )
        elif on_file is None:
            problems.append(
                f"{run['where']} states {_shown_filter(stated_filter)} for the `{found.name}` "
                f"workflow and {found.path} filters on nothing. The entry reads as covering "
                f"less than the run does (§ 2)."
            )
        # ⛔ The sense before the globs, and never folded into the spelling
        # comparison below: two filters listing the same globs in opposite senses
        # agree on every character and cover complementary sets of changes, so a
        # comparison of the lists alone calls that pair identical.
        elif stated_filter[reader.EXCLUDING] != on_file[reader.EXCLUDING]:
            problems.append(
                f"{run['where']} states {_shown_filter(stated_filter)} for the `{found.name}` "
                f"workflow and {found.path} states {_shown_filter(on_file)}. Neither sense "
                f"is the other's complement (§ 2) -- the complement of a glob list is not a glob "
                f"list -- so one of the two is about changes the other says nothing about."
            )
        elif (sorted(reader.as_texts(stated_filter["globs"]))
              != sorted(reader.as_texts(on_file["globs"]))):
            problems.append(
                f"{run['where']} states {_shown_filter(stated_filter)} for the "
                f"`{found.name}` workflow and {found.path} states "
                f"{_shown_filter(on_file)} (§ 2)."
            )
    return problems


def check_every_filter_of_a_change_is_what_its_checks_watch(subject: Subject) -> list[str]:
    if subject.definitions is UNKNOWN:
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        found = named.get(reader.as_text(run["workflow"]))
        if found is None or not reader.states_lists(run):
            continue
        if run[reader.CHANGE_PATHS] is None:
            problems += [] if found.paths is not UNKNOWN else [
                f"{found.path} filters `{event}` on {_shown_filter(on_file)}, and the lists of "
                f"{run['where']} filter nothing: the selection does not hold, or one check of the "
                "workflow states no list (§ 2)."
                for event, on_file in found.filters.items() if on_file is not None]
            continue
        wanted = reader.as_block(run[reader.CHANGE_PATHS])
        for event, on_file in found.filters.items():
            if event != reader.CHANGE_TRIGGER:
                if on_file is not None:
                    problems.append(
                        f"{found.path} filters `{event}` on {_shown_filter(on_file)}. A change is "
                        f"filtered under `{reader.CHANGE_TRIGGER}` alone, so that the run after a "
                        "merge starts every check (§ 2).")
                continue
            if on_file is None or on_file[reader.EXCLUDING]:
                problems.append(
                    f"{run['where']} states what the checks of the `{found.name}` workflow watch, "
                    f"and {found.path} filters `{event}` on "
                    f"{'nothing' if on_file is None else _shown_filter(on_file)}. It has to be "
                    f"{_shown_filter(wanted)} (§ 2).")
                continue
            held = {*reader.as_texts(on_file["globs"])}
            watched = {*reader.as_texts(wanted["globs"])}
            for globs, side in ((watched - held, "lacks"), (held - watched, "adds")):
                if globs:
                    problems.append(
                        f"{found.path} filters `{event}` on what the checks of {run['where']} "
                        f"watch, and {side} {', '.join(f'`{glob}`' for glob in sorted(globs))} "
                        "(§ 2).")
    return problems


def check_every_job_an_entry_names_is_its_workflows_own(subject: Subject) -> list[str]:
    """A job id an entry names, held against the `jobs:` block of its own file (§ 2)."""
    if subject.definitions is UNKNOWN:
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        found = named.get(reader.as_text(run["workflow"]))
        if found is None or found.jobs is UNKNOWN or run["jobs"] is None:
            continue
        for position, job in enumerate(reader.as_blocks(run["jobs"])):
            name = job.get("job")
            if name in found.jobs:
                continue
            problems.append(
                f"{run['where']}.jobs[{position}] names the `{name}` job of the "
                f"`{found.name}` workflow and {found.path} defines no such job. A job's id is "
                f"scoped by the entry naming its workflow (§ 2), and the four preconditions are "
                f"read on the job where one mirrors the command in hand -- so a name no file "
                f"carries is a run nothing can ever be asked about. The jobs that are there: "
                f"{', '.join(repr(job) for job in sorted(found.jobs)) or 'none'}."
            )
    return problems


def shown_job_name(code_root: str, kind: str, workflow: str, job: str) -> str:
    where = DEFINITIONS.get(kind)
    directory = os.path.join(code_root, where.directory) if where is not None else ""
    if where is None or not os.path.isdir(directory):
        return job
    for name in sorted(os.listdir(directory)):
        if not name.endswith(where.extensions):
            continue
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as handle:
                found = read_definition(handle.read(), name, where)
        except (OSError, UnicodeDecodeError):
            continue
        if found.name == workflow:
            return found.shown.get(job, job)
    return job


def step_condition(ready: str) -> str:
    return f"${{{{ !cancelled() && steps.{ready}.outcome == 'success' }}}}"


def selected_step_condition(ready: str, name: str) -> str:
    quoted = name.replace("'", "''")
    return (f"${{{{ !cancelled() && steps.{ready}.outcome == 'success' && "
            f"contains(fromJSON(steps.{ready}.outputs.checks), '{quoted}') }}}}")


def _condition(text: reader.Value) -> str:
    inside = str(text).strip()
    if inside.startswith(AN_EXPRESSION) and inside.endswith("}}"):
        inside = inside[len(AN_EXPRESSION):-2]
    return "'".join(part if index % 2 else "".join(part.split())
                    for index, part in enumerate(inside.split("'")))


def _shared_job_problems(where: str, found: Definition, job: str, names: list[str],
                         selected: list[str]) -> list[str]:
    steps = found.steps.get(job, [])
    shown = f"the `{job}` job of {found.path}"
    held = [reader.as_text(step.get("name")).strip() for step in steps]
    everywhere = [reader.as_text(step.get("name")).strip()
                  for each in found.steps.values() for step in each]
    problems = [f"{where} states the `{name}` check, and {shown} has no step of that name, so "
                "nothing runs it (§ 2)." for name in names if name not in held]
    problems += [f"{where} states the `{name}` check, and {everywhere.count(name)} steps of "
                 f"{found.path} carry that name, so its result cannot be told apart (§ 2)."
                 for name in names if name in held and everywhere.count(name) > 1]
    first = next((position for position, name in enumerate(held) if name in names), None)
    if first is None:
        return problems
    ready = reader.as_text(steps[first - 1].get("id")).strip() if first else ""
    if not ready:
        problems.append(f"{shown} has no setup step with an `id` right before its first check, so "
                        "no check can state that the setup succeeded (§ 2).")
    for name, step in zip(held[first:], steps[first:]):
        if name not in names:
            if "run" in step:
                problems.append(f"{shown} runs {name or step['run']!r} beside its checks, and "
                                f"{where} does not state it, so its result is read by nobody (§ 2).")
            continue
        admitted = [step_condition(ready)]
        if name in selected:
            admitted.append(selected_step_condition(ready, name))
        if ready and _condition(step.get("if")) not in [_condition(one) for one in admitted]:
            problems.append(f"{shown} runs the `{name}` check under `if: {step.get('if')}`. An "
                            "earlier check's failure or a failed setup is then read wrongly; the "
                            f"one form is `if: {step_condition(ready)}` (§ 2).")
        if "continue-on-error" in step:
            problems.append(f"{shown} states `continue-on-error` on the `{name}` check, under "
                            "which the host reports a failure as a success (§ 2).")
    return problems


def check_every_shared_jobs_steps_are_the_stated_checks(subject: Subject) -> list[str]:
    if subject.definitions is UNKNOWN:
        return []
    named = _named(subject)
    problems: list[str] = []
    for run in subject.checks:
        found = named.get(reader.as_text(run["workflow"]))
        if found is None or found.jobs is UNKNOWN or run["jobs"] is None:
            continue
        grouped: dict[str, list[str]] = {}
        selected = [reader.as_text(one[reader.STEP]) for one in reader.as_blocks(run["commands"])
                    if one[reader.WATCHES] is not None and run[reader.SELECTS]]
        for job in reader.as_blocks(run["jobs"]):
            if reader.STEP in job:
                grouped.setdefault(reader.as_text(job.get("job")), []).append(
                    reader.as_text(job[reader.STEP]))
        for job_id, names in grouped.items():
            if job_id in found.jobs:
                problems += _shared_job_problems(
                    reader.as_text(run["where"]), found, job_id, names, selected)
    return problems


def check_every_jobs_runner_is_the_stated_label(subject: Subject) -> list[str]:
    """Every job's `runs-on`, held to `host.runner.label` where one is stated (§ 2)."""
    if subject.definitions is UNKNOWN or subject.runner is None:
        return []
    wanted = subject.runner["label"]
    problems: list[str] = []
    for found in subject.definitions:
        for job, label in sorted(found.runners.items()):
            if label is UNKNOWN or label == wanted:
                continue
            problems.append(
                f"{found.path} runs the `{job}` job on "
                + (f"`{label}`" if label is not None else "no stated runner")
                + f" and `host.runner.label` is `{wanted}` (§ 2). A job asking for a label "
                f"the account has no runner behind never starts at all, which is a check "
                f"that never reports rather than one that fails."
            )
    return problems


def check_every_jobs_budget_is_the_stated_one(subject: Subject) -> list[str]:
    """Every job's `timeout-minutes`, held to `host.runner.budget_minutes` (§ 2)."""
    if subject.definitions is UNKNOWN or subject.runner is None:
        return []
    wanted = subject.runner["budget_minutes"]
    queued = subject.runner["budget_is_a_queue_budget"]
    problems: list[str] = []
    for found in subject.definitions:
        for job, budget in sorted(found.budgets.items()):
            if budget is UNKNOWN or budget == wanted:
                continue
            problems.append(
                f"{found.path} gives the `{job}` job "
                + (f"a budget of {budget} minute(s)" if budget is not None
                   else "no `timeout-minutes:` at all, so the host's own fallback bounds it")
                + f" and `host.runner.budget_minutes` is {wanted} (§ 2)."
                + (" On an account whose runners take one job at a time that budget is what "
                   "the queue is bounded by, so the gap is measured in jobs behind this one."
                   if queued else "")
            )
    return problems


def check_the_supersession_group_is_the_stated_one(subject: Subject) -> list[str]:
    """Each workflow's concurrency group, held to `host.runner.supersedes` (§ 2).

    ⛔ Compared in one direction and only where the facet states the key: a
    project whose runs supersede nothing omits `supersedes`, and holding every
    file to *carrying no group* would refuse a workflow that serialises itself
    for a reason this facet knows nothing about.
    """
    if subject.definitions is UNKNOWN or subject.runner is None:
        return []
    wanted = stated_group(subject.runner, subject.where)
    if wanted is None:
        return []
    per_pull_request = _per_pull_request(subject.runner)
    stated = (
        f"`host.runner.supersedes` is `per: pull_request`, the group `{wanted}`"
        if per_pull_request else f"`host.runner.supersedes` is `{wanted}`"
    )
    problems: list[str] = []
    for found in subject.definitions:
        if found.group is UNKNOWN:
            continue
        # ⛔ An evaluated group against a named one is unestablished, and
        # `undeterminable` carries it; against `per: pull_request` it is text.
        if found.group_evaluated and not per_pull_request:
            continue
        agrees = (
            found.group is not None
            and _without_expression_spacing(found.group) == _without_expression_spacing(wanted)
            if per_pull_request else found.group == wanted
        )
        if not agrees:
            problems.append(
                f"{found.path} "
                + (f"states the concurrency group `{found.group}`"
                   if found.group is not None else "states no concurrency group")
                + f" and {stated} (§ 2). A consumer told a cancelled run was superseded is "
                f"sent to a successor that was never arranged. Set the file's "
                f"`concurrency.group` to `{wanted}` with `cancel-in-progress: true`."
            )
        elif not found.cancels_in_progress:
            problems.append(
                f"{found.path} states the `{wanted}` concurrency group and does not cancel "
                f"what is in progress, so a newer run retires nothing (§ 2). The facet says "
                f"a run of this project's supersedes an older one, and this file lets both "
                f"finish."
            )
    return problems


CHANGE_FILTER = "every filter of a change is what its checks watch"

CHECKS = [
    ("every entry names a workflow the host defines",
     check_every_entry_names_a_workflow_the_host_defines),
    ("every workflow the host defines has an entry",
     check_every_workflow_the_host_defines_has_an_entry),
    ("every entry's triggers are its workflow's own",
     check_every_entrys_triggers_are_its_workflows_own),
    ("every entry's paths are its workflow's own",
     check_every_entrys_paths_are_its_workflows_own),
    (CHANGE_FILTER, check_every_filter_of_a_change_is_what_its_checks_watch),
    ("every job an entry names is its workflow's own",
     check_every_job_an_entry_names_is_its_workflows_own),
    ("every step of a shared job is a stated check, in the one form",
     check_every_shared_jobs_steps_are_the_stated_checks),
    ("every job runs where the project says its jobs run",
     check_every_jobs_runner_is_the_stated_label),
    ("every job carries the stated budget",
     check_every_jobs_budget_is_the_stated_one),
    ("the supersession group is the stated one",
     check_the_supersession_group_is_the_stated_one),
]


def undeterminable(subject: Subject) -> list[str]:
    """Every dimension this run could not establish, each naming what it was.

    ⛔ Not a problem list and not a pass. § 2 makes absence of signal *no
    answer*, so each line here denies the run its green without claiming the
    facet is wrong -- the two readings a single list would collapse.
    """
    if subject.definitions is UNKNOWN:
        return [
            f"`host.kind` is {subject.kind!r}, whose workflow definitions are not files this "
            f"reader can open, so no dimension of the facet can be compared at all. The kinds "
            f"whose definitions are readable: {', '.join(sorted(DEFINITIONS))}. Every consumer "
            f"proceeds on the facet as stated (§ 2)."
        ]
    notes: list[str] = []
    # Which of the runner dimension's three keys this project states, and so
    # which of a definition's runner reasons deny this run its green. ⛔ A key
    # the facet does not state is not an unestablished comparison -- it is no
    # comparison, which § 2 makes the ordinary case rather than an absence.
    runner_keys: set[str] = set()
    if subject.runner is not None:
        runner_keys = {"label", "budget"}
        if subject.runner["supersedes"] is not None:
            runner_keys.add("supersedes")
        # ⛔ An evaluated group is unestablished only against a named group: the
        # mapping form's group is itself an expression, compared as text.
        if isinstance(subject.runner["supersedes"], str):
            runner_keys.add("group-expression")
    for found in subject.definitions:
        for reason in found.unstatable:
            notes.append(f"{found.path} {reason}")
        for key, reason in found.runner_unstatable:
            if key in runner_keys:
                notes.append(f"{found.path} {reason}")
    named = _named(subject)
    unnamed = _unnamed(subject)
    filtered = {run["workflow"] for run in subject.checks if reader.states_lists(run)}
    notes += [f"{found.path} {found.split}" for found in subject.definitions
              if found.split and found.name not in filtered]
    for run in subject.checks:
        workflow = run["workflow"]
        # The other end of the suspended name comparison. ⛔ Stated per entry and
        # not only per file, because the file's own note says a name is missing
        # while this one says which entry went unheld because of it.
        if unnamed and workflow not in named:
            notes.append(
                f"{run['where']} names the `{workflow}` workflow and no definition this "
                f"run could name states it, while "
                f"{', '.join(found.path for found in unnamed)} states no name of its own -- so "
                f"whether the entry names a run the host makes is unestablished rather than "
                f"wrong."
            )
        stated: set[Trigger] | Unknown | None
        try:
            stated = stated_triggers(run)
        except Unstatable as reason:
            notes.append(f"{run['where']} {reason}")
            stated = None
        if stated is UNKNOWN:
            notes.append(
                f"{run['where']} states no `triggers` for the `{workflow}` workflow, so "
                f"what starts that run is stated nowhere and nothing holds the file to it. § 2 "
                f"gives an omitted `paths` a meaning and gives an omitted `triggers` none."
            )
        if (
            subject.where is not None
            and not subject.where.job_paths
            and run["jobs"] is not None
        ):
            for position, job in enumerate(reader.as_blocks(run["jobs"])):
                if "paths" in job:
                    notes.append(
                        f"{run['where']}.jobs[{position}] states a `paths` filter, and a "
                        f"job of a {subject.kind!r} workflow carries none for this reader to "
                        f"compare it against. § 2 states the key at the level the file states it "
                        f"at, and this kind states it only on the event block."
                    )
    return notes


def no_subject(subject: Subject) -> str | None:
    """Why this project has nothing for this check to hold, where it has nothing.

    ⛔ Both sides empty, and not the facet alone. `checks: []` means every
    verdict is local (§ 2), which is a legitimate configuration only where the
    host in fact runs nothing: an empty facet beside a directory full of
    definitions is the facet at its most drifted, and reporting *no subject*
    there would be this check standing down exactly when it has most to say.

    ⚠️ A host kind whose definitions are not files is not this -- that is a
    dimension unestablished rather than a subject absent, and
    `undeterminable` carries it.
    """
    if subject.definitions is UNKNOWN or subject.checks or subject.definitions:
        return None
    return (
        f"`host.checks` is empty and {subject.directory} defines no workflow, so this project "
        f"states that every verdict is local (§ 2) and there is nothing on either side to "
        f"compare. A project in that position runs no such check; what its local verdicts are "
        f"is `checks_local` (§ 17)."
    )


def run(subject: Subject) -> dict[str, list[str]]:
    return {name: check(subject) for name, check in CHECKS}


# --- the planted subject ----------------------------------------------------
#
# ⛔ Synthetic rather than whatever workflows happen to be in the tree. The
# command a host run executes is `--self-test`, and a plant built on the tree's
# own files makes every assertion below a property of the tree instead of of the
# check -- which is how a rename turns the gate into a `KeyError` rather than a
# verdict. The tree is held straight afterwards, by the run itself.

FIRST = """\
name: First
on:
  pull_request:
  push:
    branches: [main]
permissions: {}
concurrency:
  group: first
jobs:
  first:
    runs-on: ubuntu-latest
    steps:
      - run: the-first-command
"""

SECOND = """\
name: Second

on:
  # A comment between the key and its events, which every definition in this
  # repository carries and which no reading of the block may be confused by.
  pull_request:
    types: [opened, edited]

  pull_request_review:
    types: [submitted]

jobs:
  second:
    runs-on: ubuntu-latest
    steps:
      - run: the-second-command
  a-job-mirroring-nothing:
    runs-on: ubuntu-latest
    steps:
      - run: the-third-command
"""

PLANTED: dict[str, str] = {
    os.path.join(".github", "workflows", "first.yml"): FIRST,
    os.path.join(".github", "workflows", "second.yml"): SECOND,
}

STATED: list[reader.Value] = [
    {"workflow": "First", "mirrors": "the-first-command",
     "triggers": ["pull_request -> *", "push -> main"]},
    {"workflow": "Second",
     "triggers": ["pull_request_review(submitted) -> *",
                  "pull_request(edited, opened) -> *"],
     "jobs": [{"job": "second", "mirrors": "the-second-command"}]},
]


def _read_from_a_project(shape: str, root: str | None) -> str:
    """What reading `STATED` from a project of this shape refused or found, or "".

    The project is written to a directory of its own: an example's
    configuration carrying `STATED`, whose second entry's job names a command
    root, and `PLANTED` as its workflow files. `shape` is `single` -- the block
    at the top level -- or `one-root`, § 1's collection of one root carrying it
    in the entry. ⚠️ The command root is a directory that exists, so the read
    runs under the reader's path checks as `main` does.
    """
    import _planted_configs as planted_configs  # noqa: PLC0415

    import tempfile  # noqa: PLC0415 -- a fixture's dependency, not the check's

    stated = copy.deepcopy(STATED)
    reader.as_blocks(reader.as_block(stated[1])["jobs"])[0][reader.COMMAND_ROOT_REF] = (
        "a-package-root"
    )
    texts = PLANTED
    if shape == "selects":
        path = os.path.join(".github", "workflows", "first.yml")
        texts = {**PLANTED, path: PLANTED[path].replace(
            "on:\n  pull_request:\n  push:\n    branches: [main]\n", A_FILTERED_CHANGE)}
        reader.as_block(stated[0])["triggers"] = [
            {"trigger": A_CHANGE, "paths": ["first.py"], "imports": ["near.py"]}, "push -> main"]
    blocks: reader.Block = {reader.COMMAND_ROOTS: {"a-package-root": {"path": "a-package"}}}
    data = planted_configs._a_valid_example()
    host = reader.as_block(data["host"])
    host["kind"] = "github"
    host["checks"] = stated
    data["checks_local"] = []
    roots = reader.as_block(data["roots"])
    if shape == "selects":
        host["selection"] = {"mode": "radius", "watched_by_all": ["all.py"]}
        reader.as_block(reader.as_block(data["levels"])["radius"])["mode"] = reader.RADIUS_READ
    if shape != "one-root":
        roots["code"] = "."
        data.update(blocks)
    else:
        roots["code"] = {"a-root": {"path": ".", **blocks}}
    with tempfile.TemporaryDirectory() as project:
        os.makedirs(os.path.join(project, "a-package"))
        written = os.path.join(project, reader.CONFIG_PATH)
        os.makedirs(os.path.dirname(written), exist_ok=True)
        with open(written, "w", encoding="utf-8") as handle:
            handle.write(reader._dump_yaml(data))
        for path, text in texts.items():
            os.makedirs(os.path.join(project, os.path.dirname(path)), exist_ok=True)
            with open(os.path.join(project, path), "w", encoding="utf-8") as handle:
                handle.write(text)
        try:
            subject = read_subject(project, root)
        except reader.ConfigError as error:
            return f"refused: {error}"
        drift = [line for _name, check in CHECKS for line in check(subject)]
        return "; ".join(drift + undeterminable(subject))


def _a_subject() -> Subject:
    """Two definitions and two entries, stated and defined in agreement.

    ⚠️ Deliberately not uniform: one entry states a `mirrors` and the other the
    `jobs` form, one definition filters on types and the other does not, one
    carries a job no member names, and the second entry's trigger list and type
    clause are in an order neither file is in. Each of those is a shape the
    exemptions below assert stays green.
    """
    texts: dict[str, str | Exception] = dict(PLANTED)
    return Subject("github", copy.deepcopy(STATED), texts, DEFINITIONS["github"])


# --- the planted violations -------------------------------------------------


def _texts(subject: Subject) -> dict[str, str | Exception]:
    """The planted subject's definition texts, which a plant edits in place."""
    texts = subject.texts
    if texts is UNKNOWN:
        raise TypeError("the planted subject keeps no definitions in files to edit")
    return texts


def _edit(path_suffix: str, old: str, new: str) -> Callable[[Subject], Subject]:
    """A plant that rewrites one definition's text, so the reader reads the result."""

    def apply(subject: Subject) -> Subject:
        texts = _texts(subject)
        for path in texts:
            if path.endswith(path_suffix):
                text = texts[path]
                assert isinstance(text, str) and old in text, (path, old)
                texts[path] = text.replace(old, new, 1)
        return subject

    return apply


def _entry(index: int, **values: reader.Value) -> Callable[[Subject], Subject]:
    """A plant that rewrites one entry, so the reader's own walk reads the result.

    ⛔ The entry and not its record: a plant that edited the walked record would
    assert the comparison and leave the walk -- including every refusal § 2
    carries -- out of the assertion. A value of `None` deletes the key, which is
    how a plant states an entry that does not carry it at all.
    """

    def apply(subject: Subject) -> Subject:
        entry = reader.as_block(subject.entries[index])
        for key, value in values.items():
            if value is None:
                entry.pop(key, None)
            else:
                entry[key] = value
        return subject

    return apply


def _plant_a_renamed_workflow(subject: Subject) -> Subject:
    """The acceptance case: a `name:` edited and the facet left alone."""
    return _edit("first.yml", "name: First", "name: First, renamed")(subject)


def _plant_an_entry_naming_no_workflow(subject: Subject) -> Subject:
    subject.entries.append({"workflow": "A workflow nothing defines", "mirrors": "a-command"})
    return subject


def _plant_a_workflow_no_entry_names(subject: Subject) -> Subject:
    _texts(subject)[os.path.join(".github", "workflows", "third.yml")] = (
        "name: Third\non:\n  pull_request:\njobs:\n  third:\n    runs-on: ubuntu-latest\n"
    )
    return subject


def _plant_a_trigger_the_file_does_not_state(subject: Subject) -> Subject:
    return _entry(0, triggers=["pull_request -> *", "push -> main", "schedule -> *"])(subject)


def _plant_a_trigger_the_entry_does_not_state(subject: Subject) -> Subject:
    return _entry(0, triggers=["pull_request -> *"])(subject)


def _plant_a_type_clause_the_file_does_not_state(subject: Subject) -> Subject:
    return _entry(0, triggers=["pull_request(opened) -> *", "push -> main"])(subject)


def _plant_a_ref_the_file_does_not_state(subject: Subject) -> Subject:
    return _entry(0, triggers=["pull_request -> *", "push -> release"])(subject)


def _plant_a_filter_the_file_does_not_carry(subject: Subject) -> Subject:
    return _entry(0, paths=["plugins/**"])(subject)


def _plant_a_filter_the_entry_does_not_carry(subject: Subject) -> Subject:
    return _edit("first.yml", "  pull_request:\n", "  pull_request:\n    paths: [plugins/**]\n")(
        _edit("first.yml", "    branches: [main]\n", "    branches: [main]\n    paths: [plugins/**]\n")(
            subject
        )
    )


def _plant_a_filter_neither_side_spells_the_same(subject: Subject) -> Subject:
    return _entry(0, paths=["tools/**"])(
        _plant_a_filter_the_entry_does_not_carry(subject)
    )


# § 2's excluding sense, in each direction the dimension is compared. ⚠️ Every
# plant here edits **both** of `first.yml`'s events or neither: an entry states
# one filter for the whole event block, so a file filtering one event and not the
# other leaves the dimension undeterminable and the plant would assert that
# instead of the drift it was written for.

AN_EXCLUDING_FILTER: reader.Block = {reader.EXCLUDING: ["docs/**"]}


def _excludes_in_the_file(globs: str) -> Callable[[Subject], Subject]:
    """A plant that filters both of `first.yml`'s events on the host's own key."""

    def apply(subject: Subject) -> Subject:
        return _edit("first.yml", "  pull_request:\n",
                     f"  pull_request:\n    paths-ignore: [{globs}]\n")(
            _edit("first.yml", "    branches: [main]\n",
                  f"    branches: [main]\n    paths-ignore: [{globs}]\n")(subject)
        )

    return apply


def _plant_an_excluding_filter_the_file_does_not_carry(subject: Subject) -> Subject:
    """The first direction: the entry excludes a path list and the file excludes nothing."""
    return _entry(0, paths=dict(AN_EXCLUDING_FILTER))(subject)


def _plant_an_excluding_filter_the_entry_does_not_carry(subject: Subject) -> Subject:
    """The second direction: the file excludes a path list and the entry states no filter.

    ⛔ The shape that a comparison with no form for the sense reports as
    agreeing: an entry carrying no filter and a file excluding one would agree,
    so the facet would read as covering every change while the host skips the
    ones the file names.
    """
    return _excludes_in_the_file("docs/**")(subject)


def _plant_two_senses_of_one_filter(subject: Subject) -> Subject:
    """The same globs in opposite senses: every character agrees and nothing else does."""
    return _entry(0, paths=["docs/**"])(_excludes_in_the_file("docs/**")(subject))


def _plant_an_excluding_filter_neither_side_spells_the_same(subject: Subject) -> Subject:
    return _entry(0, paths={reader.EXCLUDING: ["tools/**"]})(
        _excludes_in_the_file("docs/**")(subject)
    )


def _plant_a_job_the_file_does_not_define(subject: Subject) -> Subject:
    return _entry(1, jobs=[{"job": "a-job-nothing-defines", "mirrors": "a-command"}])(subject)


def _plant_a_top_level_key_named_as_a_job(subject: Subject) -> Subject:
    """`concurrency` is a key of the document and not a job of it."""
    return _entry(0, mirrors=None, jobs=[{"job": "concurrency", "mirrors": "a-command"}])(subject)


# § 2's runner dimension. ⚠️ The baseline states no `host.runner` -- which is
# the legitimate absence and is asserted as an exemption of its own below -- so
# every plant here has to put **both** sides in play: a statement, and files
# that agree with it. `_states_a_runner` is that agreeing pair, and each
# violation below is it with one agreement withdrawn.

A_RUNNER: reader.Block = {
    "label": "a-runner-label",
    "concurrent_jobs": 1,
    "budget_minutes": 30,
    "supersedes": "a-supersession-group",
}

A_DEFAULT_LABEL = "    runs-on: ubuntu-latest\n"


def _a_stated_runner() -> reader.Block | None:
    """`A_RUNNER` as the reader walks it, and never as a record built here.

    ⛔ Through `config.host_runner`, for the reason the `Subject` class states
    about the other two sides: a hand-built record is one no refusal of the
    reader's ever sees, so a plant could compare a block that does not load and
    a derived key could drift from the derivation without anything noticing.
    ⚠️ `budget_is_a_queue_budget` is exactly that key -- written out here it was
    a second statement of a rule § 2 gives the reader.
    """
    return reader.host_runner({"host": {"runner": dict(A_RUNNER)}})


def _states_a_runner(subject: Subject) -> Subject:
    """Both sides stating where the jobs run, in agreement.

    ⛔ Every job of every definition, not the first one found: a label is a
    job's key, so a plant that rewrote one job would leave the other disagreeing
    and every violation below would redden on the wrong half.
    """
    subject.runner = _a_stated_runner()
    group = (
        f"concurrency:\n  group: {A_RUNNER['supersedes']}\n"
        "  cancel-in-progress: true\n"
    )
    texts = _texts(subject)
    for path, text in list(texts.items()):
        if isinstance(text, Exception):
            continue
        text = text.replace(
            A_DEFAULT_LABEL,
            f"    runs-on: {A_RUNNER['label']}\n"
            f"    timeout-minutes: {A_RUNNER['budget_minutes']}\n",
        )
        text = text.replace("concurrency:\n  group: first\n", "")
        texts[path] = group + text
    return subject


def _plant_a_job_on_another_runner(subject: Subject) -> Subject:
    return _edit("second.yml", f"    runs-on: {A_RUNNER['label']}\n",
                 "    runs-on: another-runner-label\n")(_states_a_runner(subject))


def _plant_a_job_with_no_runner_at_all(subject: Subject) -> Subject:
    return _edit("first.yml", f"    runs-on: {A_RUNNER['label']}\n", "")(
        _states_a_runner(subject)
    )


def _plant_a_job_on_another_budget(subject: Subject) -> Subject:
    return _edit("second.yml", "    timeout-minutes: 30\n", "    timeout-minutes: 5\n")(
        _states_a_runner(subject)
    )


def _plant_a_job_with_no_budget(subject: Subject) -> Subject:
    """The hazard: a job on a single-runner account with nothing bounding it."""
    return _edit("first.yml", "    timeout-minutes: 30\n", "")(_states_a_runner(subject))


def _plant_another_supersession_group(subject: Subject) -> Subject:
    return _edit("second.yml", f"  group: {A_RUNNER['supersedes']}\n",
                 "  group: another-group\n")(_states_a_runner(subject))


def _plant_a_group_that_retires_nothing(subject: Subject) -> Subject:
    """The group stated and nothing cancelled: both runs finish and neither supersedes."""
    return _edit("first.yml", "  cancel-in-progress: true\n", "")(_states_a_runner(subject))


def _plant_a_workflow_with_no_group(subject: Subject) -> Subject:
    return _edit(
        "second.yml",
        f"concurrency:\n  group: {A_RUNNER['supersedes']}\n  cancel-in-progress: true\n",
        "",
    )(_states_a_runner(subject))


# § 2's `supersedes: {per: pull_request}` and the group the kind writes for it.
# ⛔ Read from the kind's facts rather than spelled again, so a plant holds the
# comparison to the text the installer writes.
PER_PULL_REQUEST = DEFINITIONS["github"].per_pull_request_group


def _states_a_per_pull_request_group(subject: Subject) -> Subject:
    """`_states_a_runner` under § 2's mapping form: every file in the kind's group."""
    subject = _states_a_runner(subject)
    subject.runner = reader.host_runner(
        {"host": {"runner": {**A_RUNNER, "supersedes": {"per": "pull_request"}}}}
    )
    texts = _texts(subject)
    for path, text in list(texts.items()):
        if isinstance(text, str):
            texts[path] = text.replace(
                f"  group: {A_RUNNER['supersedes']}\n", f"  group: {PER_PULL_REQUEST}\n"
            )
    return subject


def _a_per_pull_request_group_of(group: str) -> Callable[[Subject], Subject]:
    """A plant putting `group` in one file where the kind's group is stated."""

    def apply(subject: Subject) -> Subject:
        return _edit("second.yml", f"  group: {PER_PULL_REQUEST}\n", f"  group: {group}\n")(
            _states_a_per_pull_request_group(subject)
        )

    return apply


def _plant_a_named_group_where_one_per_pull_request_is_stated(subject: Subject) -> Subject:
    """The repository-wide group the item was filed over: it cancels across pull requests."""
    return _a_per_pull_request_group_of("a-literal-group")(subject)


def _plant_a_group_per_ref_where_one_per_pull_request_is_stated(subject: Subject) -> Subject:
    return _a_per_pull_request_group_of("${{ github.workflow }}-${{ github.ref }}")(subject)


def _plant_a_group_per_head_branch_where_one_per_pull_request_is_stated(
    subject: Subject,
) -> Subject:
    return _a_per_pull_request_group_of(
        "${{ github.workflow }}-${{ github.head_ref || github.run_id }}"
    )(subject)


def _plant_a_per_pull_request_group_that_retires_nothing(subject: Subject) -> Subject:
    return _edit("first.yml", "  cancel-in-progress: true\n", "")(
        _states_a_per_pull_request_group(subject)
    )


# A workflow filtered on paths for its pull requests and startable by hand, the
# shape § 2's one-filter rule has to answer for.
A_DISPATCHABLE_FILTERED_BLOCK = (
    "on:\n  pull_request:\n    paths: [plugins/**]\n  workflow_dispatch:\n"
)


def _filtered_beside_workflow_dispatch(
    globs: list[reader.Value],
) -> Callable[[Subject], Subject]:
    """The first file in that shape, its entry stating `globs` as its `paths`."""

    def apply(subject: Subject) -> Subject:
        return _entry(0, triggers=["pull_request -> *", "workflow_dispatch -> *"],
                      paths=globs)(
            _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
                  A_DISPATCHABLE_FILTERED_BLOCK)(subject)
        )

    return apply


def _plant_other_paths_beside_workflow_dispatch(subject: Subject) -> Subject:
    """Settled rather than unestablished, so a wrong entry beside the shape is drift."""
    return _filtered_beside_workflow_dispatch(["docs/**"])(subject)


A_GROUP = """\
name: Group
on:
  pull_request:
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - uses: a-checkout
      - name: Set the tools up
        id: ready
        run: a-setup-command
      - name: First check
        if: ${{ !cancelled() && steps.ready.outcome == 'success' }}
        run: the-first-check
      - name: Second check
        if: ${{ !cancelled() && steps.ready.outcome == 'success' }}
        run: the-second-check
"""
A_CHECKS_CONDITION = "        if: ${{ !cancelled() && steps.ready.outcome == 'success' }}\n"


def _states_a_group(subject: Subject) -> Subject:
    _texts(subject)[os.path.join(".github", "workflows", "group.yml")] = A_GROUP
    subject.entries.append({"workflow": "Group", "triggers": "pull_request -> *", "jobs": [
        {"job": "checks", reader.STEP: "First check", "mirrors": "the-first-check"},
        {"job": "checks", reader.STEP: "Second check", "mirrors": "the-second-check"}]})
    return subject


def _a_group_with(old: str, new: str) -> Callable[[Subject], Subject]:
    return lambda subject: _edit("group.yml", old, new)(_states_a_group(subject))


A_CHANGE = "pull_request -> *"
A_FILTERED_CHANGE = """\
on:
  pull_request:
    paths: [all.py, first.py, near.py]
  push:
    branches: [main]
"""
SELECTED = ("${{ !cancelled() && steps.ready.outcome == 'success' && "
            "contains(fromJSON(steps.ready.outputs.checks), 'First check') }}")


def _selects(subject: Subject, mode: str = "radius") -> Subject:
    subject.settings = {"selection": {"mode": mode, "watched_by_all": ["all.py"]},
                        "levels": {"radius": {"mode": reader.RADIUS_READ}}}
    return subject


def _a_filtered_change(old: str = "", new: str = "", mode: str = "radius"
                       ) -> Callable[[Subject], Subject]:
    def apply(subject: Subject) -> Subject:
        _entry(0, triggers=[{"trigger": A_CHANGE, "paths": ["first.py"], "imports": ["near.py"]},
                            "push -> main"])(_selects(subject, mode))
        return _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
                     A_FILTERED_CHANGE.replace(old, new))(subject)

    return apply


def _a_group_that_selects(condition: str, mode: str = "radius") -> Callable[[Subject], Subject]:
    def apply(subject: Subject) -> Subject:
        _states_a_group(_selects(subject, mode))
        group = reader.as_block(subject.entries[-1])
        group["triggers"] = [A_CHANGE, "push -> main"]
        for job in reader.as_blocks(group["jobs"]):
            job[reader.WATCHES] = {"paths": [f"{job['mirrors']}.py"]}
        watched = "" if mode == "none" else (
            "    paths: [all.py, the-first-check.py, the-second-check.py]\n")
        _edit("group.yml", "  pull_request:\n",
              f"  pull_request:\n{watched}  push:\n    branches: [main]\n")(subject)
        return _edit("group.yml", A_CHECKS_CONDITION, f"        if: {condition}\n")(subject)

    return apply


def _partly_watched(filtered: str = "") -> Callable[[Subject], Subject]:
    def apply(subject: Subject) -> Subject:
        _a_group_that_selects(SELECTED)(subject)
        del reader.as_blocks(reader.as_block(subject.entries[-1])["jobs"])[1][reader.WATCHES]
        return _edit("group.yml", "    paths: [all.py, the-first-check.py, the-second-check.py]\n",
                     filtered)(subject)

    return apply


def _plant_a_step_the_entry_leaves_out(subject: Subject) -> Subject:
    _states_a_group(subject)
    reader.as_list(reader.as_block(subject.entries[-1])["jobs"]).pop()
    return subject


SHARED = "every step of a shared job is a stated check, in the one form"

VIOLATIONS = [
    (SHARED, "a stated check whose step the file renamed",
     _a_group_with("name: Second check", "name: Another check")),
    (SHARED, "a step running a command no member states", _plant_a_step_the_entry_leaves_out),
    (SHARED, "two steps under one check's name",
     _a_group_with("name: Second check", "name: First check")),
    (SHARED, "a check with no condition, which an earlier failure stops",
     _a_group_with(A_CHECKS_CONDITION, "")),
    (SHARED, "a check that runs after a failed setup",
     _a_group_with(A_CHECKS_CONDITION, "        if: ${{ !cancelled() }}\n")),
    (SHARED, "a check that runs in a cancelled run",
     _a_group_with("!cancelled()", "always()")),
    (SHARED, "a check whose failure the host reports as a success",
     _a_group_with(A_CHECKS_CONDITION, A_CHECKS_CONDITION + "        continue-on-error: true\n")),
    (SHARED, "a setup no check can name", _a_group_with("        id: ready\n", "")),
    (SHARED, "a selected check that names another one",
     _a_group_that_selects(SELECTED.replace("First", "Second"))),
    (SHARED, "a check that waits to be selected with the setting off",
     _a_group_that_selects(SELECTED, mode="none")),
    (CHANGE_FILTER, "a watched file the filter lacks", _a_filtered_change(", near.py", "")),
    (CHANGE_FILTER, "a filter on a file no check watches",
     _a_filtered_change("near.py", "near.py, far.py")),
    (CHANGE_FILTER, "a watched change the file does not filter",
     _a_filtered_change("    paths: [all.py, first.py, near.py]\n", "")),
    (CHANGE_FILTER, "a filter left in the file with the setting off", _a_filtered_change(mode="none")),
    (CHANGE_FILTER, "a filter on a shared job where one check states no list", _partly_watched(
        "    paths: [all.py, the-first-check.py]\n")),
    (SHARED, "a selected check whose name lacks its space",
     _a_group_that_selects(SELECTED.replace("First check", "Firstcheck"))),
    (CHANGE_FILTER, "a filter under a push",
     _a_filtered_change("[main]\n", "[main]\n    paths: [first.py]\n")),
    ("every entry names a workflow the host defines", "a workflow renamed with the facet left alone",
     _plant_a_renamed_workflow),
    ("every entry names a workflow the host defines", "an entry naming no definition",
     _plant_an_entry_naming_no_workflow),
    ("every workflow the host defines has an entry", "a definition no entry names",
     _plant_a_workflow_no_entry_names),
    ("every workflow the host defines has an entry", "the other half of a rename",
     _plant_a_renamed_workflow),
    ("every entry's triggers are its workflow's own", "a trigger the file does not fire on",
     _plant_a_trigger_the_file_does_not_state),
    ("every entry's triggers are its workflow's own", "a trigger the entry leaves out",
     _plant_a_trigger_the_entry_does_not_state),
    ("every entry's triggers are its workflow's own", "a type clause the file does not state",
     _plant_a_type_clause_the_file_does_not_state),
    ("every entry's triggers are its workflow's own", "a ref the file does not filter on",
     _plant_a_ref_the_file_does_not_state),
    ("every entry's paths are its workflow's own", "a filter the file does not carry",
     _plant_a_filter_the_file_does_not_carry),
    ("every entry's paths are its workflow's own", "a filter the entry does not carry",
     _plant_a_filter_the_entry_does_not_carry),
    ("every entry's paths are its workflow's own", "two spellings of one filter",
     _plant_a_filter_neither_side_spells_the_same),
    ("every entry's paths are its workflow's own", "an entry excluding what the file does not",
     _plant_an_excluding_filter_the_file_does_not_carry),
    ("every entry's paths are its workflow's own", "a file excluding what the entry does not",
     _plant_an_excluding_filter_the_entry_does_not_carry),
    ("every entry's paths are its workflow's own", "one filter in two senses",
     _plant_two_senses_of_one_filter),
    ("every entry's paths are its workflow's own", "two excluding filters spelled differently",
     _plant_an_excluding_filter_neither_side_spells_the_same),
    ("every entry's paths are its workflow's own",
     "other paths than the file's beside a bare `workflow_dispatch`",
     _plant_other_paths_beside_workflow_dispatch),
    ("every job an entry names is its workflow's own", "a job the file does not define",
     _plant_a_job_the_file_does_not_define),
    ("every job an entry names is its workflow's own", "a top-level key named as a job",
     _plant_a_top_level_key_named_as_a_job),
    ("every job runs where the project says its jobs run", "a job on another runner",
     _plant_a_job_on_another_runner),
    ("every job runs where the project says its jobs run", "a job naming no runner",
     _plant_a_job_with_no_runner_at_all),
    ("every job carries the stated budget", "a job on another budget",
     _plant_a_job_on_another_budget),
    ("every job carries the stated budget", "a job with nothing bounding it",
     _plant_a_job_with_no_budget),
    ("the supersession group is the stated one", "a workflow in another group",
     _plant_another_supersession_group),
    ("the supersession group is the stated one", "a group that retires nothing",
     _plant_a_group_that_retires_nothing),
    ("the supersession group is the stated one", "a workflow with no group at all",
     _plant_a_workflow_with_no_group),
    ("the supersession group is the stated one",
     "a named group where one per pull request is stated",
     _plant_a_named_group_where_one_per_pull_request_is_stated),
    ("the supersession group is the stated one",
     "a group per ref where one per pull request is stated",
     _plant_a_group_per_ref_where_one_per_pull_request_is_stated),
    ("the supersession group is the stated one",
     "a group per head branch where one per pull request is stated",
     _plant_a_group_per_head_branch_where_one_per_pull_request_is_stated),
    ("the supersession group is the stated one",
     "a per-pull-request group that retires nothing",
     _plant_a_per_pull_request_group_that_retires_nothing),
]


# --- the planted absences ---------------------------------------------------
#
# ⛔ The third answer, asserted on its own terms: each of these has to be
# **reported** and must not arrive as drift. A dimension that could not be read
# showing up in the problem list would be this check reporting the facet wrong on
# the strength of what it could not establish, and showing up nowhere would be
# the green § 2 forbids.


def _plant_a_kind_with_no_readable_definitions(subject: Subject) -> Subject:
    subject.kind = "a-host-whose-definitions-are-not-files"
    subject.texts = UNKNOWN
    subject.where = None
    return subject


def _plant_a_definition_with_no_name(subject: Subject) -> Subject:
    return _edit("first.yml", "name: First\n", "")(subject)


def _plant_a_definition_that_is_not_yaml(subject: Subject) -> Subject:
    return _edit("first.yml", "on:\n", "on:\n  - [unclosed\n")(subject)


def _plant_a_definition_that_cannot_be_opened(subject: Subject) -> Subject:
    """A file in the directory listing that the sweep could not then read."""
    texts = _texts(subject)
    for path in texts:
        if path.endswith("first.yml"):
            texts[path] = PermissionError("permission denied")
    return subject


def _plant_an_ignore_filter(subject: Subject) -> Subject:
    return _edit("first.yml", "    branches: [main]\n", "    branches-ignore: [docs/**]\n")(subject)


def _plant_both_path_keys_on_one_event(subject: Subject) -> Subject:
    """Both senses of one filter on an event block, which no entry has a form for.

    ⛔ Undeterminable and never compared on the half the facet can spell. ⚠️ The
    host rejects such a file itself, which is why this is an absence rather than
    drift: the entry may be a correct statement of a run that never starts, and
    which of the two keys the project meant is not a comparison's to pick.

    ⛔ **Both of this file's events, and that is what makes the plant reach its
    own target.** Written on one event only it was masked: the other event then
    states no filter, the two differ, and the dimension dies on *that* rule
    instead -- so the case held with the rule it was written for disabled.
    """
    both = "    paths: [plugins/**]\n    paths-ignore: [docs/**]\n"
    return _edit("first.yml", "  pull_request:\n", f"  pull_request:\n{both}")(
        _edit("first.yml", "    branches: [main]\n",
              f"    branches: [main]\n{both}")(subject)
    )


def _plant_a_path_key_with_no_glob(subject: Subject) -> Subject:
    """A path key written blank, which no entry has a form for.

    ⛔ An absence and never drift, which is the half that was measured wrong:
    read as a filter naming nothing, such a file is drift **no edit clears** --
    the entry that would agree with it states an empty list, and the reader
    refuses that at the key in either sense.
    """
    return _edit("first.yml", "  pull_request:\n",
                 "  pull_request:\n    paths-ignore:\n")(
        _edit("first.yml", "    branches: [main]\n",
              "    branches: [main]\n    paths-ignore:\n")(subject)
    )


def _plant_events_filtered_one_sense_each(subject: Subject) -> Subject:
    """One event watching and the other excluding: one filter for the whole block (§ 2).

    ⚠️ Not the same plant as `_plant_events_filtered_differently`, and the
    difference is what it asserts: the globs agree here and only the sense
    differs, so a reading that compared the lists and not the sense would call
    this block uniform.
    """
    return _edit("first.yml", "  pull_request:\n",
                 "  pull_request:\n    paths: [docs/**]\n")(
        _edit("first.yml", "    branches: [main]\n",
              "    branches: [main]\n    paths-ignore: [docs/**]\n")(subject)
    )


def _plant_events_filtered_differently(subject: Subject) -> Subject:
    return _edit("second.yml", "    types: [submitted]\n",
                 "    types: [submitted]\n    paths: [plugins/**]\n")(subject)


def _plant_an_entry_stating_no_triggers(subject: Subject) -> Subject:
    del reader.as_block(subject.entries[0])["triggers"]
    return subject


def _plant_a_trigger_the_grammar_does_not_parse(subject: Subject) -> Subject:
    return _entry(0, triggers=["a pattern with no arrow in it"])(subject)


def _plant_a_job_filter_the_kind_cannot_carry(subject: Subject) -> Subject:
    return _entry(1, jobs=[{"job": "second", "mirrors": "the-second-command",
                            "paths": ["plugins/**"]}])(subject)


def _plant_a_runner_chosen_at_run_time(subject: Subject) -> Subject:
    return _edit("second.yml", f"    runs-on: {A_RUNNER['label']}\n",
                 "    runs-on: ${{ matrix.os }}\n")(_states_a_runner(subject))


def _plant_a_set_of_labels_where_one_is_stated(subject: Subject) -> Subject:
    return _edit("first.yml", f"    runs-on: {A_RUNNER['label']}\n",
                 "    runs-on: [self-hosted, linux]\n")(_states_a_runner(subject))


def _plant_a_budget_the_host_evaluates(subject: Subject) -> Subject:
    return _edit("second.yml", "    timeout-minutes: 30\n",
                 "    timeout-minutes: ${{ fromJSON(vars.BUDGET) }}\n")(
        _states_a_runner(subject)
    )


def _plant_a_group_the_host_evaluates(subject: Subject) -> Subject:
    """An evaluated group against a named one: unestablished, under that form alone."""
    return _edit("first.yml", f"  group: {A_RUNNER['supersedes']}\n",
                 "  group: ${{ github.workflow }}-${{ github.ref }}\n")(
        _states_a_runner(subject)
    )


def _plant_a_group_stated_on_the_job(subject: Subject) -> Subject:
    """The host puts `concurrency` at both levels and the facet states one group.

    ⚠️ **A false drift before it was an absence.** Read at the document alone, a
    file that supersedes per job comes back as stating no group at all, and the
    comparison reported a correct project wrong — red forever, since moving the
    key up is the one edit that clears it and the file is right as written.
    """
    return _edit(
        "second.yml",
        f"concurrency:\n  group: {A_RUNNER['supersedes']}\n  cancel-in-progress: true\n",
        "",
    )(
        _edit("second.yml", "  second:\n",
              "  second:\n    concurrency:\n"
              f"      group: {A_RUNNER['supersedes']}\n"
              "      cancel-in-progress: true\n")(_states_a_runner(subject))
    )


ABSENCES = [
    ("a host kind whose definitions are not files", _plant_a_kind_with_no_readable_definitions),
    ("a definition stating no `name:`", _plant_a_definition_with_no_name),
    ("a definition that is not valid YAML", _plant_a_definition_that_is_not_yaml),
    ("a definition that could not be opened", _plant_a_definition_that_cannot_be_opened),
    ("an event block filtered on `branches-ignore`", _plant_an_ignore_filter),
    ("one event block stating both senses of one filter", _plant_both_path_keys_on_one_event),
    ("a path key carrying no glob at all", _plant_a_path_key_with_no_glob),
    ("one workflow filtering its events one sense each", _plant_events_filtered_one_sense_each),
    ("one workflow filtering its events differently", _plant_events_filtered_differently),
    ("an entry stating no `triggers`", _plant_an_entry_stating_no_triggers),
    ("a trigger § 2's grammar does not parse", _plant_a_trigger_the_grammar_does_not_parse),
    ("a job filter the host kind carries nowhere", _plant_a_job_filter_the_kind_cannot_carry),
    ("a runner chosen when the run starts", _plant_a_runner_chosen_at_run_time),
    ("a set of labels where § 2 states one", _plant_a_set_of_labels_where_one_is_stated),
    ("a budget the host evaluates", _plant_a_budget_the_host_evaluates),
    ("a supersession group the host evaluates", _plant_a_group_the_host_evaluates),
    ("a supersession group stated on the job", _plant_a_group_stated_on_the_job),
]


# --- the planted exemptions -------------------------------------------------
#
# The green side of the scope, which a count of drift cannot show. Each of these
# is a shape the facet and the files are *allowed* to differ in, and each was
# watched reddening with its own rule disabled.


def _plant_reordered_triggers(subject: Subject) -> Subject:
    """A trigger list in an order no file is in: the facet states a set (§ 2)."""
    return _entry(0, triggers=["push -> main", "pull_request -> *"])(subject)


def _plant_reordered_types(subject: Subject) -> Subject:
    """The types are a set and their order carries nothing (§ 2)."""
    return _entry(1, triggers=["pull_request(opened, edited) -> *",
                               "pull_request_review(submitted) -> *"])(subject)


def _plant_an_entry_mirroring_nothing(subject: Subject) -> Subject:
    """A run that duplicates no local command is still a run the facet states (§ 2)."""
    reader.as_block(subject.entries[0]).pop("mirrors")
    return subject


def _plant_a_quoted_name(subject: Subject) -> Subject:
    return _edit("first.yml", "name: First", 'name: "First"')(subject)


def _plant_an_inline_event_list(subject: Subject) -> Subject:
    """`on: [pull_request]` is the block form's own shorthand, filtering on nothing."""
    return _entry(0, triggers=["pull_request -> *"])(
        _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
              "on: [pull_request]\n")(subject)
    )


def _plant_an_inline_event(subject: Subject) -> Subject:
    return _entry(0, triggers=["pull_request -> *"])(
        _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
              "on: pull_request\n")(subject)
    )


def _plant_a_branch_list_of_several(subject: Subject) -> Subject:
    """Several refs of one event are several triggers, which the list already states."""
    return _entry(0, triggers=["pull_request -> *", "push -> main", "push -> release/*"])(
        _edit("first.yml", "    branches: [main]\n", "    branches: [main, release/*]\n")(subject)
    )


def _plant_a_block_sequence_filter(subject: Subject) -> Subject:
    """A filter written as a block sequence states what the flow sequence states."""
    return _entry(0, paths=["plugins/**"])(
        _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
              "on:\n  pull_request:\n    paths:\n      - plugins/**\n  push:\n"
              "    branches: [main]\n    paths:\n      - plugins/**\n")(subject)
    )


def _plant_an_excluding_filter_both_sides_state(subject: Subject) -> Subject:
    """The green side of the sense: both halves excluding the same paths (§ 2).

    ⛔ Asserted on its own terms, because a dimension can be made to agree by
    not being read: with the sense dropped from the comparison this plant is
    green and so is every violation beside it, and only the pair tells the two
    apart.

    ⚠️ **Verified by disabling the reading rather than by argument.** With the
    host's excluding key put back in `UNSTATABLE`, this plant goes
    **undetermined** rather than red -- the arm the exemption loop asserts
    separately -- and three of the four violations above go green with it,
    every one whose file carries that key. The fourth still reddens, its
    divergence being on the entry's side alone.
    """
    return _entry(0, paths=dict(AN_EXCLUDING_FILTER))(
        _excludes_in_the_file("docs/**")(subject)
    )


def _plant_an_excluding_filter_written_as_a_block_sequence(subject: Subject) -> Subject:
    """The excluding key written as a block sequence states what the flow sequence states."""
    return _entry(0, paths=dict(AN_EXCLUDING_FILTER))(
        _edit("first.yml", "on:\n  pull_request:\n  push:\n    branches: [main]\n",
              "on:\n  pull_request:\n    paths-ignore:\n      - docs/**\n  push:\n"
              "    branches: [main]\n    paths-ignore:\n      - docs/**\n")(subject)
    )


def _plant_a_job_no_member_names(subject: Subject) -> Subject:
    """A job mirroring no local command is left out of the list rather than written in (§ 2)."""
    return _entry(1, jobs=[{"job": "second", "mirrors": "the-second-command"}])(subject)


def _plant_two_members_naming_one_job(subject: Subject) -> Subject:
    """The mapping is many-to-one towards the job, which § 2 declines to refuse."""
    return _entry(1, jobs=[{"job": "second", "mirrors": "the-second-command"},
                           {"job": "second", "mirrors": "a-second-command-of-that-job"}])(subject)


def _plant_a_runner_stated_and_met(subject: Subject) -> Subject:
    """Both sides stating one runner, one budget and one group: the green side."""
    return _states_a_runner(subject)


def _plant_no_runner_stated_and_the_files_disagreeing(subject: Subject) -> Subject:
    """§ 2's legitimate absence, asserted on the shape that would tempt a guess.

    ⛔ The files are deliberately left saying **different** things -- one job on
    a label the others are not, one with a budget and the rest without, one
    workflow in a group -- while the project states no `host.runner`. A check
    that had guessed the host kind's default, or taken the majority label as the
    answer, would report drift here. The project has stated that the kind's own
    default is the answer, and this check has no subject in that dimension.

    ⚠️ **Verified by disabling the exemption, twice.** With the label check's
    `runner is None` arm replaced by a guessed `ubuntu-latest`, this plant goes
    red; with the budget check's arm replaced by a guessed thirty minutes, it
    goes red again -- and that second run reddens the **baseline** too, which is
    the shape a guessed default has on every project in this repository. The
    group arm is the same `runner is None` guard and the same three lines; what
    is not asserted by disabling is the group arm alone, because a plant stating
    no `supersedes` cannot carry a group divergence to be found.
    """
    subject.runner = None
    return _edit("second.yml", A_DEFAULT_LABEL, "    runs-on: a-label-nobody-stated\n")(
        _edit("first.yml", A_DEFAULT_LABEL,
              A_DEFAULT_LABEL + "    timeout-minutes: 7\n")(subject)
    )


def _plant_paths_beside_workflow_dispatch(subject: Subject) -> Subject:
    """A bare `workflow_dispatch` beside a filtered `pull_request` states one filter.

    ⛔ The event the host starts on no change carries no path filter at all, so
    its bare form is the host's grammar and not a second filter. ⚠️ Read as one,
    every workflow of this shape left the dimension unestablished for good.
    """
    return _filtered_beside_workflow_dispatch(["plugins/**"])(subject)


def _plant_a_per_pull_request_group_stated_and_met(subject: Subject) -> Subject:
    """§ 2's mapping form and every file in the kind's group: agreement, not absence."""
    return _states_a_per_pull_request_group(subject)


def _plant_a_per_pull_request_group_spaced_otherwise(subject: Subject) -> Subject:
    """The whitespace inside an expression is the host's to drop, not a second group."""
    return _a_per_pull_request_group_of(
        "${{github.workflow}}-${{ github.event.pull_request.number||github.run_id }}"
    )(subject)


EXEMPTIONS = [
    ("a job two checks share, each a step in the one form", _states_a_group),
    ("a check's condition with its expression spaced otherwise",
     _a_group_with("${{ !cancelled() && steps.ready.outcome == 'success' }}",
                   "${{!cancelled()&&steps.ready.outcome=='success'}}")),
    ("a change filtered on what its checks watch, and a push on nothing", _a_filtered_change()),
    ("a shared job that selects its checks", _a_group_that_selects(SELECTED)),
    ("a shared job that selects one check and always runs the other", _partly_watched()),
    ("a shared job that runs each check it could select",
     _a_group_that_selects("${{ !cancelled() && steps.ready.outcome == 'success' }}")),
    ("a trigger list in another order", _plant_reordered_triggers),
    ("a type clause in another order", _plant_reordered_types),
    ("an entry mirroring nothing", _plant_an_entry_mirroring_nothing),
    ("a quoted `name:`", _plant_a_quoted_name),
    ("an inline event list", _plant_an_inline_event_list),
    ("a single event written as a scalar", _plant_an_inline_event),
    ("a `branches:` list of several patterns", _plant_a_branch_list_of_several),
    ("a filter written as a block sequence", _plant_a_block_sequence_filter),
    ("an excluding filter both sides state", _plant_an_excluding_filter_both_sides_state),
    ("an excluding filter written as a block sequence",
     _plant_an_excluding_filter_written_as_a_block_sequence),
    ("a job of the file no member names", _plant_a_job_no_member_names),
    ("two members naming one job", _plant_two_members_naming_one_job),
    ("a runner stated and every job meeting it", _plant_a_runner_stated_and_met),
    ("no runner stated, the files saying what they like",
     _plant_no_runner_stated_and_the_files_disagreeing),
    ("a filtered `pull_request` beside a bare `workflow_dispatch`",
     _plant_paths_beside_workflow_dispatch),
    ("a group per pull request stated and every file in it",
     _plant_a_per_pull_request_group_stated_and_met),
    ("that group with its expressions spaced otherwise",
     _plant_a_per_pull_request_group_spaced_otherwise),
]


# --- the planted subjects ---------------------------------------------------
#
# ⛔ The fourth reading, and the one neither a problem list nor an absence list
# can show: a project with nothing on either side. The first has to be reported
# as *no subject*; the second -- an empty facet with definitions behind it -- has
# to be drift instead, which is where this reading is most tempting and most
# wrong. The flag is which of the two a plant expects.


def _plant_both_sides_empty(subject: Subject) -> Subject:
    subject.entries = []
    subject.texts = {}
    return subject


def _plant_an_empty_facet_with_definitions(subject: Subject) -> Subject:
    subject.entries = []
    return subject


SUBJECTLESS = [
    ("nothing stated and nothing defined", _plant_both_sides_empty, True),
    ("an empty facet with definitions behind it", _plant_an_empty_facet_with_definitions, False),
]


# --- the reader's own cost --------------------------------------------------

# How many refs the adversarial definition states. ⚠️ Far past the point where a
# reader that proves failure by enumerating partitions of the rest of the file
# can finish: the shape this guards against took seconds at two dozen lines, and
# each line doubled it.
ADVERSARIAL_REFS = 1000

# The wall clock the read has to come in under. ⛔ Enforced rather than noted: a
# pattern that can backtrack exponentially is a gate that hangs the session it
# runs in rather than reddening, which is the one failure no problem list can
# report. Generous by three orders of magnitude against what a linear read costs,
# so a loaded runner does not redden this and nothing super-linear passes it.
ADVERSARIAL_BUDGET = 2.0


def _adversarial() -> tuple[str, set[Trigger]]:
    """A definition carrying the two shapes that wedge a line-unanchored pattern.

    Blank lines **inside** the event block and left-margin keys after it: a
    lookahead that cannot stop at a left-margin line following a blank one has no
    reachable stopping point, and proves its failure by partitioning the rest of
    the file. ⚠️ The answer is asserted beside the clock, because a reader can be
    fast and wrong -- swallowing `concurrency:` into the block is the measured
    form of that.
    """
    refs = [f"release/{number}" for number in range(ADVERSARIAL_REFS)]
    body = "".join(
        f"      - {ref}\n" + ("\n" if number % 8 == 7 else "")
        for number, ref in enumerate(refs)
    )
    text = (
        "name: Adversarial\n"
        "on:\n"
        "  push:\n"
        "    branches:\n"
        f"{body}"
        "\n"
        "permissions: {}\n"
        "\n"
        "concurrency:\n"
        "  group: adversarial\n"
        "\n"
        "jobs:\n"
        "  adversarial:\n"
        "    runs-on: ubuntu-latest\n"
    )
    return text, {("push", None, ref) for ref in refs}


def assert_the_reader_is_linear() -> list[str]:
    """The read of an adversarial definition, held to the clock and to its answer."""
    text, expected = _adversarial()
    started = time.perf_counter()
    found = read_definition(text, "planted/adversarial.yml")
    elapsed = time.perf_counter() - started
    failures: list[str] = []
    if elapsed > ADVERSARIAL_BUDGET:
        failures.append(
            f"reading {ADVERSARIAL_REFS} refs took {elapsed:.3f}s, over the {ADVERSARIAL_BUDGET}s "
            f"budget. A reader that is super-linear in the block's length hangs the session "
            f"rather than reddening."
        )
    if found.triggers != expected:
        failures.append(
            f"read {len(found.triggers) if found.triggers is not UNKNOWN else 'nothing'} of "
            f"{len(expected)} refs, and a reader that is fast and wrong swallows the "
            f"left-margin keys after the block into it."
        )
    if found.name != "Adversarial" or found.jobs != {"adversarial"}:
        failures.append(
            f"read the name {found.name!r} and the jobs {found.jobs!r}, so the block did not "
            f"stop where the file ends it."
        )
    return failures


# --- the self-test ----------------------------------------------------------


def self_test() -> int:
    """Every plant, against a baseline whose own premises are asserted first.

    ⛔ The planted subject has to start in **agreement and fully established**,
    and both halves are checked before a plant runs. A plant measured against a
    baseline that already drifts proves nothing, and one measured against a
    baseline that already reports an absence makes the absence assertions pass
    for the wrong reason -- which is the shape that holds while asserting
    nothing.
    """
    by_name = dict(CHECKS)
    subject = _a_subject()
    baseline = {name: set(check(subject)) for name, check in CHECKS}
    absent = set(undeterminable(subject))
    failures = 0

    if absent:
        print(f"  UNDETERMINED BASELINE  the planted subject reports {len(absent)} absence(s)")
        for line in sorted(absent):
            print(f"                         - {line}")
        failures += 1
    if any(baseline.values()):
        print("  DRIFTED BASELINE       the planted subject does not agree with itself")
        for name, found in baseline.items():
            for line in sorted(found):
                print(f"                         - {name}: {line}")
        failures += 1

    for name, label, plant in VIOLATIONS:
        if set(by_name[name](plant(subject.copy()))) - baseline[name]:
            print(f"  red on                 {name}: {label}")
        else:
            print(f"  STAYED GREEN           {name}: {label}")
            failures += 1

    # ⛔ What an absence note has to *name*, which the loop below only counts:
    # `Definition`'s own contract is one reason per fact naming the key rather
    # than the file alone, and a value no reader can walk reported neither the
    # key nor the dimension — unactionable for whoever had to go and look.
    unreadable = _edit(
        "first.yml", "  pull_request:\n", "  pull_request:\n    paths-ignore:\n      a: 1\n",
    )(subject.copy())
    said = "  ".join(sorted(set(undeterminable(unreadable)) - absent))
    if "`paths-ignore:`" in said:
        print("  named the key           absent: a path value no reader can walk")
    else:
        print("  NAMED NO KEY            absent: a path value no reader can walk")
        print(f"                         - {said}")
        failures += 1

    for label, plant in ABSENCES:
        planted = plant(subject.copy())
        reported = set(undeterminable(planted)) - absent
        drifted = {
            line for _name, check in CHECKS for line in check(planted)
        } - {line for found in baseline.values() for line in found}
        if not reported:
            print(f"  WENT UNREPORTED        absent: {label}")
            failures += 1
        elif drifted:
            print(f"  REPORTED AS DRIFT      absent: {label}")
            failures += 1
        else:
            print(f"  reported               absent: {label}")

    for label, plant, subjectless in SUBJECTLESS:
        planted = plant(subject.copy())
        stood_down = no_subject(planted) is not None
        drifted_at_all = bool([line for _name, check in CHECKS for line in check(planted)])
        if stood_down is not subjectless:
            print(
                f"  {'CLAIMED A SUBJECT' if subjectless else 'STOOD DOWN':<22} "
                f"subject: {label}"
            )
            failures += 1
        elif not subjectless and not drifted_at_all:
            print(f"  REPORTED NO DRIFT      subject: {label}")
            failures += 1
        else:
            print(f"  {'no subject' if subjectless else 'red on':<22} subject: {label}")

    for label, plant in EXEMPTIONS:
        planted = plant(subject.copy())
        added = {line for _name, check in CHECKS for line in check(planted)} - {
            line for found in baseline.values() for line in found
        }
        reported = set(undeterminable(planted)) - absent
        if added:
            print(f"  WENT RED               exempt: {label}")
            failures += 1
        elif reported:
            print(f"  WENT UNDETERMINED      exempt: {label}")
            failures += 1
        else:
            print(f"  green on               exempt: {label}")

    # ⛔ What the violation loop above cannot assert: **what the report says.**
    # It asks whether a new line appeared in the named check and never what is
    # in it, so the sense word `_shown_filter` exists to put there is held by
    # nothing. ⚠️ Measured by review: with the two phrases transposed -- an
    # excluding filter reported as the paths a run watches and the reverse --
    # every plant stayed red and the suite stayed green, while the shipped line
    # described each side as the other.
    for label, plant, says in (
        ("an entry excluding what the file does not",
         _plant_an_excluding_filter_the_file_does_not_carry,
         ("host.checks[0] states the paths it excludes",
          "filters on nothing")),
        ("a file excluding what the entry does not",
         _plant_an_excluding_filter_the_entry_does_not_carry,
         ("states no `paths`", "filters on the paths it excludes")),
        ("one filter in two senses", _plant_two_senses_of_one_filter,
         ("states the paths it watches", "states the paths it excludes")),
    ):
        found = set(
            check_every_entrys_paths_are_its_workflows_own(plant(subject.copy()))
        ) - baseline["every entry's paths are its workflow's own"]
        line = "  ".join(sorted(found))
        if all(phrase in line for phrase in says):
            print(f"  said                   reported: {label}")
        else:
            print(f"  SAID THE OTHER SENSE   reported: {label}")
            print(f"                         - {line}")
            failures += 1

    # ⛔ The read itself, from a project's own file, where a job names a command
    # root: the planted subjects above are built past the reader, so nothing
    # above reaches the two ways the read refused a facet the reader accepted --
    # a collection of one root refused as a project-level read, and the single
    # form's command roots dropped from the walk.
    for label, shape, root in (
        ("the single form, command roots at the top level", "single", None),
        ("a collection of one root, command roots in its entry", "one-root", None),
        ("the same collection with its root named", "one-root", "a-root"),
        ("a project that selects its checks", "selects", None),
    ):
        said = _read_from_a_project(shape, root)
        if said:
            print(f"  REFUSED OR DRIFTED     read: {label}")
            print(f"                         - {said}")
            failures += 1
        else:
            print(f"  read and agreed        read: {label}")

    over = assert_the_reader_is_linear()
    for line in over:
        print(f"  OVER BUDGET            linear: {line}")
        failures += 1
    if not over:
        print(f"  linear on              {ADVERSARIAL_REFS} refs, under {ADVERSARIAL_BUDGET}s")

    if failures:
        print(
            f"\n{failures} assertion(s) did not hold. A check that cannot fail is not a check, "
            "an absence that is not reported is a green nobody earned, and an exemption that "
            "cannot pass is not an exemption."
        )
    return 1 if failures else 0


# --- the command ------------------------------------------------------------


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    root: str | None
    self_test: bool


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Hold `host.checks` to the host's own workflow definitions (§ 2).",
    )
    parser.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to (§ 1)",
    )
    parser.add_argument(
        "--root",
        help="which of § 1's code roots to hold, where the collection states the facet per root",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="assert each check reddens on each planted violation, each planted absence is "
        "reported, each planted exemption stays green and the reader is linear, then hold "
        "the facet",
    )
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        print(
            "Asserting the checks redden on each planted violation "
            f"({len(VIOLATIONS)}), report each planted absence ({len(ABSENCES)}), read each "
            f"planted subject ({len(SUBJECTLESS)}), stay green on each planted exemption "
            f"({len(EXEMPTIONS)}), and read an adversarial definition in linear time:"
        )
        if self_test():
            return 1
        print()

    try:
        subject = read_subject(args.skills_root, args.root)
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1

    absent = no_subject(subject)
    if absent is not None:
        # ⛔ Not a verdict. A run printing green with nothing on either side to
        # compare would be a check holding nothing, which reports green forever.
        print(absent, file=sys.stderr)
        return 2

    results = run(subject)
    for name, found in results.items():
        print(f"  {'FAIL' if found else 'ok  '}  {name}")

    problems = [problem for found in results.values() for problem in found]
    notes = undeterminable(subject)
    if problems:
        print(f"\n{len(problems)} drift(s) between `host.checks` and {subject.directory}:\n")
        for problem in problems:
            print(f"  - {problem}")
    if notes:
        print(f"\n{len(notes)} dimension(s) this run could not establish:\n")
        for note in notes:
            print(f"  - {note}")

    if problems:
        print(
            "\n⛔ Which side is wrong is not this check's to say, and nothing here was edited: "
            "a statement the host's own definitions contradict is repaired by whoever knows "
            "which of the two was meant."
        )
        return 1
    if notes:
        print(
            "\nNo drift was found and the run is not green: a dimension that could not be "
            "established is no answer about the facet (§ 2), never agreement with it."
        )
        return 2
    # ⚠️ Never `UNKNOWN` here: a kind keeping no definitions in files has a note
    # above, and the run has already stopped on it.
    definitions = subject.definitions
    counted = 0 if definitions is UNKNOWN else len(definitions)
    print(
        f"\n`host.checks` states {len(subject.checks)} run(s) and "
        f"{counted} definition(s) under {subject.directory} state the same "
        "names, triggers, paths and jobs."
    )
    # ⛔ Said rather than left to be inferred from the green above: a dimension
    # this run did not compare is not a dimension it agreed on, and the absent
    # runner statement is the one place that distinction is invisible otherwise.
    print(
        "`host.runner` states where the jobs run, and every job meets it."
        if subject.runner is not None else
        "`host.runner` is absent, so where the jobs run was not compared at all: § 2 "
        "makes that the host kind's own default answering, and this check holds no "
        "label, budget or supersession group against a file."
    )
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
