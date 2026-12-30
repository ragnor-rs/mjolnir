from __future__ import annotations

import fnmatch
import re
import sys
import textwrap
from pathlib import Path
from typing import Iterator, Sequence, TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _values import (  # noqa: E402
    Block, ConfigError, Facts, Value, _parsed_yaml, _yaml, as_value,
)

HEADING = re.compile(r"^#{2,}\s+(?P<title>.+?)\s*$")


# What this module and `config.py` read off a surface, kept per surface text: each
# is read once per question and the surface does not change within a run. ⚠️
# Bounded, so a suite planting surfaces does not keep them all.
_REMEMBERED = 4
_PATHS_REMEMBERED = 4096
_T = TypeVar("_T")
_FENCES: dict[str, tuple[tuple[str, str], ...]] = {}
_WALKS: dict[str, tuple[tuple[str, str], ...]] = {}
_SHAPES: dict[str, tuple[frozenset[str], frozenset[str]]] = {}


def _remember(cache: dict[str, _T], key: str, value: _T, most: int = _REMEMBERED) -> _T:
    """`value`, kept in `cache` under `key`, the oldest entry dropped past the bound."""
    while len(cache) >= most:
        del cache[next(iter(cache))]
    cache[key] = value
    return value


def _fences(surface_text: str) -> tuple[tuple[str, str], ...]:
    """Each fenced block, paired with the heading it sits under.

    The heading travels with the block so a refusal can cite the section that
    states the rule -- ``host.checks: required -- marked `# required` under
    § 2. Code host`` -- instead of carrying a gloss of its own. A gloss in this
    module would be a paraphrase of the surface, which is the shape nothing can
    hold to it.
    """
    if surface_text in _FENCES:
        return _FENCES[surface_text]
    out: list[tuple[str, str]] = []
    heading = ""
    block: list[str] = []
    fence: str | None = None
    for line in surface_text.splitlines():
        if fence is not None:
            if line.startswith("```"):
                if fence == "yaml":
                    out.append((heading, "\n".join(block)))
                block, fence = [], None
            elif fence == "yaml":
                block.append(line)
            # A fence of any other language is skipped entirely rather than
            # merely not yielded: a `markdown` example containing a `##` line
            # would otherwise be read as a heading and mis-cite the section of
            # every refusal after it.
            continue
        if line.startswith("```"):
            fence = line[3:].strip() or "(bare)"
            continue
        titled = HEADING.match(line)
        if titled:
            heading = titled.group("title").strip()
    return _remember(_FENCES, surface_text, tuple(out))


def _get(data: Value, path: str, default: Value = None) -> Value:
    node = data
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node


# § 4.8's keys on one grouping, read off the surface's own single-form fence
# rather than listed here -- ⛔ the division `per_root` already has one section
# over: a key added to that fence is accepted on a named grouping with no edit
# in this module, and a literal here would be a second statement of the fence
# free to disagree with it.
def _grouping_keys(facts: Facts) -> list[str]:
    """Every key § 4.8's single form declares, relative to the facet.

    ⛔ A child with children of its own is a *named grouping* out of the
    collection fence rather than a key, and is dropped: left in, the example
    names in that fence would become keys every project's grouping may carry,
    which is the fence read as a vocabulary instead of as an illustration.
    """
    prefix = f"{GROUPING_KEY}."
    declared = [
        path[len(prefix):] for path in facts.get("declared") or () if path.startswith(prefix)
    ]
    entries = {path.partition(".")[0] for path in declared if "." in path}
    return sorted({path for path in declared if "." not in path} - entries)


def _groupings(data: Block, facts: Facts) -> tuple[dict[str, Block], bool]:
    """§ 4.8's groupings: (name -> block, whether it is the collection).

    The single form resolves to one entry under `ONE_GROUPING`, so everything
    downstream reads one shape and the two forms differ in this function alone --
    which is `_code_roots`' division two facets over, taken for the same reason.
    """
    stated = _get(data, GROUPING_KEY)
    if not isinstance(stated, dict) or not stated:
        # Whether the facet is written at all is answered by the caller, which
        # is where the refusal can name both forms. A shape that is neither
        # reads as absent here rather than being half-resolved.
        return {}, False

    # ⛔ A `carrier` at the top is the single form, and that is the whole test:
    # the surface says so, and it is why a named grouping may not be called
    # `carrier`. ⚠️ Such an entry is read as the single form and refused by the
    # alternation on that very key, which names the same path this function
    # would have -- so the refusal is the configuration's own key either way.
    if "carrier" in stated:
        return {ONE_GROUPING: stated}, False

    known = _grouping_keys(facts)
    groupings: dict[str, Block] = {}
    for name, entry in stated.items():
        at = f"{GROUPING_KEY}.{name}"
        if not isinstance(entry, dict):
            raise ConfigError(
                at,
                f"is {type(entry).__name__}, and a named grouping is a block "
                "carrying the keys § 4.8's single form shows. A project with one "
                "grouping writes that block itself, with `carrier` at the top.",
            )
        unknown = sorted(set(entry) - set(known))
        if unknown:
            raise ConfigError(
                f"{at}.{unknown[0]}",
                "is not a key a grouping carries. The surface shows "
                f"{' and '.join(f'`{k}`' for k in known)}, and a key beside those "
                "would be a per-grouping fact nothing reads (§ 4.8).",
            )
        groupings[name] = entry

    # ⛔ Two groupings of one `kind` are accepted, and that is § 4.8's own
    # argument rather than a gap here: a project with two versions is the case
    # `kind`-as-a-value exists to hold, and refusing it would make the single
    # reason the surface gives for the shape false. ⚠️ Nothing addresses a
    # grouping by kind -- `grouping()` takes a name and refuses an unnamed ask
    # where several are carried -- so there is no lookup for a uniqueness rule
    # to protect.
    return groupings, True


# § 4.8's facet, and the key its single form resolves under. ⛔ Two names rather
# than one: the facet's path and the name a report gives the one grouping of a
# project that has one are separate facts, and a rule reading one of them where
# it means the other is what keeping them apart is for. ⚠️ `ONE_GROUPING` is derived from the path exactly as `ONE_ROOT` is from
# § 1's, because it *is* the key's own last segment and a literal beside it would
# be free to disagree with the path a refusal names.
GROUPING_KEY = "work_item.grouping"
ONE_GROUPING = GROUPING_KEY.rpartition(".")[2]


def _loaded(text: str) -> Value:
    """One YAML document as a `Value`, a parser error left to propagate as PyYAML raises it.

    A document holding what no configuration carries -- a `!!binary`, a `!!set` -- is the
    reader's refusal, raised as the reader raises it, so a verb reports it the way it reports
    every other refusal rather than ending in a traceback.
    """
    loaded = _parsed_yaml(text)
    try:
        return as_value(loaded)
    except ValueError as error:
        raise ConfigError("the YAML", f"holds a value no configuration carries -- {error}") from None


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
    "verify.smoke":
        "each key is a deploy target's own name (§ 33) that `verify.identity` "
        "judges on, so the smoke test is asked once per target rather than once "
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


_NORMALIZED: dict[str, str] = {}


def normalized(path: str) -> str:
    """One declared path with each project-chosen segment replaced by `*`.

    ⛔ Applied to the path's own *prefix* at each segment rather than to the
    whole: `roots.code.app.command_roots.api-service.path` has two chosen names
    at different depths, and a pattern matched against the full path could only
    reach the outermost.
    """
    if path in _NORMALIZED:
        return _NORMALIZED[path]
    out: list[str] = []
    for segment in path.split("."):
        prefix = ".".join(out)
        out.append(
            "*" if any(fnmatch.fnmatch(prefix, known) for known in COLLECTIONS)
            else segment
        )
    return _remember(_NORMALIZED, path, ".".join(out), _PATHS_REMEMBERED)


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


def walk(surface_text: str) -> tuple[tuple[str, str], ...]:
    """Every `(the normalized path, the section it is stated under)` in file order.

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
    if surface_text in _WALKS:
        return _WALKS[surface_text]
    found: list[tuple[str, str]] = []
    for heading, block in _fences(surface_text):
        stack: list[tuple[int, str]] = []
        for line in block.splitlines():
            entry = ENTRY_LINE.match(line)
            if entry:
                indent = len(entry.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                path = ".".join([key for _, key in stack] + [entry.group("key")])
                found.append((normalized(path), heading))
                continue
            key = KEY_LINE.match(line)
            if key:
                indent = len(key.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                stack.append((indent, key.group("key")))
                found.append((normalized(".".join(name for _, name in stack)), heading))
    return _remember(_WALKS, surface_text, tuple(found))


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
    for _heading, block in _fences(surface_text):
        for line in block.splitlines():
            found = TOP_LEVEL.match(line)
            if found and found.group("key") not in seen:
                seen.append(found.group("key"))
    return seen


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
    _yaml()
    import yaml  # noqa: PLC0415 -- present, which `_yaml` has just established

    head: set[str] = set()
    tail: set[str] = set()
    for _heading, block in _fences(surface_text):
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


def undeclared(surface_text: str, data: Value, facts: Facts) -> list[str]:
    """Every key `data` carries that the surface declares nowhere, at any depth.

    ⛔ Reported, never refused, and what answers for a key no fence states at its
    own path is that section's table -- performed by `known` below and stated
    nowhere else. The paths come back in the configuration's own spelling, a list
    entry by its index, so the report names the key a person would edit.
    """
    head, tail = declared_shapes(surface_text)
    patterns = _collection_patterns()
    per_root = set(facts.get("per_root") or ())
    single_grouping = set(_grouping_keys(facts))
    # Whether § 4.8's facet is the collection is the reader's own test, and
    # only then is a block under it a named grouping: in the single form a
    # block whose keys merely match the single form's is a stray.
    try:
        named_groupings = isinstance(data, dict) and _groupings(data, facts)[1]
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
