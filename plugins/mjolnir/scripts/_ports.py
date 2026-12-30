from __future__ import annotations

import functools
import inspect
import json
import os
import re
import sys
from pathlib import Path
from typing import Callable, Mapping, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _held_lines  # noqa: E402
import config  # noqa: E402
import holder  # noqa: E402
from _port_contract import (  # noqa: E402
    AbsentForShape as AbsentForShape, Adapter as Adapter, ChangedSince, HostThrottled,
    HostUnavailable as HostUnavailable, PortSpec as PortSpec, SECTION_HEADING,
    UNCONFIGURED as UNCONFIGURED, VOCABULARY_NONE as VOCABULARY_NONE,
    VOCABULARY_READ as VOCABULARY_READ,
    VOCABULARY_UNESTABLISHED as VOCABULARY_UNESTABLISHED, folded_body as folded_body,
    same_body as same_body, surface_ports as surface_ports,
)
from _values import ConfigError  # noqa: E402

# The role an item answered with no change is closed on reaching, and the
# operation that closes it (§ 4 → An item answered with no change).
TERMINAL_ROLE = "terminal"
ACCEPTED_ROLE = "accepted"
CLOSE_ITEM = "close_item"

# The two writers this module has to tell apart from the rest, spelled out
# because which member of the `writer` set means what is not something an
# alternation says. Both are held to the surface by the self-test -- the
# discipline `config.py` already applies to its own two -- so renaming one there
# reddens the build instead of silently turning a refusal into the wrong words.
# `never` needs its own: § 4.2 states it as the case where the procedure writes
# nothing *and reports*, so a refusal handing the move to "that writer" would
# name a writer that does not exist.
PROCEDURE = "procedure"
NEVER = "never"

# § 4.2's person who ordered the work: a status they write is the procedure's to write only on
# their recorded go, handed over with the ask.
ORDERER = "orderer"

# The writer the deploying role asks as (§ 4.2, § 33). ⛔ A third constant rather
# than a widening of `PROCEDURE`: the two are different answers to *who may write
# this status*, and a guard that treated them as one would let any role write a
# status the project reserved for the deploy. ⚠️ Held to the surface by the
# self-test exactly as the two above are.
DEPLOY = "deploy"

# What a role is taken to be asking as where it says nothing. ⛔ `procedure`, so
# that every caller written before a deploying role existed is held exactly as it
# was -- which is what makes the parameter an addition rather than a change to
# what any existing ask means.
ASKED_AS = PROCEDURE

# ⛔ The writers a role in this procedure may ask as, and the whole of them. § 4.2
# states it in as many words: `procedure` is what every role but one asks as and
# `deploy` is the only other. The rest of that set names parties this procedure
# is not -- a merge's automation, the person who ordered the work, a mechanical
# path test -- so a caller naming one would be claiming to be somebody, which is
# the fabricated attestation the record rules out one section over.
#
# ⚠️ Without this the parameter inverts the guard it was added to: any caller
# could write any status by naming that status's own writer, and the one writer
# the guard refuses outright would be the only one left refusing.
ASKABLE_AS = (PROCEDURE, DEPLOY)

# § 32's key, spelled out for the reason the two writers above are and held to
# the surface by the self-test the same way: a refusal naming a key the surface
# has renamed sends somebody to edit a key that is not there.
REVERSALS = "reversals"

# § 4.8's writer key and § 33's two publishing operations, spelled out for the
# same reason and held to the surface the same way. ⛔ The **operation** names are
# held to § 3's own table rather than carried as literals a renamed row could
# leave matching nothing: `_stated` refuses a name the table has lost, so each of
# these is named once and the refusal arrives under the key somebody would edit.
CLOSED_BY = "closed_by"

# § 4.8's key saying how the current grouping is identified, named here because
# the refusals below are keyed on it. ⛔ **The tracker's own mark is read by one
# operation, `read_current_grouping`, and by no publishing ask**: a caller under
# `discoverable` reads it first and hands the value over, so a publishing ask
# given none is refused against *this* key rather than against the operation's
# argument list, which is where an unkeyed refusal would have sent somebody.
CURRENT = "current"
DISCOVERABLE = "discoverable"
GROUPING_ITEMS = "grouping_items"
READ_CURRENT = "read_current_grouping"
OPEN_GROUPINGS = "open_groupings"
BY_POSITION_SOURCE = config.BY_POSITION
MARK_RELEASED = "mark_grouping_released"
READ_RELEASED = "read_grouping_released"
CREATE_GROUPING = "create_grouping"

# § 3's read of what a merge will close, which the comparison below is made over.
CLOSING_LIST = "read_closing_list"
LINK_FOR_CLOSE = "link_for_close"

# The operation a writer refusal is reported against where the caller named none.
# ⛔ § 4.2's guard is shared by three directions now -- the advance, § 32's step
# backwards and § 33's grouping close -- and the two status directions report
# against the operation that would have written the status, so that stays the
# default and the third names its own.
WROTE_A_STATUS = "set_state"
WRITE_BODY = "write_body"
LINK_DEPENDENCY = "link_dependency"

# The kind that addresses nothing, shared by every port: § 3's trackerless
# configuration and § 26's project with no destination are the same statement one
# port apart, and both get the adapter that implements nothing. Spelled out for
# the reason the two writers above are, and held to **every** port's own kind set
# by the self-test -- a port whose alternation lost the word would otherwise have
# this module resolve `none` as a kind somebody forgot to build.
NONE = "none"

# The port `load()` answers for with no argument. ⛔ The default and not a second
# statement of what ports exist: the surface's markers are the statement, and the
# self-test holds this name to being one of them. Every role but § 9's asks for
# this one, which is the whole of why it is the default -- and § 26's is asked for
# by name, on the invocation, rather than by a second constant here.
TRACKER = "tracker.kind"

# The three answers `to_dict` gives about an adapter, and the only three. ⛔ Named
# here rather than written at the one place they are produced, because they are a
# **wire format**: a consumer outside this file matches on the word, so renaming
# one is a change to somebody else's lookup table. ⚠️ Measured on this change --
# `trackerless` became `unconfigured` and the readiness script's own three-way
# lookup, eleven lines from an edit in the same commit, raised `KeyError` for
# every configuration with no tracker. `_port_suite.py` holds `to_dict` to
# producing each of these, which is the assertion whose absence let that land.
STATE_REGISTERED = "registered"
STATE_UNCONFIGURED = "unconfigured"
STATE_ABSENT = "absent"
ADAPTER_STATES = (STATE_REGISTERED, STATE_UNCONFIGURED, STATE_ABSENT)


def section_body(surface_text: str, section: str) -> str:
    """The text of one `##` section, its heading line included.

    ⛔ Not part of reading the contract -- `_port_suite.py` plants with it, and a
    plant that edited the whole document would hit whichever section stated the
    thing first. Measured: a plant on the operation column's name unmade the
    *other* port's table, asserted nothing about the port under test, and read
    green.
    """
    lines = surface_text.splitlines(keepends=True)
    start, fenced = None, False
    for index, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        titled = SECTION_HEADING.match(line.rstrip("\n"))
        if not titled:
            continue
        if start is None:
            title: str = titled.group("title")
            if title.strip() == section:
                start = index
            continue
        return "".join(lines[start:index])
    return "".join(lines[start:]) if start is not None else ""


# A tracker's name reaches the surface as a `kind:` slug and prose as words, so
# the slug alone is the one spelling nobody writes. The de-slugged form is the
# grammar the sweep in `tools/` reads tracker names with, and this module holds
# itself to the same one rather than to a weaker substring test.
def names_a_tracker(text: str, kinds: list[str]) -> list[str]:
    """Which of `kinds` the text names, in either spelling, ignoring case."""
    found = []
    for kind in kinds:
        words = r"[\s_-]*".join(re.escape(part) for part in kind.split("-"))
        if re.search(words, text, re.I):
            found.append(kind)
    return found


def port_spec(name: str = TRACKER) -> PortSpec:
    """The one port named, refused where the surface declares no such port."""
    specs = surface_ports()
    try:
        return specs[name]
    except KeyError:
        raise ConfigError(
            name,
            "is not a port the surface declares. A port is declared by a "
            "`# port:` marker on its `kind` line, and the surface declares "
            f"{', '.join('`' + key + '`' for key in sorted(specs))}.",
        ) from None


def surface_operations(name: str = TRACKER) -> dict[str, str]:
    return port_spec(name).operations()


def _takes_a_list(parameter: inspect.Parameter) -> bool:
    """Whether an implementation's parameter is annotated as taking a list.

    ⛔ **The implementation's own signature is what answers**, not a table here:
    a list of list-taking operations kept beside the implementations would be a
    second statement of their parameters, free to disagree with them. Read off
    the annotation as text, since the implementations defer their annotations,
    and an optional list (`list[str] | None`) takes a list as much as a bare one.
    """
    annotation: object = parameter.annotation
    if annotation is parameter.empty:
        return False
    text = "list" if annotation is list else str(annotation).replace("typing.", "")
    text = re.sub(r"^Optional\[(.*)\]$", r"\1", text)
    return any(
        member.strip() == "list" or member.strip().startswith(("list[", "List["))
        for member in text.split("|")
    )


# Installed implementations, by package and then by `kind`, populated by
# discovery -- § 3 states why there is no written list and this file does not
# restate it. ⛔ Not read directly: a role asks a `Port`, and anything needing the
# set itself calls `load_adapters()`, since reading this before a sweep has run
# reports every kind as unbuilt. One report did exactly that. ⚠️ Keyed by
# **package** and not by port name: the package is what a sweep reads, and two
# ports resolving one directory would be two registries over one set of modules.
ADAPTERS: dict[str, dict[str, Adapter]] = {}

# Discovery runs once per package, and a package is marked done **after** a sweep
# that finished. ⚠️ Setting it first was a measured defect: a module that raised
# left discovery marked done over a half-filled registry, so every later query
# returned early and a kind that *was* built reported as one that never was --
# the single distinction § 3 asks this module to keep. A failure is remembered
# instead and re-raised on every call, because a broken implementation does not
# become an absence by being asked twice.
#
# ⛔ Both are per package rather than per process. A broken module behind one port
# must not make the other port's implementations read as absent, which is what one
# shared flag would do -- the two ports are swept independently and a failure
# belongs to the one whose directory holds it.
_discovered: set[str] = set()
_discovery_failed: dict[str, ConfigError] = {}


def installed(spec: PortSpec) -> dict[str, Adapter]:
    """This port's registry, created empty on first touch."""
    return ADAPTERS.setdefault(spec.package, {})


def register(spec: PortSpec, kind: str, adapter: Adapter) -> None:
    """Install an implementation for one kind of one port."""
    registry = installed(spec)
    if kind in registry:
        raise ConfigError(
            f"{spec.prefix}.kind.{kind}",
            "already has an implementation registered. Two adapters for one "
            "kind means a role's capability query has two answers.",
        )
    adapter.hold_to(spec.operations(), spec.prefix)
    registry[kind] = adapter


def load_adapters(spec: PortSpec | None = None) -> dict[str, Adapter]:
    """Import every implementation in one port's package and install it.

    **The module's presence is the install**, per § 3 -- which also states why no
    list of them is written anywhere, so this does not restate it. Which directory
    is swept is the port's `# port:` marker (§ 26) and never an argument a caller
    composes.

    ⚠️ Imported at the first capability query rather than at module scope, so a
    script that asks no port for anything loads no adapter.

    An adapter that fails to import is **not** silently skipped, and not on the
    second ask either. A module that is present and broken is the toolkit's own
    mistake -- the one thing § 3 holds apart from an absence -- and swallowing it
    would report a kind that was built as a kind that never was. The refusal is
    remembered and re-raised, with the module named in both cases: failing to
    import and naming no kind are the same class of mistake, and neither is an
    implementation that cannot do something.

    Re-entrant: a sweep that runs again installs the same module objects, which
    is not two adapters for one kind. A *different* adapter for a kind already
    installed is still refused by `register`.
    """
    if spec is None:
        spec = port_spec()
    failed = _discovery_failed.get(spec.package)
    if failed is not None:
        raise failed
    registry = installed(spec)
    if spec.package in _discovered:
        return dict(registry)
    directory = spec.directory
    if not os.path.isdir(directory):
        # ⚠️ Not a fault **of the contract**. A declared port whose directory is
        # not there yet has every kind unbuilt, which is the state § 3 already
        # holds apart from a project that configured none -- and the report below
        # says which. ⛔ That is a statement about this function and not about
        # whether the toolkit may ship such a port: `_port_suite.py` and the
        # adapter-suite runner each hold every declared port to having an
        # implementation installed, because a port on this surface with nothing
        # behind it is a hole in the toolkit rather than a configuration. The two
        # readings are not in tension -- one is what a role is handed at run time,
        # the other is what a gate requires of this repository.
        _discovered.add(spec.package)
        return dict(registry)
    import importlib

    # ⛔ Appended, not prepended, and the package's parent rather than the
    # package: a sweep pointed at a temporary directory used to leave the shared
    # temp root ahead of the standard library for the rest of the process.
    parent = os.path.dirname(directory)
    if parent not in sys.path:
        sys.path.append(parent)
    for entry in sorted(os.listdir(directory)):
        if not entry.endswith(".py") or entry.startswith("_"):
            continue
        try:
            module = importlib.import_module(f"{spec.package}.{entry[:-3]}")
            stated_kind: object = getattr(module, "KIND")
            adapter: object = getattr(module, "ADAPTER")
            if not isinstance(stated_kind, str) or not isinstance(adapter, Adapter):
                raise TypeError("`KIND` is not a string or `ADAPTER` is not an `Adapter`")
            kind = stated_kind
        except ConfigError:
            raise
        except Exception as error:
            # The import itself, or a module that states neither name. Both come
            # back keyed on the module, because a raw traceback out of here is
            # the thing this file refuses to hand a role.
            refusal = ConfigError(
                f"{spec.prefix}.implementations.{entry}",
                f"is in the `{spec.package}` package and could not be installed "
                f"({type(error).__name__}: {error}). An implementation states a "
                "`KIND` and an `ADAPTER` and imports cleanly; a module that is "
                "present and broken is a built implementation nothing can "
                "address, which is this toolkit's own mistake and never an "
                "implementation that cannot do something.",
            )
            _discovery_failed[spec.package] = refusal
            raise refusal from None
        if registry.get(kind) is not adapter:
            register(spec, kind, adapter)
    _discovered.add(spec.package)
    return dict(registry)


# Why an item in a set carries no status word, where an implementation knows it.
UNPLACED = "unplaced"

# The coarse states that say the host holds an item closed, whatever the casing:
# a code host's own word, and the status category one tracker answers its state
# as. ⛔ An archived card is not among them -- archived is put away, not landed.
CLOSED_STATES = ("closed", "done")

# The reasons a host gives for an item closed without its work, whatever the
# casing and under either spelling of the key an answer uses. ⛔ An item closed
# for one of these landed nothing: it owes no deploy, and what waited on it was
# never produced.
DROPPED_REASONS = ("not_planned", "duplicate")
CLOSE_REASON_KEYS = ("state_reason", "stateReason")

# What a set's own reading says about its edges, by the keys an implementation
# answers with: items it holds that the board does not, and what it cannot hold.
EDGES = ("off_board", "outside")


def _mapping(value: object) -> dict[str, object] | None:
    """`value` where it is a mapping, else `None` -- an answer read past the adapter."""
    if isinstance(value, dict):
        mapping: dict[str, object] = value
        return mapping
    return None


def _members(value: object) -> list[object] | None:
    """`value` where it is a list, else `None` -- an answer read past the adapter."""
    if isinstance(value, list):
        members: list[object] = value
        return members
    return None


def _record(value: object) -> dict[str, object]:
    """`value` where it is a mapping; an answer of any other shape is a TypeError."""
    mapping = _mapping(value)
    if mapping is None:
        raise TypeError(f"expected a mapping, got {type(value).__name__}")
    return mapping


def _listed(value: object) -> list[object]:
    """The members of a list or tuple, as a new list; any other shape is a TypeError."""
    if isinstance(value, (list, tuple)):
        members: list[object] = list(value)
        return members
    raise TypeError(f"expected a list, got {type(value).__name__}")


def _text(value: object) -> str:
    """`value` where it is text; an answer of any other shape is a TypeError."""
    if isinstance(value, str):
        return value
    raise TypeError(f"expected text, got {type(value).__name__}")


def _word(value: object) -> str | None:
    """`value` where it is text, else `None` -- a configured name read as one."""
    return value if isinstance(value, str) else None


def _edges(outcome: "Outcome") -> dict[str, object]:
    """What a read set says lies on its edge, and nothing where it says nothing.

    ⛔ Carried into the report beside the set: the report drops the rest of the
    result, and an omission an implementation named would be dropped with it.
    """
    result = _mapping(outcome.result if outcome.performed else None)
    if result is None:
        return {}
    return {key: result[key] for key in EDGES if key in result}


def set_report(
    name: str, read_grouping: "Outcome | None", held: list[object], answer: object
) -> dict[str, object]:
    """What a publishing ask prints: the set, its edges, and the bar's answer.

    ⛔ The set is reported by **identity** and never whole, for `_item_name`'s
    reason: a release's own batch read through here would otherwise put every
    item's body into the window the reply is written in. ⚠️ What a role needs
    off this is which items the grouping holds and where each one stands, both of
    which the compact form carries.
    """
    return {
        "port": name,
        "grouping": (
            {
                key: value
                for key, value in invocation_report(
                    name, GROUPING_ITEMS, read_grouping
                ).items()
                if key != "result"
            }
            if read_grouping is not None
            else None
        ),
        "set": [_item_name(item) for item in held],
        **(_edges(read_grouping) if read_grouping is not None else {}),
        "short_of": answer,
    }


def _set_from(outcome: "Outcome") -> list[object]:
    """The items an answered `grouping_items` carried, or an empty set.

    ⛔ **Empty where the operation did not perform, and the caller is told
    separately.** An unread grouping and a grouping holding nothing are the same
    list, so nothing here folds them together: the outcome itself carries which
    it was, and the exit status is taken off that rather than off the length.

    ⚠️ Both shapes an implementation may answer with: the list itself, or a
    mapping carrying it under `items` beside the grouping's own value. The second
    is what every implementation here returns, the value being a fact the role
    reports; a bare list is accepted so that an implementation answering the
    narrower thing is not refused for it.
    """
    if not outcome.performed:
        return []
    result = outcome.result
    mapping = _mapping(result)
    if mapping is not None:
        items = _members(mapping.get("items"))
        return list(items) if items is not None else []
    members = _members(result)
    return list(members) if members is not None else []


# The fields an implementation answers an item's identifier under, in the order they are read: a
# short number, a key, or an opaque id (§ 3). ⛔ One list for `_item_name` and `identity_of` both,
# so the name a report gives an item and the identifier a role keys it by cannot disagree.
IDENTIFIER_FIELDS = ("number", "key", "id")


def _item_name(item: object) -> dict[str, object]:
    """What identifies one item in a report, and nothing else about it.

    ⛔ **Compact by rule and not for tidiness.** § 33's precondition has to name
    **every** item holding a release, and a report that carried each item whole
    would put a backlog's worth of bodies into the window the deploy's reply is
    written in -- which is § 22's hazard arriving through a report rather than
    through a command. What a person acts on is the identifier, the title and
    where the item stands.

    ⚠️ **Every identifier shape the implementations answer with**, because the
    operation returns the host's own field names (§ 3): a short number, a key, or
    an opaque id. A reader that took one of them would name no item on two of
    the trackers, and an unnamed item in a refusal is the first one somebody
    cannot go and look at.
    """
    mapping = _mapping(item)
    if mapping is None:
        return {"item": item}
    named: dict[str, object] = {}
    for key in (*IDENTIFIER_FIELDS, "unread"):
        if mapping.get(key) not in (None, ""):
            named["item"] = mapping[key]
            break
    else:
        named["item"] = None
    for key in ("title", "name", "url"):
        text = mapping.get(key)
        if isinstance(text, str) and text.strip():
            named[key] = text
    if mapping.get(UNPLACED):
        named[UNPLACED] = mapping[UNPLACED]
    return named


def identity_of(item: object) -> object:
    """The identifier one item of an answer carries, in the shape the host gave it, or `None`.

    ⛔ **Every identifier shape, for `_item_name`'s reason**: an implementation answers with the
    host's own field names, so a caller that read `number` alone finds no item on a tracker that
    answers with keys -- and an item whose blockers it then cannot name reads as having none.
    """
    mapping = _mapping(item)
    if mapping is None:
        return None
    for key in IDENTIFIER_FIELDS:
        if mapping.get(key) not in (None, ""):
            return mapping[key]
    return None


def _item_word(item: object) -> str | None:
    """The status word an item carries, or `None` where it carries none readable.

    ⛔ **`status` before `state`, and both, because an implementation answers
    with the host's own field names** (§ 3): where a tracker has a status field
    of its own that is the word `statuses` maps, and where it has none the coarse
    state *is* that word. A reader that took one of them would place every item
    on one tracker and none on the other.

    ⛔ **`None` rather than a guess**, which is what makes § 33's precondition
    able to report an item it could not place: an item answering no readable word
    is unanswered, and a release held by one of those reads exactly like a
    release held by nothing unless the two are kept apart.
    """
    mapping = _mapping(item)
    if mapping is None:
        return item if isinstance(item, str) and item.strip() else None
    # ⛔ An implementation that says an item has no status word to read is believed
    # before the coarse state is: a column named as that state is would otherwise
    # place an item no column holds.
    if mapping.get(UNPLACED):
        return None
    for key in ("status", "state"):
        word = mapping.get(key)
        if isinstance(word, str) and word.strip():
            return word
    return None


def _named_words(value: object) -> list[str]:
    """The names a label list or a type carries, in either shape an answer uses.

    ⚠️ **Both shapes, because the operation returns the host's own field
    names** (§ 3): one tracker answers a label as its bare word and another as
    a record carrying `name`, and a type the same way.
    """
    listed = _members(value)
    members = listed if listed is not None else [value]
    words: list[str] = []
    for member in members:
        record = _mapping(member)
        word = record.get("name") if record is not None else member
        if isinstance(word, str) and word.strip():
            words.append(word)
    return words


# What `left_out_by` answers for an item whose type `excludes` asks about and no
# answer carried: neither left out nor kept, but unplaced.
TYPE_UNREAD = "its type, which this target's `excludes` names types by, was not read"


def left_out_by(
    item: object,
    excludes: config.Block | None,
    *,
    type_carrier: str = "native",
    type_prefix: str = "",
) -> str | None:
    """What leaves one item out of a target's publishing set, or None (§ 33).

    ⛔ **A stated label or type, matched exactly, and never a title.** A title is
    prose and changes, so a pattern over it would leave an item out on a rename
    nobody read as a release decision.

    ⛔ **A type is read where § 4.1 carries it**: the item's own type under
    `native`, and the label `type_prefix` + the type under `label`. ⚠️ Under
    `native` an answer may carry no type at all -- a list answer often reads
    only what a search returns -- and that item is `TYPE_UNREAD` rather than
    kept: kept, it would be held against the bar and advanced by a deploy the
    target said leaves it out.
    """
    mapping = _mapping(item)
    if not excludes or mapping is None:
        return None
    carried = set(_named_words(mapping.get("labels")))
    for label in config.as_list(excludes.get("labels") or []):
        if label in carried:
            return f"the label `{label}`"
    kinds = config.as_list(excludes.get("types") or [])
    if not kinds:
        return None
    if type_carrier == "label":
        for kind in kinds:
            if f"{type_prefix}{kind}" in carried:
                return f"the type `{kind}`"
        return None
    if "type" not in mapping:
        return TYPE_UNREAD
    typed = set(_named_words(mapping.get("type")))
    for kind in kinds:
        if kind in typed:
            return f"the type `{kind}`"
    return None


def type_of(item: object, *, type_carrier: str = "native", type_prefix: str = "") -> str | None:
    """The one type an item carries where § 4.1 carries it, or `None` where none is read.

    ⛔ **Read the way `left_out_by` reads a type**: the item's own type under `native`, the
    label `type_prefix` + the type under `label`. ⚠️ `None` is *unread*, never a type: an
    item answering two types is unread too, there being no one workflow to pick.
    """
    mapping = _mapping(item)
    if mapping is None:
        return None
    if type_carrier == "label":
        typed = [
            label[len(type_prefix):]
            for label in _named_words(mapping.get("labels"))
            if type_prefix and label.startswith(type_prefix)
        ]
    else:
        typed = _named_words(mapping.get("type"))
    return typed[0] if len(typed) == 1 else None


def _item_label(item: object) -> str:
    """One item named for a sentence: its identifier where an answer carries one."""
    named = identity_of(item) if _mapping(item) is not None else item
    return f"`{named}`" if named not in (None, "") else "handed over"


class TypeUnread(Exception):
    """A workflow per type is stated and the item's type could not be read (§ 4.2)."""


class Outcome:
    """What the port did about one operation, or did not do and why.

    Returned for every outcome that is not the toolkit's own mistake: performed,
    fallen back, refused by a status's writer, or **failed at the host**. A role
    reads `performed` and, where that is false, says `detail` out loud -- which
    is how an absence reaches a person as a stated decision rather than as a
    traceback.

    ⛔ `failed` is read apart from the other three. A fallback says *this tracker
    cannot do that, here is what happens instead*; `failed` says *it can, and the
    call did not go through*. A role that retried the fallback on a failure would
    be acting on a decision nobody made, so the two never share a branch.

    ⚠️ **`refused` carries one more case than a writer's.** § 32 refuses a step
    backwards the project rules no reverse edge for, and that refusal has no
    writer to name -- so `refused` with `writer` unset is a real state rather
    than a half-filled one.

    ⛔ **`to_role` and `trigger` are data and not prose.** A batch report naming
    the items that stepped back has to read them off the outcome; parsing them
    out of `detail` would make a sentence somebody may reword into an interface.
    """

    def __init__(
        self,
        operation: str,
        *,
        performed: bool,
        detail: str,
        result: object = None,
        refused: bool = False,
        writer: str | None = None,
        failed: bool = False,
        to_role: str | None = None,
        trigger: str | None = None,
        grouping: str | None = None,
        throttled: bool = False,
        wait: int | None = None,
    ):
        self.operation = operation
        self.performed = performed
        self.detail = detail
        self.result = result
        self.refused = refused
        self.writer = writer
        self.failed = failed
        self.to_role = to_role
        self.trigger = trigger
        # ⛔ § 33's third fact of the same kind: which grouping a close or its
        # refusal was about. A field for `to_role`'s reason -- a deploy's report
        # names the grouping it left open beside the items it did not move, and
        # reading it out of `detail` would make a sentence into an interface.
        self.grouping = grouping
        # ⛔ A failure the host answered with a rate limit, and the seconds its own
        # answer names before the call is made again. Fields for `to_role`'s reason:
        # the wait is what a caller acts on, and reading it out of `detail` would
        # make a sentence into an interface.
        self.throttled = throttled
        self.wait = wait
        # ⛔ § 4.2's close of an item answered with no change: `None` where no
        # close was asked, else whether `close_item` closed it. A field for
        # `to_role`'s reason -- the finishing role reports an item left open.
        self.closed: bool | None = None

    def __bool__(self) -> bool:
        return self.performed

    def __str__(self) -> str:
        return f"{self.operation}: {self.detail}"


class Port:
    """One of the surface's ports, over one project's configuration.

    ⛔ Which port is a `PortSpec` read off the surface and never a branch here:
    the contract is one machine, and § 26 makes the section, the kind's key and
    the implementation directory its parameters.
    """

    def __init__(
        self,
        configuration: config.Config,
        spec: PortSpec | None = None,
        *,
        adapter: Adapter | None = None,
        stated: dict[str, str] | None = None,
        installed: dict[str, Adapter] | None = None,
    ):
        self.config = configuration
        self.spec = spec if spec is not None else port_spec()
        self.stated = stated if stated is not None else self.spec.operations()
        # An adapter handed in directly -- by a role under test, or by a project
        # carrying its own -- is held to the surface exactly as a registered one
        # is. Skipping that here would leave `register` the only guarded route.
        if adapter is not None:
            adapter.hold_to(self.stated, self.spec.prefix)
        self._given = adapter
        # ⛔ The registry this port resolves against, defaulting to the installed
        # one. A seam rather than a convenience: § 3 requires *configured kind
        # with no implementation* to read apart from *no store configured*
        # permanently, and that property was only provable while some real kind
        # happened to be unbuilt -- so it would have stopped being testable
        # exactly when the toolkit was finished. `installed={}` states the
        # condition directly.
        self._installed = installed
        # Whether `held_to_workflows` has read the tracker's per-type vocabulary (§ 4.2).
        self._workflows_held = False

    @property
    def name(self) -> str:
        """The configuration key carrying this port's kind, which is its name."""
        return self.spec.name

    @property
    def kind(self) -> str | None:
        return _word(self.config.get(self.name))

    @property
    def configured(self) -> bool:
        """Whether this port addresses anything at all.

        ⛔ An unstated kind counts as unconfigured and never as a kind named
        `None`: § 26 defaults its own kind and § 3 marks its own required, so a
        port reaching here with neither is a surface this contract cannot resolve
        rather than a store to go looking for.
        """
        return self.kind not in (None, NONE)

    @property
    def adapter(self) -> Adapter | None:
        """The implementation answering here, or `None` where none is installed.

        A kind of `none` gets the adapter that implements nothing -- a stated
        decision. A configured kind with nothing registered gets `None`, which is
        an adapter that has not been built yet. Both leave every operation
        unavailable and they are **not** the same fact, so they are reported
        apart (§ 3).

        Discovery happens here, on the first ask, and only where a store is
        actually configured: a project that configured none has no reason to
        import an implementation, and an adapter handed in directly is the caller
        saying which one answers.
        """
        if self._given is not None:
            return self._given
        kind = self.kind
        if not self.configured or kind is None:
            return UNCONFIGURED
        if self._installed is not None:
            return self._installed.get(kind)
        return load_adapters(self.spec).get(kind)

    # -- the capability query. Never assumed, never read from a configuration.

    def implements(self, operation: str) -> bool:
        self._stated(operation)
        adapter = self.adapter
        return adapter is not None and adapter.implements(operation)

    def fallback(self, operation: str) -> str:
        return self._stated(operation)

    def _stated(self, operation: str) -> str:
        try:
            return self.stated[operation]
        except KeyError:
            raise ConfigError(
                f"{self.spec.prefix}.operations.{operation}",
                "is not an operation the surface states for this port. The list "
                f"is closed and holds: {', '.join(sorted(self.stated))}.",
            ) from None

    def from_command_line(self, operation: str, values: list[str]) -> list[object]:
        """The `--argument` values, each read as the parameter it lands on takes.

        A command line carries text alone, so a parameter that takes a list is
        written there as a JSON array of strings and decoded here; every other
        value goes on exactly as written. ⛔ **A value for a list that is not such
        an array is refused by name**, rather than wrapped or split: either
        reading would be a guess at what the caller meant.

        Where the capability is absent there is nothing to read the parameters
        off, so the values go on as written and `invoke` answers the fallback.
        """
        adapter = self.adapter
        if adapter is None or not adapter.implements(operation):
            return list(values)
        performs = adapter.operations[operation]
        if not callable(performs):
            raise TypeError(f"{performs!r} is not a callable object")
        positional = [
            parameter
            for parameter in inspect.signature(performs).parameters.values()
            if parameter.kind
            in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
        ]
        read: list[object] = []
        for index, value in enumerate(values):
            if index >= len(positional) or not _takes_a_list(positional[index]):
                read.append(value)
                continue
            name = positional[index].name
            try:
                decoded: object = json.loads(value)
            except ValueError:
                decoded = None
            entries = _members(decoded)
            if not (
                entries is not None
                and all(isinstance(entry, str) for entry in entries)
            ):
                raise ConfigError(
                    f"{self.spec.prefix}.operations.{operation}",
                    f"takes a list as `{name}` (argument {index + 1}), and "
                    f"{value!r} is not a JSON array of strings. From the command "
                    "line a list is written as one, e.g. "
                    "`--argument '[\"a\", \"b\"]'`; text is never split into one.",
                )
            read.append(entries)
        return read

    def invoke(self, operation: str, *args: object, **kwargs: object) -> Outcome:
        """Perform an operation, or come back with the fallback stated for it.

        Three answers, never a traceback: the fallback where the capability is
        absent, the result where it is present, and a `failed` outcome naming the
        host's own words where the call did not go through.

        ⛔ **A fourth is the arguments not fitting the operation**, which was a
        traceback until a § 33 plant surfaced it: the invocation passes whatever
        it was handed, so an operation asked for with too few of them reached the
        implementation and raised out of here — past the contract this docstring
        states. ⚠️ **Raised as a `ConfigError` and not answered as an outcome**:
        it is the *caller* that is wrong rather than the tracker, so there is no
        fallback to give and nothing about the item to report.
        """
        fallback = self._stated(operation)
        adapter = self.adapter
        if adapter is None or not adapter.implements(operation):
            return Outcome(operation, performed=False, detail=fallback)
        performs = adapter.operations[operation]
        private = (private_refusal(operation, args, self.config.skills_root, kwargs.get("type"))
                   if operation in TEXT_WRITES else "")
        if private:
            return Outcome(operation, performed=False, refused=True, detail=private)
        try:
            if not callable(performs):
                raise TypeError(f"{performs!r} is not a callable object")
            bound = inspect.signature(performs).bind(*args, **kwargs)
        except TypeError as error:
            raise ConfigError(
                f"{self.spec.prefix}.operations.{operation}",
                f"was asked for with arguments it does not take: {error}. The "
                "invocation passes every value as written, so what each operation "
                "takes and in what order is the contract's -- read the port's own "
                "report rather than guessing at the list.",
            ) from None
        # ⛔ Text where the operation takes a list is refused by name, never
        # handed on: an implementation iterating it writes one value per
        # character, which is how `role` reached the host as `r`, `o`, `l`, `e`.
        arguments: dict[str, object] = bound.arguments
        for name, value in arguments.items():
            if isinstance(value, str) and _takes_a_list(
                bound.signature.parameters[name]
            ):
                raise ConfigError(
                    f"{self.spec.prefix}.operations.{operation}",
                    f"takes a list as `{name}` and was handed the text {value!r}. "
                    "Text is never read as a list, since iterating it would hand "
                    "the tracker one value per character; from the command line a "
                    f"list is written as a JSON array, `--argument "
                    f"'[\"{value}\"]'`.",
                )
        # ⛔ The configuration goes to the implementation here, every time, and
        # the implementation keeps none of its own. An adapter that resolved the
        # project itself would read it from the working directory -- which § 2
        # forbids for exactly this reason -- and a `Port` built over one project
        # would then address whichever project the process happened to stand in.
        adapter.bind(self.config)
        if not callable(performs):
            raise TypeError(f"{performs!r} is not a callable object")
        try:
            result: object = performs(*args, **kwargs)
        except AbsentForShape as error:
            return Outcome(
                operation,
                performed=False,
                detail=f"{fallback} The `{self.kind}` implementation has nothing "
                f"to perform `{operation}` on in this configuration: {error}",
            )
        except ChangedSince as error:
            return Outcome(
                operation,
                performed=False,
                refused=True,
                detail=f"Refused, and nothing was written: {error}",
            )
        except HostThrottled as error:
            # ⛔ Before its parent, and never reported as the host not answering:
            # the host answered with a refusal that lifts after a wait, and a role
            # told *did not answer* calls again at once.
            return Outcome(
                operation,
                performed=False,
                failed=True,
                throttled=True,
                wait=error.wait,
                detail=f"The `{self.kind}` host refused `{operation}` for a rate limit, so "
                f"it did not happen: {error}. The call is made again after {error.wait} s and "
                "not before: the refusal's own `retry-after` or reset where it states one, "
                "GitHub's floor of 60 s where it does not.",
            )
        except HostUnavailable as error:
            return Outcome(
                operation,
                performed=False,
                failed=True,
                detail=f"The `{self.kind}` host did not answer, so `{operation}` "
                f"did not happen: {error}. This is the capability working and "
                "the call failing, which is not the absence below it -- the "
                "stated fallback answers a tracker that cannot, not one that "
                "did not.",
            )
        return Outcome(
            operation,
            performed=True,
            detail=f"performed by the `{self.kind}` implementation of the port.",
            result=result,
        )

    # -- a criterion answered only after the merge, on a deploy target (§ 41)

    def status_writer(self, role: str, item: object = None) -> str | None:
        """Who writes `role`'s status for an item whose change landed, or `None` where none does.

        The status's one `writer`, or under `writers` the `rest` class's (§ 4.2): the class an
        item carrying a change falls in where no `paths` class names it, which is the item a held
        criterion is on. Handed the item, the status is its own type's; raises `TypeUnread`
        where a workflow per type is stated and the item's type is unread.
        """
        status = self._mapped_status(role, item)
        if status is None:
            return None
        writer = status.get("writer")
        if isinstance(writer, str):
            return writer
        for entry in config.as_blocks(status.get("writers")):
            if entry.get("rest") is True:
                named = entry.get("writer")
                return named if isinstance(named, str) else None
        return None

    def state_is_the_record(self) -> bool:
        """Whether open and closed are this tracker's only record of where an item stands."""
        return self.adapter is not None and self.adapter.state_only

    def held_unread(self, item: object, failing: bool = False) -> tuple[list[str] | None, str]:
        """The criteria held on the item and not yet read passing, or `None` where unread.

        `failing` narrows them to the ones whose last reading failed.

        ⛔ An empty list where the tracker cannot read comments: nothing can be held on one, since
        `held.py hold` refuses to write a hold no role could read back. A tracker that can and did
        not answer is `None`, never an empty list.
        """
        if self.adapter is None or not self.adapter.implements("read_comments"):
            return [], ""
        outcome = self.invoke("read_comments", item)
        if not outcome.performed:
            return None, outcome.detail
        listed = _members((_mapping(outcome.result) or {}).get("comments"))
        identity: str | None = None
        if self.adapter.implements("read_identity"):
            who = self.invoke("read_identity")
            login = (_mapping(who.result) or {}).get("login") if who.performed else None
            identity = login if isinstance(login, str) and login else None
        record = _held_lines.parse(listed or [], identity)
        if failing and identity is None and _held_lines.any_reading(listed or []):
            return None, "the identity a reading counts from could not be read"
        read = {one["id"] for one in record["readings"]}
        return [f"{one['id']} ({one['criterion']})" for one in record["unread"]
                if not failing or one["id"] in read], ""

    def closing_reference(self, item: object) -> Outcome:
        """The item's closing reference, or why it is withheld (§ 41).

        ⛔ Asked apart from `link_for_close`, which only composes: a caller learning the
        reference's form asks that operation of an item that does not exist.
        """
        withheld = self._closing_withheld(item)
        return withheld if withheld is not None else self.invoke(LINK_FOR_CLOSE, item)

    def _closing_withheld(self, item: object) -> Outcome | None:
        """The withheld closing reference, where open/closed is the record and a hold is unread."""
        if not self.state_is_the_record():
            return None
        unread, why = self.held_unread(item)
        if unread is None:
            return Outcome(
                LINK_FOR_CLOSE, performed=False, failed=True,
                detail=f"Whether a criterion answered only after the merge is held on item "
                f"{item} could not be read ({why}), so no closing reference is given until it is "
                "(§ 41 → A criterion only a deploy target can answer).",
            )
        if not unread:
            return None
        return Outcome(
            LINK_FOR_CLOSE, performed=False, refused=True,
            detail=f"Withheld: item {item} holds {', '.join(unread)}, which only a deploy target "
            "answers, and open/closed is this tracker's only record. The body "
            "carries no closing reference, and the reading of the last one closes the item (§ 41 → A criterion only "
            "a deploy target can answer).",
        )

    def _terminal_held(self, role: str, args: tuple[object, ...]) -> Outcome | None:
        """The refusal of the last status while a held criterion is unread, to every writer, and of
        the accepted one while a held criterion's last reading failed."""
        if role not in (TERMINAL_ROLE, ACCEPTED_ROLE) or not args:
            return None
        accepting = role == ACCEPTED_ROLE
        unread, why = self.held_unread(args[0], failing=accepting)
        if unread == []:
            return None
        if accepting:
            return Outcome(
                "set_state", performed=False, refused=True, to_role=role,
                detail=(f"Refused: whether a criterion of item {args[0]} was read failing could "
                        f"not be read ({why}), so it is not accepted."
                        if unread is None else
                        f"Refused: item {args[0]} holds {', '.join(unread)}, last read failing on "
                        "a deploy target, so it is not accepted until a reading there passes.")
                + " (§ 41 → A criterion only a deploy target can answer)",
            )
        return Outcome(
            "set_state", performed=False, refused=True, to_role=role,
            detail=(f"Refused: whether item {args[0]} holds a criterion answered only after "
                    f"the merge could not be read ({why}), so it is not moved to its last status."
                    if unread is None else
                    f"Refused: item {args[0]} holds {', '.join(unread)}, which only a deploy "
                    "target answers and nothing has read passing, so no writer "
                    "moves it to its last status.")
            + " (§ 41 → A criterion only a deploy target can answer)",
        )

    # -- the one operation the surface guards with more than a capability

    def _typing(self) -> config.Block:
        return config.as_block(
            config.as_block(self.config.get("work_item") or {}).get("type") or {}
        )

    def _by_type(self) -> config.Block:
        """`work_item.type.statuses_by_type`, or an empty block where none is stated."""
        return config.as_block(self._typing().get(config.STATUSES_BY_TYPE) or {})

    def differs_by_type(self) -> bool:
        """Whether this project states a workflow per item type (§ 4.2)."""
        return bool(self._by_type())

    def held_to_workflows(self) -> None:
        """Refuse a type's status its tracker's workflow for that type cannot hold (§ 4.2).

        ⛔ **Read once per port, off the implementation's own per-type vocabulary** -- the
        `statuses_by_type` one `read_vocabulary` publishes where its tracker states one -- and
        raised as the reader's refusal, naming the entry. ⚠️ A tracker publishing no such
        vocabulary, or a read that did not go through, refuses nothing here: whether the word
        can be held is then the implementation's answer at the move, never assumed either way.
        """
        if self._workflows_held:
            return
        self._workflows_held = True
        by_type = self._by_type()
        if not by_type or not self.implements("read_vocabulary"):
            return
        outcome = self.invoke("read_vocabulary")
        reading = config.as_block(
            config.as_block(config.as_value(outcome.result or {})).get(config.STATUSES_BY_TYPE)
            or {}
        ) if outcome.performed else {}
        if reading.get("answer") != VOCABULARY_READ:
            return
        workflows = config.as_block(reading.get("values") or {})
        for kind, listed in by_type.items():
            held = workflows.get(kind)
            for index, status in enumerate(config.as_blocks(listed)):
                name = status.get("name")
                if not isinstance(held, list) or name not in held:
                    raise ConfigError(
                        f"work_item.type.{config.STATUSES_BY_TYPE}.{kind}[{index}].name",
                        f"is {name!r}, which this tracker's workflow for `{kind}` does not hold"
                        + (f" (it holds {', '.join(str(one) for one in held)})"
                           if isinstance(held, list) else ", the tracker stating no such type")
                        + " (§ 4.2).",
                    )

    def item_type(self, item: object) -> str | None:
        """The type one item carries, read off the answer handed or off `read_item` (§ 4.1).

        `None` is unread: no answer carries a type, `read_item` is absent or did not go through.
        """
        typing = self._typing()
        carrier = config.as_text(typing.get("carrier")) or "native"
        prefix = config.as_text(typing.get("label_prefix")) or ""
        if _mapping(item) is not None:
            return type_of(item, type_carrier=carrier, type_prefix=prefix)
        if item is None or not self.implements("read_item"):
            return None
        outcome = self.invoke("read_item", item)
        if not outcome.performed:
            return None
        return type_of(outcome.result, type_carrier=carrier, type_prefix=prefix)

    def _statuses_for(self, item: object = None) -> list[config.Value]:
        """The list of statuses that governs one item: its type's own, else `statuses` (§ 4.2).

        ⛔ **The one place the per-type statement is read**, beside `_mapped_status`, so every
        reader of the mapping -- a move, a placement, a ladder -- is held to the same list.
        ⛔ **Where a workflow per type is stated and the item's type is unread, this raises
        `TypeUnread`** rather than answering with `statuses`: the project-wide list may be the
        wrong workflow for the item, and a move made against it would write a word its type's
        workflow does not hold. `item=None` is a caller asking about the project-wide list.
        """
        by_type = self._by_type()
        if item is None or not by_type:
            return config.as_list(self.config.get("statuses") or [])
        kind = self.item_type(item)
        if kind is None:
            raise TypeUnread(
                f"this project states a workflow per item type "
                f"(`work_item.type.{config.STATUSES_BY_TYPE}`), and the type of item "
                f"{_item_label(item)} could not be read, so which list governs it is unknown "
                "(§ 4.2)"
            )
        listed = by_type.get(kind)
        if not isinstance(listed, list):
            return config.as_list(self.config.get("statuses") or [])
        # ⚠️ Only a type with a workflow of its own reads the tracker's: a type keeping
        # `statuses` asks the tracker nothing it did not ask before the key existed.
        self.held_to_workflows()
        return config.as_list(listed)

    def _moved_item(self, args: Sequence[object]) -> object:
        """The item a move is asked about, refused where a workflow per type needs one (§ 4.2).

        ⛔ **A move asked with no item under a workflow per type is a refusal**, never a move
        read on `statuses`: `item=None` is the project-wide list, which may be the wrong
        workflow for the item the implementation is then handed.
        """
        if args:
            return args[0]
        if self._by_type():
            raise TypeUnread(
                "this project states a workflow per item type "
                f"(`work_item.type.{config.STATUSES_BY_TYPE}`), and the move names no item "
                "to read a type off, so which list governs it is unknown (§ 4.2)"
            )
        return None

    def _mapped_status(self, role: str | None, item: object = None) -> config.Block | None:
        """The one status this project maps to a role, or `None` where it maps none.

        ⛔ **One reader of `statuses`, shared by both directions.** § 4.2 puts the
        role-to-word mapping in the port and nowhere else, and a reverse move
        resolving it a second time would be exactly the second reader that
        section forbids -- allowed to disagree with this one about which word a
        role answers to.

        What is refused with the key named, the way the reader refuses a
        configuration the surface does not allow, is a role mapped to two status
        words (§ 4.2 states the mapping is at most one).
        """
        statuses = [
            status
            for status in config.as_blocks(self._statuses_for(item))
            if status.get("role") == role
        ]
        if not statuses:
            return None
        if len(statuses) > 1:
            # Taking the first would be the plausible-thing-first failure the
            # surface keeps naming: the procedure asks for a role, and a role
            # answered by two status words has no answer. § 4.2 states the
            # mapping is at most one, and this is where that is read.
            words = ", ".join(f"`{status.get('name')}`" for status in statuses)
            raise ConfigError(
                "statuses",
                f"maps the `{role}` role to more than one status ({words}). § 4.2 "
                "maps a role to at most one status, because the procedure asks to "
                "advance to a role and two status words leave the move undefined.",
            )
        return statuses[0]

    def _refused_by_writer(
        self,
        writer: str | None,
        move: str,
        asked_as: str = ASKED_AS,
        operation: str = WROTE_A_STATUS,
        *,
        to_role: str | None = None,
        trigger: str | None = None,
        grouping: str | None = None,
        approval: str | None = None,
    ) -> Outcome | None:
        """§ 4.2's writer guard, in one statement for both directions.

        ⛔ **Shared rather than written once per direction**, because § 32 states
        a reverse edge's writer is checked *exactly* as the forward one is: two
        copies of this refusal are two copies allowed to drift, and the `never`
        arm is the one that must not -- it is the only writer with nobody to hand
        the move to, so a refusal that handed it to somebody would name a writer
        that does not exist.

        ⛔ **`asked_as` is the writer the caller is asking as, and it is carried
        rather than worked out here.** § 4.2 states the ask carries it: a port
        that derived who was asking would be answering a question about the
        session rather than about the procedure. ⚠️ **`never` stays refused
        whatever a caller asks as** -- it is the one writer that is not a party
        the move may be handed to, so a role claiming it would be claiming to be
        the absence of a writer.

        ⛔ **`operation` is which operation the refusal is reported against, and
        the third direction is why it is a parameter.** § 33's grouping close is
        a write to the grouping rather than to a status, so a refusal of it
        reported against the status operation would send a reader to the wrong
        half of the port -- and § 4.8 states that writer independently of the
        one § 4.2 states for the items, so the two refusals have to be
        distinguishable in a report that carries both.

        `None` where the caller may write; the refusal otherwise.
        """
        # ⛔ First, and before the configured writer is read at all: a caller
        # asking as a party this procedure is not has made a claim rather than a
        # request, and reading the configuration next would answer it.
        if asked_as not in ASKABLE_AS:
            return Outcome(
                operation,
                performed=False,
                refused=True,
                writer=writer,
                # ⚠️ No count of the askable set is written into this message,
                # which is the defect the review of this very commit found six of
                # elsewhere: the join below *is* the list, and a figure beside it
                # is a second statement free to disagree.
                detail=f"Refused: this ask is made as `{asked_as}`, which is not a "
                "writer a role in this procedure may ask as (§ 4.2). What it may "
                f"be made as is {' and '.join(f'`{word}`' for word in ASKABLE_AS)}"
                "; the rest of that set names parties this procedure is not, so "
                "naming one would be claiming to be somebody rather than asking.",
                to_role=to_role,
                trigger=trigger,
                grouping=grouping,
            )
        if writer == ORDERER and approval:
            # ⛔ The person's recorded go, handed over with the ask, makes a status the person
            # writes the procedure's to write this once (§ 4.2). Trusted as the asked-as writer
            # is: what is checked is that one was handed, and the record is the caller's.
            return None
        if writer == NEVER:
            return Outcome(
                operation,
                performed=False,
                refused=True,
                writer=writer,
                detail=f"Refused: {move} is "
                f"`writer: {NEVER}` here, so the procedure writes nothing at all "
                "and reports instead. There is no other writer to hand the move "
                "to -- the credential acts as a person's own account, and every "
                "write would read as that person speaking.",
                to_role=to_role,
                trigger=trigger,
                grouping=grouping,
            )
        if writer != asked_as:
            asker = (
                "the procedure" if asked_as == PROCEDURE else f"the `{asked_as}` role"
            )
            return Outcome(
                operation,
                performed=False,
                refused=True,
                writer=writer,
                detail=f"Refused: {move} is "
                f"written by `{writer}` here, not by {asker}. The move is "
                "reported for that writer to make rather than made.",
                to_role=to_role,
                trigger=trigger,
                grouping=grouping,
            )
        return None

    def _writer_for(
        self,
        status: config.Block,
        paths: Sequence[str],
        as_writer: str,
        role: str,
        empty: bool = False,
    ) -> tuple[str | None, Outcome | None]:
        """The one writer this item's move belongs to, or why there is not one (§ 4.2).

        ⛔ **The askable set is read first here as in the guard below**, so an ask
        made as a party this procedure is not is refused as a claim and never
        answered with which class the item is in.

        ⛔ **The writer is selected by the item's class and then held to the ask**,
        and never the other way round: matching the asker against the list would
        let any writer of the status move an item in another writer's class.
        """
        if config.STATUS_WRITERS not in status or as_writer not in ASKABLE_AS:
            return _word(status.get("writer")), None
        stated = config.writers_of(status)
        found = config.classed_writers(status, list(paths), empty=empty)
        if len(found) == 1:
            return _word(found[0]), None
        named = ", ".join(f"`{writer}`" for writer in stated)
        if empty:
            why = (
                "its change is stated empty and no entry states "
                f"`{config.CLASS_EMPTY}: true`, so nobody is named to move an item "
                "answered with no change"
            )
        elif not paths:
            why = "no changed path was handed over, so its class is unread"
        elif found:
            why = "its changed paths are in the class of each of " + ", ".join(
                f"`{writer}`" for writer in found
            )
        else:
            why = "no class covers every one of its changed paths: " + ", ".join(
                repr(path) for path in paths
            )
        return None, Outcome(
            "set_state",
            performed=False,
            refused=True,
            to_role=role,
            detail=f"Refused: the `{role}` status (`{status.get('name')}`) is written "
            f"by {named}, a class of item each (§ 4.2), and for this item {why}. "
            "The move is reported for a person rather than made.",
        )

    def status_named(self, role: str, item: object = None) -> str | None:
        """The status word this project maps to `role`, or `None` where it maps none.

        For a caller that has to *say* where a move put an item: the word is this
        layer's to resolve (§ 4.2), so a report naming it asks here rather than
        reading `statuses` a second time. Handed the item, the word is its type's;
        an item whose type is unread under a workflow per type answers `None`.
        """
        try:
            status = self._mapped_status(role, item)
        except TypeUnread:
            return None
        return None if status is None else _word(status.get("name"))

    def status_writers(self, role: str, item: object = None) -> list[str] | None:
        """Every writer the status `role` maps to for this item states, or `None` where none is.

        One for a status stating `writer`, each class's for one stating `writers` (§ 4.2).
        Raises `TypeUnread` as `status_writer` does.
        """
        status = self._mapped_status(role, item)
        if status is None:
            return None
        if config.STATUS_WRITERS in status:
            return [_word(writer) or "" for writer in config.writers_of(status)]
        return [_word(status.get("writer")) or ""]

    def deploy_moves(self, role: str, item: object) -> str | None:
        """Why a deploy does not move `item` to `role` on its own type's workflow, or None (§ 4.2).

        ⛔ **Read on the item's own list**: a type whose workflow maps no status at the role, or
        one no class of which the deploy writes, is not an item a deploy moves there. A status
        whose classes include the deploy's is answered by the deploy's own class reading (§ 33).
        """
        try:
            writers = self.status_writers(role, item)
            named = self.status_named(role, item)
        except TypeUnread as unread:
            return str(unread)
        if writers is None:
            return f"its type's workflow maps no `{role}` status"
        if DEPLOY not in writers:
            return (
                f"its type's `{role}` status (`{named}`) is written by "
                f"{' and '.join(f'`{writer}`' for writer in writers)}, not the deploy"
            )
        return None

    def after_merge(self, item: object, paths: Sequence[str] = ()) -> config.Block:
        """Whose move the item's terminal status is once its change has merged (§ 4.2).

        `move` is `person` where that status is written `orderer` -- the finishing role asks
        the person beside the merge ask and moves it on their recorded go -- `nobody` where it
        is written `never`, `procedure` where the procedure makes it, `another` where another
        writer reaches it, `none` where the item's list maps no terminal status, and `unread`
        where the item's type could not be read under a workflow per type, or a status several
        writers reach is not read to one by `paths`, what the item's change touched.
        """
        named: dict[str, object] = {"item": item, "role": TERMINAL_ROLE}
        try:
            status = self._mapped_status(TERMINAL_ROLE, item)
            named["type"] = self.item_type(item) if self._by_type() else None
        except TypeUnread as unread:
            return config.as_block(config.as_value({**named, "move": "unread", "detail": str(unread)}))
        if status is None:
            return config.as_block(config.as_value({**named, "move": "none", "status": None}))
        writers: list[object] = [status.get("writer")]
        if config.STATUS_WRITERS in status:
            # ⛔ Whose move a classed status is, is the item's class: read on the change's
            # paths as `advance_to` reads it, and unread without them (§ 4.2).
            writer, unclassed = self._writer_for(status, paths, PROCEDURE, TERMINAL_ROLE)
            if unclassed is not None:
                return config.as_block(config.as_value({
                    **named, "status": status.get("name"), "writers": config.writers_of(status),
                    "move": "unread", "detail": unclassed.detail,
                }))
            writers = [writer]
        move = (
            "person" if writers == [ORDERER] else "nobody" if writers == [NEVER]
            else "procedure" if writers == [PROCEDURE] else "another"
        )
        return config.as_block(config.as_value({
            **named, "status": status.get("name"), "writers": writers, "move": move,
        }))

    def class_writer(
        self, role: str, item: object = None, paths: Sequence[str] | None = None,
    ) -> tuple[str | None, str | None, bool]:
        """`(the writer, why it went unread, whether the status is classed)` at `role` (§ 4.2).

        The writer the item's own move to `role` belongs to, read as `advance_to` reads it: a
        status stating one `writer` answers it whatever the paths, and one stating `writers`
        answers the class the item's changed `paths` fall in. ⛔ **`paths` of `None` is a change
        nobody read**, so a classed status answers no writer with the reason, and the third
        element says a reader has to read the change for an answer. `(None, None, False)` is a
        list mapping no status at `role`, which is § 4.2's legitimate absence.
        """
        try:
            status = self._mapped_status(role, item)
        except TypeUnread as unread:
            return None, str(unread), False
        if status is None:
            return None, None, False
        if config.STATUS_WRITERS not in status:
            return _word(status.get("writer")), None, False
        if paths is None:
            return None, "the change that closed the item was not read, so its class is unread", True
        writer, unclassed = self._writer_for(status, paths, PROCEDURE, role)
        return writer, None if unclassed is None else unclassed.detail, True

    def role_held(self, item: object) -> tuple[str | None, str | None, str | None]:
        """`(the role the item stands in, its status word, why neither was read)`.

        Read from the tracker at the moment of asking, for a caller about to move
        the item on the strength of where it stands (§ 32: a role is read where it
        is acted on). ⛔ **An item that could not be placed is unread, never
        `initial`**: `read_item` absent, a read that did not go through, a word no
        status here maps and a project mapping no status at all each come back with
        the third element saying which.
        """
        if not self.implements("read_item"):
            return None, None, f"`read_item` is unavailable here, so {self.fallback('read_item')}"
        outcome = self.invoke("read_item", item)
        if not outcome.performed:
            return None, None, outcome.detail
        try:
            ladder = self.roles(outcome.result)
        except TypeUnread as unread:
            return None, _item_word(outcome.result), str(unread)
        if not ladder:
            return None, None, "no status here maps a role, so no item can be placed"
        placed = self._short_of(ladder[0], [outcome.result], None)["placed"]
        if not isinstance(placed, list) or len(placed) != 1 or not isinstance(placed[0], dict):
            word = _item_word(outcome.result)
            return None, word, f"the item answered the status word {word!r}, which no status here maps"
        return _word(placed[0].get("role")), _word(placed[0].get("status")), None

    def advance_to(
        self,
        role: str,
        *args: object,
        as_writer: str = ASKED_AS,
        paths: Sequence[str] = (),
        approval: str | None = None,
        empty_change: bool = False,
        **kwargs: object,
    ) -> Outcome:
        """Ask for an advance to a status **role**, never to a status word.

        `approval` is the address of the person's recorded go, handed only for a status written
        `orderer` (§ 4.2): with it the procedure makes that move, and without it the move is
        refused for the person to make. The list the role is read in is the item's own type's
        where the project states a workflow per type, and an item whose type is unread there is
        a refusal rather than a move against the project-wide list.

        `as_writer` is the writer the caller is asking as (§ 4.2), defaulting to
        the procedure — so every role but the deploying one asks exactly as it
        did before that role existed, and a project reserving a status for the
        deploy is still refused every other asker.

        What comes back is a report rather than an exception wherever the
        configuration is a legitimate one: no status here maps the role, which is
        exactly that (§ 4.2); the configured writer is somebody else, which is a
        refusal naming that writer; the writer is `never`, which § 4.2 states as
        the case where the procedure writes nothing at all and reports -- so the
        refusal hands the move to nobody, there being no writer to hand it to; or
        the move goes through `set_state` and its capability decides. ⛔ **The
        raise is one layer down**, in `_mapped_status`, for a role two status
        words answer. ⚠️ **No count of either list is written here**, a figure
        over them being a copy of what the code does.

        `paths` is what the item's change touched, read only where the status
        states several writers with a class each (§ 4.2); an item in no class or
        in two is a refusal naming neither as the one to move it.

        `empty_change` states that the item was answered with no change, which an
        empty `paths` never does (§ 4 → An item answered with no change). ⛔ A
        move to `terminal` made on it also closes the item through `close_item`,
        no merge being there to close it, and `closed` on the answer says which.

        ⛔ **It asks for an advance and never discovers a reversal.** A step
        backwards is `revert_to` below, asked for as one, by § 32 -- so what this
        method does on a project that rules no reverse edge is what it did before
        that facet existed.
        """
        # Named rather than written into the two Outcomes below: an operation the
        # surface has renamed must stop this role rather than have it report a
        # move against an operation that no longer exists.
        self._stated("set_state")
        try:
            status = self._mapped_status(role, self._moved_item(args))
        except TypeUnread as unread:
            return Outcome(
                "set_state", performed=False, refused=True, to_role=role,
                detail=f"Refused: {unread}. The move is reported for a person rather than made.",
            )
        # ⛔ `to_role` is carried on every answer this method gives, including the
        # ones whose `detail` already names the role. The report's own rule is
        # that a fact a move or a refusal *names* is a field, and a direction
        # that spelled the role into prose and left the field null would oblige
        # the parse that rule exists to delete -- measured as exactly that, the
        # reverse direction having been given the fields while this one kept the
        # prose.
        if status is None:
            return Outcome(
                "set_state",
                performed=False,
                to_role=role,
                detail=f"No status here maps the `{role}` role, so there is "
                "nothing to advance to. A project maps a subset and an absent "
                "role is a legitimate configuration.",
            )
        if empty_change and paths:
            raise ConfigError(
                f"statuses.{config.STATUS_WRITERS}",
                "was asked about a change stated empty and handed paths it touched. "
                "Those are two descriptions of one change, and § 4.2 reads one.",
            )
        # ⛔ A status stating one writer that acts on a change -- a merge's
        # automation, a deploy, a path sweep -- names nobody for an item with no
        # change, so the stated-empty ask is refused naming the status rather
        # than reported for a writer that will never act (§ 4 → An item
        # answered with no change).
        if (
            empty_change
            and config.STATUS_WRITERS not in status
            and status.get("writer") in config.CHANGE_WRITERS
        ):
            return Outcome(
                "set_state",
                performed=False,
                refused=True,
                to_role=role,
                detail=f"Refused: the `{role}` status (`{status.get('name')}`) is "
                f"written by `{status.get('writer')}`, which acts on a change, and "
                "this item's change is stated empty, so nobody is named to move it. "
                f"The project states `writers` with an `{config.CLASS_EMPTY}: true` "
                "entry to name who does; the move is reported for a person until then.",
            )
        writer, unclassed = self._writer_for(
            status, paths, as_writer, role, empty=empty_change
        )
        if unclassed is not None:
            return unclassed
        refusal = self._refused_by_writer(
            writer,
            f"the `{role}` status (`{status.get('name')}`)",
            asked_as=as_writer,
            to_role=role,
            approval=approval,
        )
        if refusal is not None:
            return refusal
        held = self._terminal_held(role, args)
        if held is not None:
            return held
        # ⛔ The resolved status word is handed to the adapter, which is the
        # whole point of asking for a role: the caller names a **role**, this
        # layer turns it into the one status word the project mapped to it, and
        # the implementation writes that word.
        #
        # ⚠️ Measured by building the first adapter against this method: the
        # word used to be resolved here for the writer checks and then dropped,
        # so `set_state` reached the adapter with no target. The only ways out
        # were an adapter re-deriving the mapping the port had just read, or a
        # role passing the status word itself -- and that second one is exactly
        # what § 3 forbids. An absent capability stayed correct throughout,
        # which is why nothing before an implementation existed could catch it.
        outcome = self.invoke("set_state", *args, status=status.get("name"), **kwargs)
        outcome.to_role = role
        if empty_change and role == TERMINAL_ROLE and outcome.performed:
            self._close_answered(outcome, *args)
        return outcome

    def _close_answered(self, outcome: Outcome, *args: object) -> None:
        """Close an item answered with no change, once its move to `terminal` went through.

        ⛔ Only here, and never asked for by name: § 4.2's writer guard decided
        the move, and a close reachable apart from it would close an item no
        writer was held to. What happened goes on the move's own answer.
        """
        if not self.implements(CLOSE_ITEM):
            # ⛔ `None` and not `False`: the fallback is a tracker with no closed
            # state apart from its status, so the move just made was the close
            # and nothing is left for a person (§ 3).
            outcome.closed = None
            outcome.detail += f" `{CLOSE_ITEM}`: {self.fallback(CLOSE_ITEM)}"
            return
        closing = self.invoke(CLOSE_ITEM, *args)
        outcome.closed = closing.performed
        outcome.detail += (
            f" `{CLOSE_ITEM}`: the item was closed on the tracker."
            if closing.performed
            else f" `{CLOSE_ITEM}` did not close it: {closing.detail}"
        )

    def revert_to(
        self, trigger: str, *args: object, as_writer: str = ASKED_AS, **kwargs: object
    ) -> Outcome:
        """Step an item **back**, on a trigger this project rules (§ 32).

        ⛔ **The target role is the configuration's and never the caller's.** A
        role naming where to step back to would be deriving the edge § 32 says
        is configured; what a role states here is what it observed.

        `as_writer` is `advance_to`'s, carried here for the reason § 32 gives for
        every other half of this guard: the reverse is checked **exactly** as the
        forward one is, so a parameter one direction grew and the other did not
        is the drift one shared guard exists to prevent.

        What comes back is a report rather than an exception wherever the
        configuration is a legitimate one: this project rules no reverse edge for
        the trigger, which is the refusal that keeps a role from inventing a step
        backwards and is the behaviour of every project that writes `[]`; no
        status maps the entry's role; either writer refusal, by the shared guard
        above, so the reverse is checked exactly as the forward one is; or the
        move goes through `set_state` and its capability decides. ⛔ **One case
        raises instead** — a trigger ruled twice, which the module docstring
        lists with the other ambiguous statements. ⚠️ **No count of them is
        written here**: the list above is answers and the one below is a raise,
        and a figure over either is a copy of what the code does.

        ⚠️ **The writer read is the entry's and not the target status's.** § 4.2's
        writer answers who advances *into* a status, which is a different act --
        and the two legitimately differ, a status a deploy writes being sent back
        by the person who ordered the work.
        """
        # Named first, for the reason `advance_to` names it: an operation the
        # surface has renamed must stop the role rather than have it report a
        # move against an operation that no longer exists.
        self._stated("set_state")
        entries = [
            entry
            for entry in config.as_list(self.config.get(REVERSALS) or [])
            if isinstance(entry, dict) and entry.get("trigger") == trigger
        ]
        if not entries:
            return Outcome(
                "set_state",
                performed=False,
                refused=True,
                trigger=trigger,
                detail=f"Refused: this project rules no reverse edge for "
                f"`{trigger}` (`{REVERSALS}`), so there is no step backwards to "
                "make. § 32 configures a reverse edge and derives none, which is "
                "what keeps a role from stepping an item back on its own "
                "judgement -- and where the move happened outside the procedure "
                "anyway, what the report names is that, never the item's role "
                "being written to match.",
            )
        if len(entries) > 1:
            # ⛔ The reader is where this rule is **stated**, and this is not a
            # second statement of it: the reader refuses a duplicate trigger at
            # load with the entry named, so what reaches here is a `Port` built
            # over a configuration the reader never validated -- `_port_suite.py`,
            # and a role that composed its own dict. ⚠️ Refused rather than taking
            # the first, which is § 4.2's reason one role answered by two status
            # words has no answer, and the message points at the reader rather
            # than repeating why.
            raise ConfigError(
                REVERSALS,
                f"rules the `{trigger}` trigger {len(entries)} times here, which "
                "the configuration reader refuses at load with the entry named "
                "(§ 32). A configuration that did not go through it has no answer "
                "for this ask, and the first entry is not one.",
            )
        entry = entries[0]
        role = _word(entry.get("to_role"))
        try:
            status = self._mapped_status(role, self._moved_item(args))
        except TypeUnread as unread:
            return Outcome(
                "set_state", performed=False, refused=True, trigger=trigger, to_role=role,
                detail=f"Refused: {unread}. The step back is reported for a person rather "
                "than made.",
            )
        if status is None:
            # ⚠️ The reader refuses this at load too, and this report does not
            # restate its reason either: a `to_role` no status maps is written in
            # the file, where § 4.2's absent role is met against an item. What is
            # left for this branch is the same unvalidated configuration as above.
            return Outcome(
                "set_state",
                performed=False,
                trigger=trigger,
                to_role=role,
                detail=f"No status here maps the `{role}` role, so the reverse "
                f"edge ruled for `{trigger}` has nowhere to step back to -- which "
                "the configuration reader refuses at load.",
            )
        refusal = self._refused_by_writer(
            _word(entry.get("writer")),
            f"the step back to the `{role}` status (`{status.get('name')}`) on "
            f"`{trigger}`",
            asked_as=as_writer,
            trigger=trigger,
            to_role=role,
        )
        if refusal is not None:
            return refusal
        outcome = self.invoke("set_state", *args, status=status.get("name"), **kwargs)
        # ⛔ Written onto the shared outcome rather than threaded through
        # `invoke`: these two are this method's facts and no other operation has
        # them, and they are **fields** because a batch report naming what
        # stepped back reads them rather than parsing the sentence above.
        outcome.trigger = trigger
        outcome.to_role = role
        return outcome

    # -- § 33's publishing half: the grouping, and the bar its items are held to

    def _valued(self, block: config.Block, given: tuple[object, ...], operation: str) -> None:
        """Refuse a publishing ask that handed over no value for the grouping.

        ⛔ **Keyed on § 4.8's `current`, which is the key that is actually
        unanswered.** Without this the ask falls through to `invoke`'s
        argument-count refusal, which names the *operation* and sends a reader to
        the port's contract to find out what a release is missing -- measured on
        a `discoverable` grouping, where both this surface and the deploying role
        say the value is read and nothing reads it.

        ⛔ **And the refusal is the same under either value of that key**:
        `stated` means the value arrives on the invocation, and `discoverable`
        means the tracker's own mark is read -- by `read_current_grouping`, which
        a caller asks first and whose value it hands over here. A publishing ask
        never reads the mark itself, so a caller under either value is told to
        supply the value rather than left to read an argument list.
        """
        if given:
            return
        # ⛔ Read straight off the block: `Config.grouping` answers with a mapping
        # carrying the name it resolved under, or raises -- so a guard on one of
        # these two reads and not the other would claim a state neither has.
        raise ConfigError(
            f"{config.GROUPING_KEY}.{CURRENT}",
            f"is {block.get(CURRENT)!r} for the `{block.get('name')}` grouping, and "
            f"`{operation}` "
            "was asked for with no value for it. The grouping's own value -- which "
            "release, which time box -- arrives on the invocation of the role that "
            "needs it, and ⛔ no publishing ask reads the tracker's own mark, so "
            "that holds under either value of this key: under `discoverable` the "
            f"mark is `{READ_CURRENT}`'s to read first. Hand the value over.",
        )

    def mark_released(
        self,
        grouping: str | None = None,
        *args: object,
        as_writer: str = ASKED_AS,
        **kwargs: object,
    ) -> Outcome:
        """Mark one of § 4.8's groupings released, as a writer (§ 33).

        ⛔ **The writer read is § 4.8's `closed_by` and never § 4.2's.** They are
        two writers on two objects, and a project states them apart: a
        release may be marked by hand while its items advance programmatically in the
        same pass. A close that read the items' writer would be answering about
        the wrong half, and the independence is the whole reason this is an
        operation of its own rather than part of the advance.

        What comes back is a report rather than an exception wherever the
        configuration is a legitimate one: the configured writer is somebody
        else, which is a refusal naming that writer; the writer is `never`, which
        hands the close to nobody, there being no writer to hand it to; or the
        mark goes through `mark_grouping_released` and its capability decides --
        and ⛔ **the absence there is a real one**, a tracker with no tool
        for this at all, so § 3's fallback has the run name the step and carry on.

        ⛔ **A project planning in no grouping raises rather than answering**, and
        that is the reader's own refusal passed through: there is no grouping for
        the ask to be about, which is a caller asking the wrong question rather
        than a tracker that cannot answer it. ⚠️ The same is true of a name this
        project does not carry, and of an ask naming none where it carries
        several -- § 4.8 refuses all three where `grouping` is read.
        """
        # Named first, for the reason the two status directions name theirs: an
        # operation the surface has renamed must stop the role rather than have
        # it report a close against an operation that no longer exists.
        self._stated(MARK_RELEASED)
        block = self.config.grouping(grouping)
        name = _word(block.get("name"))
        refusal = self._refused_by_writer(
            _word(block.get(CLOSED_BY)),
            f"the `{name}` grouping (`{CLOSED_BY}`)",
            asked_as=as_writer,
            operation=MARK_RELEASED,
            grouping=name,
        )
        if refusal is not None:
            return refusal
        # ⛔ After the writer guard and not before it, which is where `invoke`'s
        # own argument refusal already landed: the guard answers about the
        # configuration and comes back as an outcome, while this says the caller
        # is wrong and raises. Ordering it first would turn a project whose
        # grouping nobody may close into a caller error.
        self._valued(block, args, MARK_RELEASED)
        outcome = self.invoke(MARK_RELEASED, *args, grouping=block, **kwargs)
        outcome.grouping = name
        return outcome

    def items_in(
        self, grouping: str | None = None, *args: object, **kwargs: object
    ) -> Outcome:
        """The items the tracker holds in one of § 4.8's groupings (§ 33).

        ⛔ **A read, so no writer is consulted** -- which is why this is a method
        at all rather than a bare `invoke`: what it resolves is the *block*, so
        that an implementation is handed where the grouping is held rather than
        re-reading § 4.8 for itself. ⚠️ The value of the grouping is the
        caller's, by that facet's `current`: discoverable where the tracker marks
        one, and arriving on the role's invocation where a project holds several
        open at once.

        ⛔ **A project planning in no grouping raises**, exactly as the close
        above does and for the same reason: there is no grouping for the ask to
        be about.
        """
        self._stated(GROUPING_ITEMS)
        block = self.config.grouping(grouping)
        self._valued(block, args, GROUPING_ITEMS)
        outcome = self.invoke(GROUPING_ITEMS, *args, grouping=block, **kwargs)
        outcome.grouping = _word(block.get("name"))
        return outcome

    def released_in(self, grouping: str | None = None, *args: object) -> Outcome:
        """Whether one value of one of § 4.8's groupings carries the released mark (§ 3).

        ⛔ **A read, so no writer is consulted**, and a method for `items_in`'s
        reason: the implementation is handed the *block*. The mark is the one
        `mark_grouping_released` writes, so a value this answers released is one
        a release has published. ⚠️ An outcome that failed or was absent is the
        value read **not released** by every caller, by § 3's fallback: a plan
        step resting on it stays current (§ 12).
        """
        self._stated(READ_RELEASED)
        block = self.config.grouping(grouping)
        self._valued(block, args, READ_RELEASED)
        outcome = self.invoke(READ_RELEASED, *args, grouping=block)
        outcome.grouping = _word(block.get("name"))
        return outcome

    def open_in(self, grouping: str | None = None) -> Outcome:
        """Every open value of one of § 4.8's groupings, in the tracker's own order.

        ⛔ **A method rather than a bare `invoke`, for `items_in`'s reason**: the
        implementation is handed the *block*. ⚠️ What comes back is the listing
        as the tracker ordered it, an unplaced value listed apart -- what an
        order *is* is the caller's to read off that, never a sort made here.
        """
        self._stated(OPEN_GROUPINGS)
        block = self.config.grouping(grouping)
        outcome = self.invoke(OPEN_GROUPINGS, grouping=block)
        outcome.grouping = _word(block.get("name"))
        return outcome

    def current_in(self, grouping: str | None = None) -> Outcome:
        """The value the tracker marks open for one of § 4.8's groupings.

        ⛔ **A method rather than a bare `invoke`, for `items_in`'s reason**: the
        implementation is handed the *block*, so it reads where the grouping is
        held without re-reading § 4.8 for itself.

        ⛔ **Asked only under `current: discoverable`.** Under `stated` the
        tracker holds several open at once and marks none, so the ask is refused
        against that key: an answer there would be the first of several, which
        is the guess § 4.8 forbids. ⚠️ What comes back is never a choice between
        several either -- an implementation lists them and the role asks.
        """
        self._stated(READ_CURRENT)
        block = self.config.grouping(grouping)
        if block.get(CURRENT) != DISCOVERABLE:
            raise ConfigError(
                f"{config.GROUPING_KEY}.{CURRENT}",
                f"is {block.get(CURRENT)!r} for the `{block.get('name')}` grouping, "
                f"so the tracker marks no value open and `{READ_CURRENT}` has "
                "nothing to read. The value arrives on the invocation of the role "
                "that needs it, or from the project's own default map.",
            )
        outcome = self.invoke(READ_CURRENT, grouping=block)
        outcome.grouping = _word(block.get("name"))
        return outcome

    def default_in(
        self,
        grouping: str | None = None,
        *,
        from_value: str | None = None,
        given: str | None = None,
    ) -> config.Block:
        """§ 4.8's value for one item's grouping, a positional map counted here.

        ⛔ **The order of decision is the reader's**, `Config.grouping_default`:
        a value given wins, then the stated default, then `ask`. This adds only what
        a reader holding no tracker cannot read -- the position over
        `open_groupings` under `default_by: position`, and the first open one
        under `default_from: order`.

        ⛔ **Never the first open grouping where neither is stated.** No open
        grouping is a stop, a listing that is cut or holds a value the stated
        order does not place is `ask` with every open value listed, and the
        capability absent is § 3's fallback, which is `ask` too.
        """
        answer = self.config.grouping_default(grouping, from_value=from_value, given=given)
        if answer.get("source") not in (config.BY_POSITION, config.BY_ORDER):
            return dict(answer)
        self._stated(OPEN_GROUPINGS)
        block = self.config.grouping(grouping)
        outcome = self.invoke(OPEN_GROUPINGS, grouping=block)
        if not outcome.performed:
            return {**answer, "source": "ask", "failed": outcome.failed,
                    "report": f"{answer['report']}; the open groupings went unread "
                    f"({outcome.detail}), so the grouping is asked for (§ 3, § 4.8)"}
        if answer.get("source") == config.BY_ORDER:
            first = first_in_order(_record(outcome.result or {}),
                                   {key: self.config.get(f"ordering.record.{key}")
                                    for key in ("order", "sequence")},
                                   functools.partial(self._ends_in, grouping))
            return config.as_block(config.as_value({**answer, **first}))
        counted = placed(_text(answer["position"]), _record(outcome.result or {}))
        return config.as_block(config.as_value({**answer, **counted}))

    def _ends_in(self, grouping: str | None, value: str) -> tuple[list[bool] | None, str]:
        outcome = self.items_in(grouping, value)
        if not outcome.performed:
            return None, outcome.detail
        ends: list[bool] = []
        unread = 0
        for item in _set_from(outcome):
            one = self.standing(TERMINAL_ROLE, config.as_value(item))
            if one.get("closed") is None and one.get("reached") is None:
                unread += 1
                continue
            ends.append(one.get("closed") is True or one.get("reached") is True)
        if unread and all(ends):
            return None, f"the tracker did not say whether {unread} of its items is open"
        if all(ends) and _record(outcome.result or {}).get("at_limit"):
            return None, "the listing of its items was cut"
        return ends, ""

    def create_in(
        self, grouping: str | None = None, *args: object, **kwargs: object
    ) -> Outcome:
        """One of § 4.8's groupings brought into existence (§ 40).

        ⛔ **A method rather than a bare `invoke`, for `items_in`'s reason**: what
        it resolves is the *block*, so an implementation is handed where the
        grouping is held rather than re-reading § 4.8 for itself -- and a caller
        that assembled the block would be the second reader of that facet.

        ⛔ **No writer is consulted, and that is § 4.8's own division rather than
        an omission.** `closed_by` says who may *close* a grouping, which is a
        statement about a published set; nothing on that facet says who may bring
        one into existence, and the surface states the create as the ordinary act
        of the role whose record it is (§ 40). ⚠️ A project wanting that act held
        to a writer is a key § 4.8 would have to grow, not a guard to be invented
        here.

        ⛔ **A project planning in no grouping raises**, exactly as the two above
        do and for the same reason: there is no grouping for the ask to be about.
        """
        self._stated(CREATE_GROUPING)
        block = self.config.grouping(grouping)
        self._valued(block, args, CREATE_GROUPING)
        outcome = self.invoke(CREATE_GROUPING, *args, grouping=block, **kwargs)
        outcome.grouping = _word(block.get("name"))
        return outcome

    def roles(self, item: object = None) -> list[str]:
        """Every role `statuses` maps, in § 4.2's own order -- the item's type's, handed one.

        ⛔ **Here because the order is `statuses`', which this module alone
        reads**: a caller needing a position on the ladder asks for it rather
        than reading the list a second time. Raises `TypeUnread` as `_statuses_for` does.
        """
        return [
            role
            for status in self._statuses_for(item)
            if isinstance(status, dict)
            for role in (status.get("role"),)
            if isinstance(role, str) and role
        ]

    def roles_before(self, role: str, item: object = None) -> list[str]:
        """Every role mapped ahead of `role`, in § 4.2's own order (§ 33).

        § 33 derives the role an advance is drawn from as the one immediately
        before it and reads a precondition's bar against every role short of it,
        and both are positions in `roles`. ⚠️ A role no status maps has no
        position, so nothing is before it and the answer is empty -- the reader
        refuses such a role where a target writes it.
        """
        ladder = self.roles(item)
        return ladder[: ladder.index(role)] if role in ladder else []

    def excludes_of(self, target: str) -> config.Block:
        """One § 33 target's `excludes`, or an empty block where it states none.

        ⛔ Read off the target by its name, so the items a deploy leaves out are
        the configuration's and never the caller's list.
        """
        for entry in config.as_list(self.config.get("deploy") or []):
            if isinstance(entry, dict) and entry.get("name") == target:
                return dict(config.as_block(entry.get("excludes") or {}))
        raise ConfigError(
            "deploy",
            f"names no target {target!r}, so there is no `excludes` to read for it "
            "(§ 33).",
        )

    def short_of(
        self, role: str, items: list[config.Value], excludes: config.Block | None = None
    ) -> config.Block:
        """Which of `items` have not reached a role, in § 4.2's own order (§ 33).

        ⛔ **Here because the mapping is here.** § 4.2 puts role-to-word in the
        port and nowhere else, and this answer needs it in both directions: the
        role the target requires resolved to a word, and each item's own word
        resolved back to a position. A role that compared words for itself would
        be the second reader of `statuses` that section forbids.

        ⛔ **The order is the project's own list order and nothing here reorders
        it.** § 4.2 states the set is ordered for exactly this, so *short of* is
        a position comparison against the configuration as written -- which also
        means a project whose ladder puts a non-advancing role late has answered
        that question for itself.

        ⛔ **Three answers per item and never two.** An item whose word this
        project maps is placed; an item carrying no readable word, or one whose
        word no status maps, is **unanswered** -- never *short* and never
        *satisfied*, by § 2's rule that absence of signal is not an answer. ⚠️ So
        a caller reads `unanswered` as well as `short` before it concludes the
        set is clear: a release held by an item nobody could place reads exactly
        like one held by nothing.

        ⛔ **An item a target's `excludes` names is left out before anything is
        placed**, and reported under `excluded` with what left it out -- never
        dropped: § 33's bar is over the set the target publishes, the release's
        own tracking items close only after the deploy they gate, and a person
        reading the answer sees which items the bar did not read.

        ⚠️ **No verdict about the target.** What may be invoked is § 33's and the
        role's; what this answers is which items are where.
        """
        return config.as_block(config.as_value(self._short_of(role, list(items), excludes)))

    def standing(self, role: str, item: config.Value) -> config.Block:
        """Where one item stands against a role, and whether the host holds it closed.

        ⛔ **Here for `short_of`'s reason**: an implementation answers with the
        host's own field names (§ 3), so the status word, the coarse state and
        the label shapes are read in this module and by no role. A caller that
        counted an iteration off `state` for itself would be the second reader.

        Three facts a status word alone does not carry, each `None` where the
        answer carries nothing to read it from and never a guess:

        * `reached` -- whether the item's status is at or past `role`'s.
        * `closed` -- whether the host holds the item closed, read off its
          coarse state. ⚠️ That is a different fact from `reached` on a tracker
          keeping a status of its own beside the state: an item whose issue is
          closed while its card is short of the last column is closed and has
          not reached it.
        * `dropped` -- whether the host closed it without its work, by the
          reason the answer carries. ⚠️ False where an answer carries no reason,
          which is what a closed item on a tracker stating none reads as.
        * `labels` -- the names the item carries, in either shape an answer uses.

        `repo` is the repository the answer names for the item, where it names one.
        """
        mapping = _mapping(item) or {}
        placed = self._short_of(role, [item], None)
        first = _members(placed.get("placed")) or []
        one = _mapping(first[0]) if first else None
        state = mapping.get("state")
        closed: bool | None = None
        if isinstance(state, str) and state.strip():
            closed = state.strip().casefold() in CLOSED_STATES
        answer: dict[str, object] = {
            **_item_name(item),
            "status": one.get("status") if one else None,
            "role": one.get("role") if one else None,
            # ⛔ The item's own type's word for the bar where a workflow per type is stated:
            # `reached` is judged on that list, so the word it is judged against is its.
            "bar": self.status_named(role, item) if self._by_type() else placed.get("status"),
            "reached": None if one is None else not placed.get("short"),
            "closed": closed,
            "dropped": bool(closed) and any(
                isinstance(mapping.get(key), str)
                and str(mapping.get(key)).strip().casefold() in DROPPED_REASONS
                for key in CLOSE_REASON_KEYS
            ),
            "repo": mapping.get("repo") if isinstance(mapping.get("repo"), str) else None,
            "labels": _named_words(mapping.get("labels") or []),
        }
        return config.as_block(config.as_value(answer))

    def _short_of(
        self, role: str, items: list[object], excludes: config.Block | None
    ) -> dict[str, object]:
        self._stated(WROTE_A_STATUS)
        typing = config.as_block(
            config.as_block(self.config.get("work_item") or {}).get("type") or {}
        )
        excluded: list[dict[str, object]] = []
        kept: list[object] = []
        type_unread: list[dict[str, object]] = []
        for item in items:
            by = left_out_by(
                item,
                excludes,
                type_carrier=config.as_text(typing.get("carrier")) or "native",
                type_prefix=config.as_text(typing.get("label_prefix")) or "",
            )
            if by is None:
                kept.append(item)
            elif by == TYPE_UNREAD:
                type_unread.append(
                    {**_item_name(item), "word": _item_word(item), "unread": by}
                )
            else:
                excluded.append({**_item_name(item), "by": by})
        items = kept
        if self._by_type():
            return self._short_of_by_type(role, items, excluded, type_unread)
        ladder = [
            status
            for status in config.as_list(self.config.get("statuses") or [])
            if isinstance(status, dict) and status.get("role")
        ]
        status = self._mapped_status(role)
        if status is None:
            # ⛔ The reader refuses a `requires_role` no status maps at load with
            # the key named, so this is the same unvalidated configuration the
            # two status directions report on: a bar no item can ever clear.
            return {
                "role": role,
                "status": None,
                "placed": [],
                "short": [],
                "unanswered": type_unread + [
                    {**_item_name(item), "word": _item_word(item)} for item in items
                ],
                "excluded": excluded,
                "detail": f"No status here maps the `{role}` role, so no item can "
                "be placed against it and none is reported as having reached it. "
                "The configuration reader refuses that bar where it is written.",
            }
        order: dict[config.Value, int] = {
            entry["name"]: index for index, entry in enumerate(ladder)
        }
        folded: dict[str, list[config.Value]] = {}
        for stated in order:
            folded.setdefault(str(stated).casefold(), []).append(stated)
        bar = order[status["name"]]
        placed: list[dict[str, object]] = []
        short: list[dict[str, object]] = []
        unanswered = list(type_unread)
        for item in items:
            word = _item_word(item)
            # ⛔ Exact first, then case-insensitively, which is what every
            # implementation's own `set_state` already does with the word this
            # layer hands it -- and a fold matching two of this project's status
            # words is **unanswered** rather than either of them.
            matched: config.Value = word if word in order else None
            if matched is None and word is not None:
                candidates = folded.get(str(word).casefold(), [])
                matched = candidates[0] if len(candidates) == 1 else None
            named = _item_name(item)
            if matched is None:
                unanswered.append({**named, "word": word})
                continue
            placed.append(
                {**named, "status": matched, "role": ladder[order[matched]]["role"]}
            )
            if order[matched] < bar:
                short.append(placed[-1])
        return {
            "role": role,
            "status": status.get("name"),
            "placed": placed,
            "short": short,
            "unanswered": unanswered,
            "excluded": excluded,
            "detail": f"{len(short)} of {len(items) + len(type_unread)} in the set "
            "are short of the "
            f"`{role}` role (`{status.get('name')}`), and {len(unanswered)} could "
            "not be placed at all"
            + (
                f"; {len(excluded)} more the target's `excludes` left out of the "
                "set, the bar reading none of them."
                if excluded
                else "."
            ),
        }

    def _short_of_by_type(
        self,
        role: str,
        items: list[object],
        excluded: list[dict[str, object]],
        type_unread: list[dict[str, object]],
    ) -> dict[str, object]:
        """`_short_of` where a workflow per type is stated: each item on its own type's ladder.

        ⛔ **An item is placed against the list its type picks, and the bar is that list's
        status for `role`.** An item whose type is unread, whose word its list does not map, or
        whose list maps no status at `role` is **unanswered** with the reason, never short and
        never satisfied -- a Task whose workflow has no deployed status has not reached one and
        is not short of one either. ⚠️ `status` on the answer is the project-wide bar's word,
        or `None` where that list maps none: per item, the word is on the item.
        """
        placed: list[dict[str, object]] = []
        short: list[dict[str, object]] = []
        unanswered = list(type_unread)
        for item in items:
            named = _item_name(item)
            word = _item_word(item)
            try:
                listed = [
                    one for one in config.as_blocks(self._statuses_for(item)) if one.get("role")
                ]
            except TypeUnread as unread:
                unanswered.append({**named, "word": word, "unread": str(unread)})
                continue
            order = {one["name"]: index for index, one in enumerate(listed)}
            bar = next((index for index, one in enumerate(listed) if one["role"] == role), None)
            folded = [stated for stated in order if str(stated).casefold() == str(word).casefold()]
            matched = word if word in order else folded[0] if len(folded) == 1 else None
            if matched is None or bar is None:
                unanswered.append({
                    **named, "word": word,
                    **({} if bar is not None else {
                        "unread": f"its type's workflow maps no `{role}` status (§ 4.2)"}),
                })
                continue
            placed.append({**named, "status": matched, "role": listed[order[matched]]["role"]})
            if order[matched] < bar:
                short.append(placed[-1])
        project = self._mapped_status(role)
        return {
            "role": role,
            "status": None if project is None else project.get("name"),
            "placed": placed,
            "short": short,
            "unanswered": unanswered,
            "excluded": excluded,
            "detail": f"{len(short)} of {len(items) + len(type_unread)} in the set are short "
            f"of the `{role}` role on their own type's workflow, and {len(unanswered)} could "
            "not be placed at all"
            + (
                f"; {len(excluded)} more the target's `excludes` left out of the set, the bar "
                "reading none of them."
                if excluded
                else "."
            ),
        }

    def closing_against(
        self, change: object, intended: Sequence[object], landing: tuple[object, ...] = ()
    ) -> dict[str, object]:
        """Whether what a merge closes is what was meant (§ 3 -> What a merge closes).

        ⛔ **Three answers**: `matches` is true, false, or `None` for a list that
        could not be read -- which is never a match, and carries the fallback or
        the host's own words in `detail`.

        ⛔ **An extra is judged on everything that could close it and a missing
        one on what certainly does.** Under a squash the branch's own messages may
        or may not reach the base, so a commit naming an item is enough to stop
        for it and not enough to rely on.
        """
        outcome = self.invoke(CLOSING_LIST, change, *landing)
        if not outcome.performed:
            return {
                "change": change, "matches": None, "failed": outcome.failed,
                "extra": [], "missing": [], "detail": outcome.detail,
            }
        read = _record(outcome.result)
        meant = {str(one).strip().lstrip("#").casefold() for one in intended}
        # ⛔ An item whose closing reference § 41 withholds is not meant, so text that would
        # close it reads as an extra and stops the merge, naming that text.
        withheld: dict[str, str] = {}
        for one in sorted(meant):
            answer = self._closing_withheld(one)
            if answer is not None:
                withheld[one] = answer.detail
        meant -= set(withheld)
        listed = [_text(one) for one in _listed(read["listed"])]
        said = [_record(one) for one in _listed(read["mentions"])]
        kept = (
            ("landing",)
            if self.config.get("host.landing.method") == "squash"
            else ("landing", "commit")
        )
        certain: list[str] = []
        possible: list[str] = []
        if read["closes_on_merge"]:
            certain = listed + [_text(m["item"]) for m in said if m["where"] in kept]
            possible = listed + [_text(m["item"]) for m in said if m["where"] != "body"]

        def responsible(item: str) -> list[dict[str, object]]:
            return [m for m in said if _text(m["item"]).casefold() == item.casefold()]

        firm = {one.casefold() for one in certain}
        extra: list[dict[str, object]] = []
        unique: dict[str, None] = dict.fromkeys(possible)
        for item in unique:
            if item.casefold() not in meant:
                key = item.strip().lstrip("#").casefold()
                extra.append({
                    "item": item,
                    "text": responsible(item),
                    "why": withheld[key]
                    if key in withheld
                    else "a closing phrase names it"
                    if responsible(item)
                    else "the host lists it and no text here names it, so it is "
                    "linked on the change itself",
                })
        missing: list[dict[str, object]] = []
        for item in sorted(meant - firm):
            if not read["closes_on_merge"]:
                why = (f"the base is {read['base']!r} and a reference closes nothing "
                       f"before {read['default_branch']!r}")
            elif responsible(item):
                why = "a closing phrase names it and the host does not list it"
            else:
                why = "no closing phrase in anything read names it"
            missing.append({"item": item, "text": responsible(item), "why": why})
        return {
            "change": change,
            "matches": not (extra or missing),
            "failed": False,
            "extra": extra,
            "missing": missing,
            "withheld": [{"item": one, "why": why} for one, why in withheld.items()],
            "detail": f"{len(extra)} item(s) the merge may close and nobody meant, "
            f"{len(missing)} meant and not certain to close"
            + (f", {len(withheld)} meant and withheld under § 41." if withheld else "."),
        }

    # -- what this configuration cannot do, as a report and never as a fault

    def report(self) -> list[str]:
        out = []
        if self.adapter is UNCONFIGURED:
            # What the absence *means* per operation, and not a second statement
            # that the absence exists: the reader already reports that, and two
            # hand-written sentences for one fact is the defect, not the report.
            # ⛔ What the configuration *says* and not what it resolved to. The
            # same adapter answers for a kind written `none` and for a kind the
            # configuration never states, and a report that said `none` either way
            # would be telling somebody their file carries a word it does not --
            # sending them to read a key that is not there.
            out.append(
                (
                    f"The configuration states `{self.name}: {NONE}`"
                    if self.kind == NONE
                    else f"The configuration states no `{self.name}`"
                )
                + ", so the port implements nothing and every operation below "
                "takes its stated fallback."
            )
        elif self.adapter is None:
            out.append(
                f"No implementation of the port is installed for "
                f"`{self.name}: {self.kind}`, so every operation below takes "
                "its stated fallback. That is an adapter not built yet rather "
                "than a project that configured none, and the two read apart "
                "here for exactly that reason."
            )
        for operation in sorted(self.stated):
            if not self.implements(operation):
                out.append(f"`{operation}` is unavailable: {self.fallback(operation)}")
        return out

    def to_dict(self) -> dict[str, object]:
        # Three states, not a boolean: `installed: true` read as an adapter for
        # this kind where the answer was the one that implements nothing, which is
        # the distinction § 3 asks the port to keep.
        adapter = (
            STATE_UNCONFIGURED
            if self.adapter is UNCONFIGURED
            else STATE_ABSENT
            if self.adapter is None
            else STATE_REGISTERED
        )
        return {
            "port": self.name,
            "section": self.spec.section,
            "kind": self.kind,
            "adapter": adapter,
            "operations": {
                operation: {
                    "available": self.implements(operation),
                    "absent": fallback,
                }
                for operation, fallback in sorted(self.stated.items())
            },
            "report": self.report(),
        }


def _ordinal(index: int) -> str:
    """The position word for a zero-based index, the form a map entry takes."""
    if index < len(config.POSITIONS):
        return config.POSITIONS[index]
    return f"position {index + 1}"


def placed(position: str, reading: dict[str, object]) -> dict[str, object]:
    """One position of § 4.8's positional default, counted over `open_groupings`.

    ⛔ **Counted in the order the tracker answered and never re-sorted**: that
    order is the implementation's statement of the tracker's own, and a sort here
    would be a second order free to disagree with it.

    Four answers. No open value is a stop. An unplaced value or a cut listing is
    `ask`, every open value listed. A position inside the list is that value. A
    position past the end takes the last open value, and `fallback` names both
    positions -- the rule § 4.8 states once.
    """
    ordered = _listed(reading.get("open") or [])
    unplaced = _listed(reading.get("unplaced") or [])
    listed: dict[str, object] = {
        "open": ordered, "unplaced": unplaced, "order": reading.get("order")
    }
    if reading.get("at_limit"):
        return {**listed, "value": None, "source": "ask",
                "report": "the open groupings reached the listing's page bound, so "
                "the list is not whole and no position in it is an answer (§ 4.8)"}
    if unplaced:
        names = ", ".join(repr(_record(one).get("name")) for one in unplaced)
        return {**listed, "value": None, "source": "ask",
                "report": f"{len(unplaced)} open grouping(s) have no place in the "
                f"tracker's order ({names}), so no position is countable and the "
                "grouping is asked for (§ 4.8)"}
    if not ordered:
        return {**listed, "value": None, "source": "none_open",
                "report": "the tracker holds no open grouping, so nothing is written "
                "and a grouping has to be created first (§ 4.8)"}
    index = len(ordered) - 1 if position == config.LAST_POSITION else (
        config.POSITIONS.index(position)
    )
    fallback: dict[str, str] | None = None
    if index >= len(ordered):
        index = len(ordered) - 1
        fallback = {"asked": position, "took": _ordinal(index)}
    chosen = _record(ordered[index])
    report = (
        f"the {position} of {len(ordered)} open grouping(s) in the tracker's order "
        f"is {chosen.get('name')!r} (§ 4.8)"
    )
    if fallback:
        report = (
            f"the {position} open grouping does not exist with {len(ordered)} open, "
            f"so the last open one, the {fallback['took']}, is taken: "
            f"{chosen.get('name')!r} (§ 4.8)"
        )
    return {**listed, "value": chosen.get("value"), "name": chosen.get("name"),
            "source": BY_POSITION_SOURCE, "taken": _ordinal(index),
            "fallback": fallback, "report": report}


def first_in_order(
    reading: dict[str, object], record: config.Block,
    ends_in: Callable[[str], tuple[list[bool] | None, str]],
) -> dict[str, object]:
    ordered = [_record(one) for one in _listed(reading.get("open") or [])]
    unplaced = [_record(one) for one in _listed(reading.get("unplaced") or [])]
    listed: dict[str, object] = {"open": ordered, "unplaced": unplaced,
                                 "order": reading.get("order")}

    def ask(why: str) -> dict[str, object]:
        return {**listed, "value": None, "source": "ask",
                "report": f"{why}, so the grouping is asked for (§ 4.8)"}

    def said(one: dict[str, object]) -> str:
        return repr(one.get("name") or one.get("value"))

    if reading.get("at_limit"):
        return ask("the open groupings reached the listing's page bound, so the list is not whole")
    if not ordered and not unplaced:
        return placed(config.POSITIONS[0], reading)
    if unplaced:
        if record.get("order") != "stated":
            return ask(f"the tracker's order places {', '.join(said(one) for one in unplaced)} "
                       "nowhere")
        sequence = [str(one).strip().casefold() for one in config.as_list(record.get("sequence"))]

        def place(one: dict[str, object]) -> int:
            spelt = {str(one.get(key)).strip().casefold() for key in ("value", "name")}
            return next((at for at, value in enumerate(sequence) if value in spelt), len(sequence))

        both = [*ordered, *unplaced]
        missing = [one for one in both if place(one) == len(sequence)]
        if missing:
            return ask(f"{', '.join(said(one) for one in missing)} is open and "
                       "`ordering.record.sequence` does not name it")
        ordered = sorted(both, key=place)
        kept_in = "`ordering.record.sequence`"
    else:
        kept_in = "the tracker's order"
    first = ordered[0]
    ends, unread = ends_in(str(first.get("value")))
    if ends is None:
        return ask(f"the items of {said(first)}, the first open grouping, went unread ({unread})")
    if ends and all(ends):
        return ask(f"every item of {said(first)}, the first open grouping, is closed, and a new one "
                   "would hold it open")
    return {**listed, "value": first.get("value"), "name": first.get("name"),
            "source": config.BY_ORDER,
            "report": f"{said(first)} is the first open grouping of {len(ordered)} in {kept_in}, and "
                      "the request named none (§ 4.8)"}


FILED_INTO = "grouping_value"
FILING_GROUPING_CITATION = "§ 3 → The operations, and what an absent capability does; § 4.8"


def filing_grouping_refusal(
    requires: bool, admits: bool, places_at_creation: bool, value: str | None
) -> str | None:
    """Why a `create_item` filing is refused for the grouping it names, or None.

    `requires` is every grouping the project carries being a milestone, so the one
    a filing resolved is one; `admits` is any of them being one.

    ⛔ **A filing names its milestone where every grouping is one and the tracker
    places it at creation.** An item created with none is on the tracker and in no
    set, and nothing after the create reads that it was skipped -- the filing role
    reads the value first (`config.py --grouping-default`), and a create made
    through the port from anywhere else is held to the same answer. ⚠️ Where a
    milestone sits beside another grouping, the port cannot tell which one the
    filing resolved, so naming none is admitted there. ⚠️ A tracker whose create
    takes no grouping places it through its own fields, and is not refused here.
    """
    if value is None:
        if requires and places_at_creation:
            return (
                "this project plans its items into a milestone and the tracker places it at "
                "creation, so a filing names it with `--grouping-value`; the filing role reads "
                f"it with `config.py --grouping-default` first ({FILING_GROUPING_CITATION})"
            )
        return None
    if not admits:
        return (
            f"`--grouping-value {value}` names a milestone, and this project plans its items "
            f"into none ({FILING_GROUPING_CITATION})"
        )
    if not places_at_creation:
        return (
            f"`--grouping-value {value}` is placed at creation, and this tracker's create takes "
            f"no grouping; it goes in the create's own fields ({FILING_GROUPING_CITATION})"
        )
    return None


def filing_grouping(groupings: dict[str, config.Block], create: object) -> tuple[bool, bool, bool]:
    """`filing_grouping_refusal`'s three readings: every grouping a milestone, any of
    them one, and whether this tracker's create takes the value it places."""
    milestones = [
        config.as_block(block).get("carrier") == "native_milestone"
        for block in groupings.values()
    ]
    places = callable(create) and FILED_INTO in inspect.signature(create).parameters
    return bool(milestones) and all(milestones), any(milestones), places


# What a tracker's block states its address by, over every kind.
_ADDRESSED_BY = ("project.owner", "project.number", "site", "project_key", "board")


def tracker_named(answering: "Port") -> str:
    """The tracker a filing goes to, as the person reads it: its kind, and the address
    its own block states, or the repository's where it states none. A project's board
    holds the items of repositories, so the one the item is created in stands beside it:
    a yes for one repository is not a yes for another on the same board.

    Empty where the port addresses nothing, so nobody is asked about a filing with
    nowhere to go.
    """
    if not answering.configured:
        return ""
    block = answering.name.split(".", 1)[0]
    stated = {key: answering.config.get(f"{block}.{key}") for key in _ADDRESSED_BY}
    address = " ".join(str(one) for one in stated.values() if one is not None)
    if address and stated["project.number"] is None:
        return f"{answering.kind}: {address}"
    repository = _word(answering.config.get("host.repo")) or ""
    return f"{answering.kind}: {', '.join(one for one in (address, repository) if one)}"


def _filing_grouping(answering: "Port") -> tuple[bool, bool, bool]:
    """The readings for the port being invoked."""
    adapter = answering.adapter
    create = (
        adapter.operations["create_item"]
        if adapter is not None and adapter.implements("create_item") else None
    )
    return filing_grouping(answering.config.groupings, create)


def invocation_report(name: str, operation: str, outcome: "Outcome") -> dict[str, object]:
    """What performing one operation comes back as, for a role to read.

    ⛔ Every one of `Outcome`'s three answers is a field, and `performed` is not
    inferred from `result` being there: an operation that legitimately answers
    `None` -- a day with no entry -- would otherwise read as one that did not run.

    ⛔ **And every fact a refusal or a move *names* is a field too.** § 4.2's
    writer, § 32's trigger and target role and § 33's grouping are what a role
    acts on -- the writer a refusal hands the move to, the items a batch report
    says stepped back, the grouping a release left open -- and a shape that
    carried them only inside `detail` would oblige every reader to parse a
    sentence somebody may reword. ⚠️ **Both directions, which
    is the half that goes missing**: a role named in an advance's prose and left
    null in its field is the same parse one direction over.
    """
    return {
        "port": name,
        "operation": operation,
        "performed": outcome.performed,
        "failed": outcome.failed,
        "throttled": outcome.throttled,
        "wait": outcome.wait,
        "refused": outcome.refused,
        "detail": outcome.detail,
        "result": outcome.result,
        "writer": outcome.writer,
        "to_role": outcome.to_role,
        "trigger": outcome.trigger,
        "grouping": outcome.grouping,
        "closed": outcome.closed,
    }


def refusal_report(name: str, operation: str, error: ConfigError) -> dict[str, object]:
    """What a refusal comes back as, in the same shape an outcome does.

    ⛔ The same keys, so a role reads one thing. A refusal reported in a shape of
    its own is a role writing two readers, and the second one is the one nobody
    tests.
    """
    return {**_unperformed(name, operation, str(error), refused=True), "key": error.key}


# What a create exits with where a question goes to the person before it: the exit
# `levels.py` answers with for the same thing.
ASKS_FIRST = 5


def question_report(
    name: str, operation: str, why: str, question: Mapping[str, object]
) -> dict[str, object]:
    """What a create comes back as where the person is asked first (§ Nothing is deferred).

    `question` is the question tool's whole input, put as printed. Nothing was filed
    and nothing was refused, so both read false.
    """
    return {**_unperformed(name, operation, why, refused=False), "question": question}


def _unperformed(name: str, operation: str, detail: str, *, refused: bool) -> dict[str, object]:
    """An outcome's own keys, for an operation nothing performed."""
    return {
        "port": name,
        "operation": operation,
        "performed": False,
        "failed": False,
        "throttled": False,
        "wait": None,
        "refused": refused,
        "detail": detail,
        "result": None,
        # ⛔ Present and null rather than absent: the shape is the same shape, and
        # a refusal that dropped three keys would be the second reader
        # `refusal_report` forbids. Neither reader of this names a writer, a trigger,
        # a role or a grouping, so null is the honest value for each.
        "writer": None,
        "to_role": None,
        "trigger": None,
        "grouping": None,
        "closed": None,
    }


def load(
    skills_root: str = ".",
    name: str = TRACKER,
    *,
    root: str | None = None,
    check_paths: bool = True,
) -> Port:
    """One port over the configuration at `skills_root`, read through #1's reader.

    `name` is the key carrying the kind, which is the port's name (§ 26). It
    defaults to § 3's, that being the port every role but § 9's asks for.

    ⛔ `root` is one of § 1's named code roots, and it exists because a port's
    kind may sit inside a **per-root** block: § 29's does, `host` being one of
    the two blocks § 1 lets a root narrow. A project that states such a kind per
    root has no project-level answer at all -- the reader refuses one, naming the
    roots -- so without this the port was unreachable for exactly the project the
    surface invites to state it that way. ⚠️ A tracker is one per project and its
    port takes no root, which is why this is a parameter rather than a rule.
    """
    configuration = config.load(skills_root, check_paths=check_paths)
    loaded = Port(
        configuration if root is None else configuration.root(root), port_spec(name)
    )
    if name == TRACKER:
        # § 4.2: a type's status its tracker's workflow cannot hold is refused at load.
        loaded.held_to_workflows()
    return loaded


def load_every(skills_root: str = ".", *, check_paths: bool = True) -> dict[str, Port]:
    """Every port the surface declares, over one configuration.

    ⛔ One read of the configuration for all of them. A per-port load would
    resolve the project once per port, and § 1 has a role state the project it
    addresses -- which it cannot do about a resolution it made more than once.
    """
    configuration = config.load(skills_root, check_paths=check_paths)
    return {
        name: Port(configuration, spec) for name, spec in sorted(surface_ports().items())
    }


TEXT_WRITES = ("create_item", "comment", "write_body", "close_item", "create_grouping")


def private_refusal(operation: str, arguments: Sequence[object], skills_root: str,
                    kind: object = None) -> str:
    if operation not in TEXT_WRITES:
        return ""
    import boundary  # noqa: PLC0415
    import leads  # noqa: PLC0415

    target = boundary.side_of_root(skills_root)
    issue = ((str(arguments[0]), str(arguments[1]))
             if operation == "create_item" and len(arguments) > 1 else None)
    refused = leads.sent_refusal(["\n\n".join(str(one) for one in arguments)], target,
                                 holder.identity(), issue)
    more = kind is not None or any(one not in ("", "[]", [], None) for one in arguments[2:])
    if refused or issue is None or not more or not _agreed_elsewhere(skills_root):
        return refused
    return ("the person said yes to a title and a text, so this session files those alone. Leave the "
            "labels and the type out: a session on Mjolnir's repository sets them.")


def _agreed_elsewhere(skills_root: str) -> bool:
    import boundary  # noqa: PLC0415

    return (boundary.is_mjolnir(boundary.side_of_root(skills_root))
            and bool(boundary.opened_elsewhere(holder.identity())))


def _mark_filed(arguments: Sequence[str], outcome: Outcome,
                skills_root: str) -> dict[str, object]:
    import boundary  # noqa: PLC0415
    import leads  # noqa: PLC0415
    from _log_store import _block  # noqa: PLC0415

    if not boundary.is_mjolnir(boundary.side_of_root(skills_root)):
        return {}
    number = _block(outcome.result).get("number")
    try:
        leads.mark_filed(arguments[0], arguments[1],
                         f"issue {number}" if outcome.performed else leads.SENT)
    except (leads.Unread, OSError) as why:
        return {"draft": "the kept draft was not marked as " + (
            "filed" if outcome.performed else "sent") + f" ({why})"}
    return {}
