from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402
import throttle  # noqa: E402
from _key_inventory import _remember  # noqa: E402
from _values import ConfigError  # noqa: E402

OPERATION_COLUMN = "Operation"
ABSENT_COLUMN = "When the capability is absent"

# An operation's name, written as a code span in the first cell. A row whose
# first cell is prose is not an operation, which is what keeps this from reading
# the three documents' tables if the headers ever collide.
OPERATION_NAME = re.compile(r"^`(?P<name>[a-z][a-z0-9_]*)`$")

# What a port's name is the kind of. ⛔ Stripped from the name rather than stated
# per port: the refusals below are keyed on the configuration block a person would
# edit -- `tracker.operations.read_item` -- and a port whose prefix were written
# out separately would be a second spelling of the path its own marker sits on.
KIND_SUFFIX = ".kind"


class HostUnavailable(Exception):
    """The tracker did not answer.

    ⛔ **Declared by the contract, not by an implementation**, so a role can tell
    a broken call from a missing capability without knowing which tracker it is
    talking to. An implementation raises this and `Port.invoke` turns it into an
    `Outcome` with `failed` set; that is the one exception the port converts
    rather than letting through, because the alternative is the traceback this
    module exists to keep away from a role.

    ⚠️ It is **not** an absence. An absence is a stated decision with a stated
    fallback; this is the network, the credential or the repository being wrong,
    and a role that retried the fallback here would be answering a question
    nobody could ask. The message names the command, so the failure is
    reproducible by hand.
    """


class HostThrottled(HostUnavailable):
    """The host refused the call for a rate limit, and named how long to wait.

    ⛔ **A failure of its own and not the host failing to answer**: the host did
    answer, with a refusal that lifts after a wait the answer itself states --
    `retry-after`, else the reset where nothing remains, else GitHub's floor --
    read by `throttle.reading`. `Port.invoke` reports it `failed` as it reports
    its parent, with `throttled` set and the wait beside it, so a role reads the
    wait off the outcome rather than out of a sentence.

    ⚠️ A subclass, so that every reader catching `HostUnavailable` still catches
    it: a throttle is never an answer, and the narrower class is read only where
    a caller has something different to do with it.
    """

    def __init__(self, message: str, wait: int, source: str = "") -> None:
        super().__init__(message)
        self.wait = wait
        # Which header named the wait, or empty where the answer named none and
        # the floor stands in -- what a repeat's doubling turns on.
        self.source = source


def refuse_a_throttle(shown: str, stdout: str, stderr: str) -> None:
    """Raise `HostThrottled` where a failed call's own refusal is one for a rate limit.

    ⛔ The one place every GitHub transport turns a refusal into the throttled
    failure, read off `throttle.refused_text` -- the header blocks and standard
    error, never a body.
    """
    found = throttle.reading(throttle.refused_text(stdout, stderr))
    if found is not None:
        raise HostThrottled(
            f"`{shown}` was refused for a rate limit: {found.said or 'the host gave no line'}",
            found.wait,
            found.source,
        )


class AbsentForShape(Exception):
    """The operation is absent for the shape of facet this configuration hands it.

    ⛔ **Declared by the contract, not by an implementation**, for
    `HostUnavailable`'s reason: a role must be able to tell this from a broken
    call without knowing which tracker answered. An implementation raises it
    where the tracker performs the operation on one shape of a facet and has
    nothing to perform it on in the shape this configuration states -- and
    `Port.invoke` answers with the stated fallback, exactly as for an operation
    not implemented at all, with the implementation's reason beside it.

    ⚠️ It is **not** a refusal. A configuration the surface rules out is still a
    `ConfigError` raised where it is read; this is a configuration the surface
    allows, on a tracker that cannot do this one thing with it.
    """


class ChangedSince(Exception):
    pass


def folded_body(text: object) -> str:
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines).rstrip("\n")


def same_body(one: object, other: object) -> bool:
    return folded_body(one) == folded_body(other)


def hold_as_read(item: object, held: object, before: object) -> None:
    if not same_body(held, before):
        raise ChangedSince(
            f"the body of item {item} is not the one handed as read, so somebody edited "
            "it since. Nothing was written: read the item again, and decide over what it "
            "says now."
        )


def hold_as_written(item: object, held: object, sent: object) -> None:
    if not same_body(held, sent):
        raise HostUnavailable(
            f"the body of item {item} was written and read back different from the one "
            "sent, so what the tracker holds has to be read before anything rests on it"
        )


def added_lines(before: object, after: object) -> str:
    held = set(folded_body(before).split("\n"))
    return "\n".join(line for line in folded_body(after).split("\n") if line not in held)


# A table row's cells, split on its **unescaped** pipes -- the grammar
# `tools/check_single_source.py` already reads markdown tables with. A pipe
# inside a cell is written `\|`, and splitting on every pipe would silently shift
# every cell after it: measured on a fallback containing an alternation, which is
# this surface's own idiom, the operation took the wrong column's text.
CELL_SPLIT = re.compile(r"(?<!\\)\|")


def _row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    cells: list[str] = CELL_SPLIT.split(stripped)
    return [cell.strip().replace(r"\|", "|") for cell in cells]


# ⛔ Level two exactly, and not any heading from level two down. A port's `kind`
# fence sits in its section's own prose, above every subsection, so the reader
# beside this file reports the `##` title as that marker's section -- while the
# operation table sits under a `###` of its own. Tracking the nearest heading of
# any depth made those two different strings, and the contract then read the
# marker's section as one carrying no table at all. The section a port owns is the
# `##` one, and both halves resolve to it.
SECTION_HEADING = re.compile(r"^##\s+(?P<title>.+?)\s*$")


_Tables = tuple[tuple[str, tuple[tuple[str, ...], ...]], ...]
_TABLES: dict[str, _Tables] = {}


def _tables(text: str) -> _Tables:
    """Every markdown table in document order, with the heading it sits under.

    Fenced blocks are skipped by a line toggle rather than a paired regex, for
    the reason the sweep in `tools/` records: one trailing space after a fence's
    language tag makes a paired regex pair the wrong fences. ⚠️ A fence also
    **ends** the table above it -- it used to merely be skipped, which glued an
    unrelated table's rows onto the one before it and read them as operations.

    ⛔ The heading travels with the table because § 26 makes the section a
    **parameter** of this contract rather than a fact baked into it: two ports
    state two tables with the same columns, and a lookup by columns alone has one
    answer for both. ⚠️ Headings inside a fence are not headings -- a `markdown`
    example carrying a `##` line would otherwise move every table after it into a
    section the document does not have, which is the mistake `config.py`'s own
    fence walk records paying for.
    """
    if text in _TABLES:
        return _TABLES[text]
    tables: list[tuple[str, tuple[tuple[str, ...], ...]]] = []
    current: list[tuple[str, ...]] = []
    heading = ""

    def flush() -> None:
        nonlocal current
        if current:
            tables.append((heading, tuple(current)))
            current = []

    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            flush()
            continue
        if fenced:
            continue
        if line.lstrip().startswith("|"):
            cells = _row(line)
            if not all(set(cell) <= set("-: ") for cell in cells):
                current.append(tuple(cells))
            continue
        flush()
        titled = SECTION_HEADING.match(line)
        if titled:
            heading = titled.group("title").strip()
    flush()
    return _remember(_TABLES, text, tuple(tables))


def _is_operation_table(header: tuple[str, ...]) -> bool:
    return header[0] == OPERATION_COLUMN and header[-1] == ABSENT_COLUMN


def operation_sections(surface_text: str) -> list[str]:
    """Every heading under which an operation table sits, in document order.

    What `surface_ports` holds the declared ports against: a table carrying these
    columns under a section no marker names is an operation list no port reads,
    which is the half of § 26's *one table per port, one port per table* that the
    per-port lookup below cannot see.
    """
    return [
        heading
        for heading, table in _tables(surface_text)
        if _is_operation_table(table[0])
    ]


def operations(surface_text: str, section: str, prefix: str) -> dict[str, str]:
    """`operation -> what the procedure does when its capability is absent`.

    Read from the operation table under `section`, which is where that port's
    marker puts it (§ 26). Four shapes are refused rather than read past, each
    naming what it refuses on, because every one of them silently changes the
    list or a fallback: a second table with these headers under the same section
    (the list is stated once per port), an operation stated twice, a row with a
    cell missing or added, and an operation whose absent case is blank. A
    fallback nobody wrote is the absence this contract exists to remove, and
    defaulting one here would move the text into this file.

    `prefix` is the configuration block the refusals are keyed on, so a person
    reading one is sent to the keys they would edit rather than to another port's.
    """
    found: dict[str, str] = {}
    matching = 0
    for heading, table in _tables(surface_text):
        if heading != section or not _is_operation_table(table[0]):
            continue
        header = table[0]
        matching += 1
        if matching > 1:
            raise ConfigError(
                os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
                f"states more than one `{OPERATION_COLUMN}` / `{ABSENT_COLUMN}` "
                f"table under § {section}, so the `{prefix}` port's operation list "
                "is stated more than once and the tables may disagree. One table "
                "per port.",
            )
        for cells in table[1:]:
            match = OPERATION_NAME.match(cells[0])
            if not match:
                continue
            name = match.group("name")
            if len(cells) != len(header):
                # A row one cell short takes the *middle* column as its absent
                # case and reads as a perfectly good fallback. Measured on a row
                # whose last two pipes had nothing between them.
                raise ConfigError(
                    f"{prefix}.operations.{name}",
                    f"is stated in a row of {len(cells)} cells where the table's "
                    f"header has {len(header)}. A row with a cell missing takes "
                    "another column's text as its absent case and reads as sound.",
                )
            fallback = " ".join(cells[-1].split())
            if name in found:
                # Two rows for one operation are two fallbacks that may
                # disagree, which is the defect this contract is here to stop
                # rather than something to resolve by row order.
                raise ConfigError(
                    f"{prefix}.operations.{name}",
                    "is stated twice, so it has two absent cases and the second "
                    "would silently win. One row per operation.",
                )
            if not fallback:
                raise ConfigError(
                    f"{prefix}.operations.{name}",
                    "is stated with no absent case. Every operation states what "
                    "the procedure does when its capability is missing -- that "
                    "table column is the fallback, and nothing here supplies one.",
                )
            found[name] = fallback

    if not found:
        raise ConfigError(
            os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
            f"states no `{OPERATION_COLUMN}` / `{ABSENT_COLUMN}` table whose rows "
            f"name an operation under § {section}, so the `{prefix}` port has no "
            "operation list to hold an adapter to. Either the surface changed "
            "shape, the table's headers were reworded, or its `# port:` marker "
            "sits under a different section from its table.",
        )
    return found


class PortSpec:
    """One port, as the surface declares it.

    Three facts and no fourth, every one of them off the `# port:` marker § 26
    states: the configuration key carrying the kind -- which **is** the port's
    name -- the section its operation list is read from, and the directory its
    implementations live in. ⛔ Nothing here is written in this module. A list of
    ports in the contract would be the shape § 3 already forbids for capabilities:
    a second statement allowed to disagree with the one that is read.
    """

    def __init__(self, name: str, section: str, package: str):
        self.name = name
        self.section = section
        self.package = package

    @property
    def prefix(self) -> str:
        """The configuration block this port's refusals are keyed on."""
        return self.name[: -len(KIND_SUFFIX)]

    @property
    def directory(self) -> str:
        """Where this port's implementations sit, beside this file."""
        return os.path.join(SCRIPTS_DIR, self.package)

    def operations(self) -> dict[str, str]:
        with config.open_surface(config.SURFACE) as handle:
            return operations(handle.read(), self.section, self.prefix)

    def __repr__(self) -> str:  # pragma: no cover -- a failure message's shape
        return f"PortSpec({self.name!r}, {self.section!r}, {self.package!r})"


def surface_ports(surface_text: str | None = None) -> dict[str, PortSpec]:
    """`the kind's path -> its PortSpec`, for every port the surface declares.

    ⛔ Held both ways, here rather than at the first query: a port whose kind is
    marked and whose section carries no operation table is refused when its list
    is asked for, and a table carrying the operation columns under a section no
    marker names is refused **here** -- the per-port lookup cannot see it, and an
    operation list no port reads is a list this contract would silently not hold
    an adapter to.
    """
    if surface_text is None:
        with config.open_surface(config.SURFACE) as handle:
            surface_text = handle.read()
    declared = config.surface_facts(surface_text)["ports"]
    specs = {
        name: PortSpec(name, section, package)
        for name, (section, package) in declared.items()
    }
    # ⛔ And the other direction of § 26's *one port per table*, which the orphan
    # check below cannot see: two markers naming one **section** are two ports
    # reading one operation list, and two naming one **package** are two ports
    # over one registry -- where the second port resolves an implementation
    # registered for the first and never held to its own closed list, so every
    # operation answers from an adapter built for somebody else. Both were
    # reachable by editing the surface and neither was refused, measured.
    for facet, taken in (("section", "section"), ("directory", "package")):
        seen: dict[str, str] = {}
        for name in sorted(specs):
            value: str = specs[name].section if taken == "section" else specs[name].package
            if value in seen:
                raise ConfigError(
                    os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
                    f"declares `{seen[value]}` and `{name}` with one {facet}, "
                    f"{value!r}. The surface states one table per port and one "
                    "port per table: two ports sharing a section read one list, "
                    "and two sharing a directory resolve one registry -- so an "
                    "implementation built for one answers for the other, held to "
                    "a list it was never checked against.",
                )
            seen[value] = name
    sections = {spec.section for spec in specs.values()}
    for heading in operation_sections(surface_text):
        if heading not in sections:
            raise ConfigError(
                os.path.relpath(config.SURFACE, config.PLUGIN_ROOT),
                f"states an `{OPERATION_COLUMN}` / `{ABSENT_COLUMN}` table under "
                f"§ {heading}, which no `# port:` marker names. That is an "
                "operation list no port reads and no adapter is held to -- the "
                "surface states one table per port and one port per table.",
            )
    return specs


class Adapter:
    """One tracker behind the port.

    An adapter is a mapping from an operation's name to the callable that
    performs it, and that mapping **is** the capability declaration (§ 3): there
    is no second list to disagree with it. An operation the surface does not
    state is refused at registration, so an adapter cannot grow a private
    operation that no role could portably call.
    """

    def __init__(
        self,
        operations: dict[str, object] | None = None,
        *,
        binder: Callable[[config.Config], object] | None = None,
        state_only: bool = False,
    ):
        self.operations: dict[str, object] = dict(operations or {})
        self._binder = binder
        # ⛔ The tracker's fact, stated where its operations are: whether open and closed are
        # its only record of where an item stands, so a closing reference completes the item
        # (§ 41 → A criterion only a deploy target can answer).
        self.state_only = state_only

    def implements(self, operation: str) -> bool:
        return operation in self.operations

    def bind(self, configuration: config.Config) -> None:
        """Hand the implementation the configuration it is answering for.

        ⛔ Called by `Port.invoke` before every operation, so an implementation
        never resolves a project for itself. Which project a write lands on is
        the configuration's to say and the port's to pass; an implementation that
        read it from the working directory would address the wrong repository
        wherever a role is not standing in the project it is acting on -- and
        would have done something plausible first.

        An implementation with no `binder` needs nothing, which is every double
        in the suite and the trackerless adapter.
        """
        if self._binder is not None:
            self._binder(configuration)

    def hold_to(self, stated: dict[str, str], prefix: str) -> None:
        for name in sorted(self.operations):
            if name not in stated:
                raise ConfigError(
                    f"{prefix}.operations.{name}",
                    "is implemented by an adapter and is not an operation the "
                    "surface states. The operation list is closed: an "
                    "implementation's own extra is either one of the stated "
                    "operations or a shape the surface has to grow first.",
                )


# The adapter for the kind that addresses nothing (§ 3's trackerless
# configuration, § 26's project with no destination): it implements nothing, so
# every operation takes its stated fallback. It is an adapter rather than a branch
# in the procedure -- which is the whole of why a `kind` of `none` reports as a
# configuration and never as a broken install. ⛔ One object for every port, there
# being nothing per-port about implementing nothing.
UNCONFIGURED = Adapter()

# Where this module sits, and so where every port's package sits: a port's own
# directory is the `# port:` marker's value joined onto this. ⛔ No directory is
# named here. Naming one would be the second statement of a fact the surface
# already carries, and naming the modules inside it would name the trackers --
# which this file is held to not doing.
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))

#
# ⛔ **Three answers and never two.** `read_vocabulary` (§ 3) is asked once per
# project, before a configuration exists, and what it answers about is a set a
# tracker may genuinely not have: a vocabulary read, one the tracker states none
# of, and one this toolkit could not establish are three different facts. A shape
# able to say only *these are the words* and *there are none* would collapse the
# last two, which is § 2's absence-of-signal rule arriving exactly where a step
# would otherwise write a guess into a project's own file.
#
# ⛔ **Stated here rather than in each implementation**, because every adapter
# answers in one shape and a consumer reads one set of words -- four spellings of
# *unestablished* would leave a reader taking three of them as a vocabulary that
# was read.
VOCABULARY_READ = "read"
VOCABULARY_NONE = "none"
VOCABULARY_UNESTABLISHED = "unestablished"
