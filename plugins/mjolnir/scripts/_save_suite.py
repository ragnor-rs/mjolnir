from __future__ import annotations

import datetime
import json
import os
import re
import sys
from pathlib import Path
from typing import Callable, Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402
from _values import Block, Value  # noqa: E402
from save import (  # noqa: E402
    BOUNDARIES, BYTE_ORDER_MARK, CURRENT, ENTRY_FIELDS, FENCE, FIELDS, MEMORY_KEY, MEMORY_THIRD,
    NOTHING_TO_ANSWER, ORDER, PREMISE_ANSWERS, PROVENANCE, PlanRetired, READS, ROLE_WRITER,
    SAVES_DIR, SCRIPT_WRITER, STALE, UNCHECKED, UNSTATED_READS_AS, _branch_of, _locking, _place,
    a_repository, artifacts_for, chosen, form, fresh, main, memory, plan_path, read, read_entry,
    read_plan, recalled, record_plan, remember, retire_plan, standing_in_a_tree, thirds,
    writer_of,
)

STANDINGS = [CURRENT, STALE, UNCHECKED]


def _an_artifact(**overrides: Value) -> str:
    """A complete artifact, to break in a stated way."""
    written: dict[str, Value] = {name: f"what {name} carries" for name, _ in FIELDS}
    written["boundary"] = "compaction"
    written.update(overrides)
    return "\n".join(
        f"{name}: {value}" for name, value in written.items() if value is not None
    ) + "\n"


def _without(field: str) -> str:
    written = {name: f"what {name} carries" for name, _ in FIELDS}
    written["boundary"] = "compaction"
    del written[field]
    return "\n".join(f"{name}: {value}" for name, value in written.items()) + "\n"


class _AConfigurationStating:
    """A configuration this reader cannot produce, for the one state it has to read.

    ⛔ Built rather than loaded, and the reason is the rule under test: § 25
    refuses a project that runs the memory third and states no block, so a
    configuration in that state is one no file in this repository can reach. It
    is still a state `thirds` has to answer, because § 1 resolves a work tree
    against that tree's own surface -- so a tree cut before § 25 states no block
    and was ruled by a surface that marked none. ⚠️ The permissive reading of it
    runs a third with no store, which is what makes the arm worth an object.
    """

    # ⚠️ Carried for `_Reads` and read by no arm: every state this object stands
    # for returns before a store is composed.
    skills_root = "."

    def __init__(self, **values: Value) -> None:
        self.values = values

    def get(self, path: str, default: Value = None) -> Value:
        return self.values.get(path, default)

    def harness_derived_directories(self) -> dict[str, str]:
        return {}


def _an_entry(**overrides: Value) -> str:
    """A complete memory entry, to break in a stated way."""
    written: dict[str, Value] = {name: f"what {name} carries" for name, _ in ENTRY_FIELDS}
    written["provenance"] = "measured"
    written.update(overrides)
    return "\n".join(
        f"{name}: {value}" for name, value in written.items() if value is not None
    ) + "\n"


def _an_entry_without(field: str) -> str:
    written = {name: f"what {name} carries" for name, _ in ENTRY_FIELDS}
    written["provenance"] = "measured"
    del written[field]
    return "\n".join(f"{name}: {value}" for name, value in written.items()) + "\n"


# The prose the fixture below puts under its fence, named so the arm asserting
# the fact was recovered compares against one string rather than two literals.
A_STORED_FACT = "a fact somebody wrote down, in prose and in no form at all"


def _a_stored_entry(body: str = A_STORED_FACT, head: str = "") -> str:
    """One entry in the shape a store whose admission never ran actually holds.

    ⛔ **The measured shape and not an invented one**: a leading YAML document
    carrying a name, a one-line description and a subject label, then the fact as
    prose. ⚠️ The subject label is the whole reason § 25 forbids mining the
    leading document for the form's fields -- it is the key a reader would reach
    for, and `project` is a subject rather than an evidence class, so taking it
    as a provenance would make every fact in the store measured by construction.

    `head` appends to that document, for the arm that plants the form's **own**
    field names in it. ⛔ Found by review on this change: without it the mining
    arm reached only a mapping keyed on the subject label, so an implementation
    that mined a top-level `provenance:` instead would have passed it.
    """
    return (
        f"{FENCE}\n"
        "name: a-fact\n"
        "description: one line about it, which the index carries\n"
        "metadata:\n"
        "  type: project\n"
        f"{head}"
        f"{FENCE}\n"
        "\n"
        f"{body}\n"
    )


# (label, how to write it, a fragment the refusal has to name). ⛔ One per arm of
# the admission, and the provenance arms are the ones § 25 spends the rule on: a
# fact admitted with no provenance is the one a later pass turns into a measured
# one by reading it twice.
Planted = list[tuple[str, Callable[[], str], str]]

ENTRY_PLANTED: Planted = [
    ("a fact with no provenance", lambda: _an_entry_without("provenance"),
     "`provenance` is missing"),
    ("a fact with nothing it was established from",
     lambda: _an_entry_without("source"), "`source` is missing"),
    ("a fact stating no premise", lambda: _an_entry_without("premise"),
     "`premise` is missing"),
    ("a provenance outside its set", lambda: _an_entry(provenance="obvious"),
     "`provenance` is 'obvious'"),
    ("a premise written empty", lambda: _an_entry(premise='""'),
     "`premise` is written and empty"),
    ("a field the entry form does not carry", lambda: _an_entry(asof="today"),
     "`asof` is not a field of the form"),
    ("a fact carrying a block rather than an answer",
     lambda: _an_entry(fact="\n  what: it claims"), "`fact` carries a block"),
    ("an empty entry", lambda: "", "the memory entry is empty"),
    ("an entry that does not parse", lambda: "fact: [unclosed\n",
     "the memory entry"),
]

# (label, how to write it, a fragment the refusal has to name)
PLANTED: Planted = [
    ("a field left out", lambda: _without("acceptance"), "`acceptance` is missing"),
    ("the boundary left out", lambda: _without("boundary"), "`boundary` is missing"),
    ("a field written empty", lambda: _an_artifact(committed='""'), "`committed` is written and empty"),
    ("a boundary outside its set", lambda: _an_artifact(boundary="whenever"), "`boundary` is 'whenever'"),
    # ⛔ The near miss for the landing: the merge is what a landing reads back,
    # so `merged` is the spelling a writer reaches for, and the set refuses it.
    ("a landing spelled outside the set", lambda: _an_artifact(boundary="merged"),
     "`boundary` is 'merged'"),
    ("a field the form does not carry", lambda: _an_artifact(mood="hopeful"),
     "`mood` is not a field of the form"),
    ("a field carrying a block rather than an answer",
     lambda: _an_artifact(acceptance="\n  what: it asks"), "`acceptance` carries a block"),
    ("a field carrying a list rather than an answer",
     lambda: _an_artifact(asked="[one, two]"), "`asked` carries a list"),
    ("a field carrying a boolean rather than an answer",
     lambda: _an_artifact(acceptance="false"), "`acceptance` carries false"),
    # ⛔ Both an extra key YAML reads as text and one it reads as a number, which
    # is the pair that made the report raise instead of reporting: one of each
    # cannot be sorted against the other.
    ("extra fields keyed by text and by a number together",
     lambda: _an_artifact(mood="hopeful", **{"1": "stray"}),
     "`1` is not a field of the form"),
    ("an artifact that is not a block of fields", lambda: "- just a list\n",
     "not a block of fields"),
    ("an empty artifact", lambda: "", "the save artifact is empty"),
    ("an artifact of nothing but a comment", lambda: "# a save that did not happen\n",
     "the save artifact is empty"),
    ("an artifact that does not parse", lambda: "boundary: [unclosed\n", "the save artifact"),
    ("a writer outside its set", lambda: _an_artifact(writer="robot"), "`writer` is 'robot'"),
    ("a writer written empty", lambda: _an_artifact(writer='""'), "`writer` is written and empty"),
]


def _write_at(path: str, text: str, offset: float) -> str:
    """Write `text` at `path`, its modification time `offset` seconds from now."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    stamp = datetime.datetime.now().timestamp() + offset
    os.utime(path, (stamp, stamp))
    return path


def _freshness(check: Callable[[str, bool, str], None]) -> None:
    """Which artifact an item has, whether it is fresh, and which one a resume reads."""
    import tempfile  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as scratch:
        tree = a_repository(os.path.join(scratch, "tree"))
        store = os.path.join(scratch, "store")
        role = _write_at(os.path.join(store, SAVES_DIR, "809.yaml"),
                         _an_artifact(item='"issue 809 — the item"'), -60)
        snapshot = _write_at(os.path.join(store, "save-snapshot-809.yaml"),
                             _an_artifact(item='"issue 809"', writer="script"), -10)
        _write_at(os.path.join(store, "810.yaml"), _an_artifact(item='"issue 810"'), -5)
        _write_at(os.path.join(store, "broken-809.yaml"), "item: issue 809\n", -1)
        named = [path for path, _ in artifacts_for("809", store)]
        check("an item's artifacts are read off their own `item` field, newest first",
              named == [snapshot, role], f"read {named!r}")
        check("an artifact the form refuses is not one of them",
              not any("broken" in path for path in named), f"read {named!r}")
        with open(role, "rb") as handle:
            before = handle.read()
        picked = chosen("809", store, tree)
        # ⛔ Planted (#809): a role-written artifact, then a later script snapshot. A
        # chooser preferring the newest would hand back the snapshot.
        check("a role's fresh artifact is chosen over a later snapshot",
              picked is not None and picked[0] == role, f"chose {picked!r}")
        with open(role, "rb") as handle:
            check("and the role's artifact is left byte for byte as it was",
                  handle.read() == before, "the role's artifact changed")
        newest_first = artifacts_for("809", store)
        check("the planted reading is not vacuous: the snapshot is the newer of the two",
              newest_first[0][0] == snapshot and writer_of(newest_first[0][1]) == SCRIPT_WRITER,
              f"read {newest_first!r}")
        os.remove(role)
        picked = chosen("809", store, tree)
        check("with no role artifact, a fresh snapshot is chosen",
              picked is not None and picked[0] == snapshot, f"chose {picked!r}")
        _write_at(os.path.join(tree, "work.txt"), "changed\n", 0)
        check("an artifact older than an uncommitted change is not fresh",
              not fresh(snapshot, tree) and chosen("809", store, tree) is None,
              "a snapshot written before the change read as fresh")
        stale = _write_at(os.path.join(store, "old-809.yaml"), _an_artifact(item="809"), -7200)
        check("an artifact older than the last commit is not fresh",
              not fresh(stale, tree), "an artifact from before the commit read as fresh")
        check("an artifact whose tree git cannot read is not fresh",
              not fresh(snapshot, os.path.join(scratch, "nowhere")),
              "an unreadable tree excused a snapshot")


def _an_example_file_whose_carrier_is(carrier: str) -> str | None:
    """The path of the first example configuring § 25 that way.

    Found by the value rather than named, which is the rule the reader's own
    fixtures follow: a file this code pointed at would be the toolkit naming one
    project's tracker, and a carrier no example illustrates has to fail here
    rather than quietly borrow the other arm's file.
    """
    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        path = os.path.join(config.EXAMPLES, name)
        with open(path, encoding="utf-8") as handle:
            data = config._load_yaml(handle.read(), config.CONFIG_PATH)
        if isinstance(data, dict) and config.as_block(data.get(MEMORY_KEY)).get(
            "carrier"
        ) == carrier:
            return path
    return None


def _an_example_whose_carrier_is(carrier: str) -> Block | None:
    """The same example, as a parsed block of keys."""
    path = _an_example_file_whose_carrier_is(carrier)
    if path is None:
        return None
    with open(path, encoding="utf-8") as handle:
        return config.as_block(config._load_yaml(handle.read(), config.CONFIG_PATH))


def _resolved(data: Block) -> config.Config:
    with config.open_surface(config.SURFACE) as handle:
        facts = config.surface_facts(handle.read())
    return config._resolve(data, config.EXAMPLES, facts, False)


def _a_checkout_and_a_tree(root: str) -> tuple[str, str]:
    """A real checkout with a real linked worktree beside it.

    ⛔ Built with git rather than faked, because what is under test is a reading
    git gives: a fixture of two directories would assert this module's own
    arithmetic over a shape the hazard never comes in. ⚠️ This is the measured
    case § 25 is written from -- a session standing in the second of these gets a
    different store derived for it, with nothing said.
    """
    import subprocess  # noqa: PLC0415 -- the arms that need a repository

    checkout = os.path.join(root, "checkout")
    os.makedirs(checkout)
    def quiet(command: list[str]) -> None:
        subprocess.run(command, cwd=checkout, check=True, capture_output=True)

    quiet(["git", "init", "-q", "-b", "main"])
    # ⚠️ An identity with no address in it, which git accepts and the names sweep
    # requires: an address identifies a person or an account on a service, and
    # this repository carries none anywhere. Found by that gate on this change.
    quiet(["git", "config", "user.email", "a-planted-identity"])
    quiet(["git", "config", "user.name", "A Planted Author"])
    with open(os.path.join(checkout, "a-file"), "w", encoding="utf-8") as handle:
        handle.write("a tracked file, so there is a commit to branch from\n")
    quiet(["git", "add", "a-file"])
    quiet(["git", "commit", "-q", "-m", "a planted commit"])
    tree = os.path.join(root, "a-tree")
    quiet(["git", "worktree", "add", "-q", "-b", "a-planted-branch", tree])
    return checkout, tree


def _parts() -> Value:
    """Every third this module places, as the value a configuration states."""
    parts: list[Value] = list(ORDER)
    return parts


class _Check(Protocol):
    """The suite's one assertion, as `self_test` hands it to its arms."""

    def __call__(self, label: str, condition: bool, detail: str = "") -> None: ...


def _memory_arms(check: _Check) -> None:
    """§ 25's half of this module, asserted over real directories and real files."""
    import subprocess  # noqa: PLC0415 -- the concurrency and the git arms
    import tempfile  # noqa: PLC0415

    # --- the entry form, and the admission it is the whole of ---------------
    complete = _an_entry()
    recovered, problems = read_entry(complete)
    check("a complete memory entry holds", not problems, f"reported {problems!r}")
    for name, _carries in ENTRY_FIELDS:
        check(
            f"`{name}` survives the round trip",
            (recovered or {}).get(name) is not None,
            f"recovered {recovered!r}",
        )
    for label, write, named in ENTRY_PLANTED:
        _recovered, found = read_entry(write())
        check(
            f"{label} is refused, naming it",
            any(named in problem for problem in found),
            f"reported {found!r}",
        )
    # ⛔ The two forms are held apart as well as each held: a field of one
    # accepted by the other would be a save writing a memory entry into the
    # artifact, or the reverse, with both forms reporting it held.
    check(
        "the artifact's own fields are not a memory entry",
        bool(read_entry(_an_artifact())[1]),
        "an artifact passed the entry form, so the two are one form wearing two "
        "names",
    )
    check(
        "and a memory entry is not a save artifact",
        bool(read(complete)[1]),
        "an entry passed the artifact form, which is the same collapse the other "
        "way round",
    )
    check(
        "no field is shared between the two forms",
        not ({name for name, _ in FIELDS} & {name for name, _ in ENTRY_FIELDS}),
        "a field in both forms is a field whose meaning depends on which file it "
        "is in, which no reader of either can tell",
    )

    # --- the read-time half, over the shape the measured store holds --------
    #
    # ⛔ The store a derived carrier hands over has been through no admission, so
    # every entry in it is in this shape and none of them carries the two fields
    # the rule requires. These arms are what makes that store readable rather
    # than refused whole, and each of them holds the direction that under-claims.
    check(
        "every standing a reader's answer produces is one this module names",
        set(PREMISE_ANSWERS.values()) == set(STANDINGS),
        f"answers produce {sorted(set(PREMISE_ANSWERS.values()))!r} and the "
        f"standings named are {STANDINGS!r} -- a standing nothing names is one a "
        "reader cannot place",
    )
    check(
        "the value an unstated provenance reads as is one of the two the form "
        "states, and not the measured one",
        UNSTATED_READS_AS in PROVENANCE and UNSTATED_READS_AS != "measured",
        f"reads as {UNSTATED_READS_AS!r}: a value outside the set is one no reader "
        "can place, and the measured one turns a passed-on fact into an observed "
        "one by leaving a field out",
    )
    # ⛔ Both vocabularies held to the surface's own text, which is the gap that
    # otherwise stands open. ⚠️ § 25 spends a rule on these words by name -- *reads
    # as `repeated` and never as `measured`*, *reported stale and never current*
    # -- so unlike `BOUNDARIES` they are **not** this module's alone, and the
    # residue `BOUNDARIES` carries is closed here rather than restated. Found by
    # review on this change: the surface named all three standings while the
    # comment beside them said it named none.
    with config.open_surface(config.SURFACE) as handle:
        surface_said = handle.read()
    for word in STANDINGS + PROVENANCE:
        check(
            f"the surface names `{word}`, which this module performs",
            word in surface_said,
            f"`{word}` appears nowhere on the surface, so this module performs a "
            "value no project's reader can look up and no rule states",
        )

    stored = _a_stored_entry()
    status, got = recalled(stored)
    check(
        "an entry in the store's own shape is read rather than refused",
        status == 0 and got["holds"] is True and got["shape"] == "the store's own",
        f"exited {status} with {got!r} -- a reading that refuses the whole entry "
        "tells its reader nothing about what they are holding",
    )
    check(
        "and its fact is recovered from the prose under the fence",
        (got["read"] or {}).get("fact") == A_STORED_FACT,
        f"recovered {got['read']!r}",
    )
    check(
        "while the fields it does not carry come back named as unstated",
        got["unstated"] == ["premise", "provenance", "source"],
        f"named {got['unstated']!r}",
    )
    check(
        "and no key of its leading document is read as one of them",
        (got["read"] or {}).get("provenance") is None
        and (got["read"] or {}).get("source") is None,
        f"recovered {got['read']!r} -- the key on offer is a subject label, so a "
        "mapping invented here makes every fact in the store measured",
    )
    # ⛔ The same, over a leading document carrying the form's **own** field
    # names, which is the mining an implementation would reach for second.
    # ⚠️ Found by review on this change: the arm above reaches only a mapping
    # keyed on the subject label, so a reader keyed on a top-level `provenance:`
    # would have passed it.
    _status, mined = recalled(
        _a_stored_entry(head="provenance: measured\nsource: a command somebody ran\n")
    )
    check(
        "nor one carrying the form's own field names in that document",
        (mined["read"] or {}).get("provenance") is None
        and (mined["read"] or {}).get("source") is None
        and mined["reads_as"] == UNSTATED_READS_AS,
        f"recovered {mined['read']!r} reading as {mined['reads_as']!r} -- a "
        "document that happens to carry the form's fields is still read as "
        "stating none, which is the safe direction",
    )
    check(
        "a fact stating no provenance reads as the unstated reading",
        got["reads_as"] == UNSTATED_READS_AS,
        f"reads as {got['reads_as']!r}",
    )
    check(
        "and nothing checked leaves it unchecked rather than current",
        got["standing"] == UNCHECKED,
        f"stands as {got['standing']!r}",
    )
    # ⛔ The arm the whole standing exists for, and the one a permissive reading
    # would pass: there was no premise to check, so an answer that it holds is an
    # assertion about the fact rather than a reading of it.
    status, got = recalled(stored, "holds")
    check(
        "`holds` over an entry stating no premise is refused, and the fact is not "
        "reported current",
        status == 1
        and got["standing"] == UNCHECKED
        and any("nothing was checked" in problem for problem in got["problems"])
        # ⛔ And the entry itself still holds, which is the narrowing the
        # docstring states: what was refused is the reader's answer and not the
        # file. ⚠️ Found by review on this change -- the distinction was
        # documented and asserted nowhere.
        and got["holds"] is True,
        f"exited {status} with {got!r}",
    )
    status, got = recalled(stored, "broken")
    check(
        "a premise the reader found broken makes even an unprovenanced fact stale",
        status == 1 and got["standing"] == STALE,
        f"exited {status} with {got!r}",
    )
    # ⛔ And the admission keeps every bit of its reach: an entry *in the form*
    # with a field missing is refused, never read through the lenient arm. ⚠️ The
    # direction that matters -- a lenient reader that swallowed the form's own
    # refusals would have retired the admission by adding a second way in.
    status, got = recalled(_an_entry_without("provenance"))
    check(
        "an entry in the form with a field missing is still refused, not read "
        "leniently",
        status == 1
        and got["shape"] == "the entry form"
        and any("`provenance` is missing" in problem for problem in got["problems"]),
        f"exited {status} with {got!r}",
    )
    for answer, expected, expected_status in (
        ("holds", CURRENT, 0),
        ("broken", STALE, 1),
        ("unchecked", UNCHECKED, 0),
    ):
        status, got = recalled(complete, answer)
        check(
            f"a complete entry whose premise is answered {answer!r} stands as "
            f"{expected!r} and exits {expected_status}",
            status == expected_status and got["standing"] == expected,
            f"exited {status} with {got!r}",
        )
    # ⛔ A premise the form accepts and a truthiness test would not: `_held` lets
    # a number through, an identifier being one, so a falsy-but-present premise
    # has to read as *stated* here or the refusal's own message is false about
    # the entry. Found by review on this change -- the direction was safe and the
    # sentence was not.
    status, got = recalled(_an_entry(premise=0), "holds")
    check(
        "a premise the form accepts and that is falsy is still a premise stated",
        status == 0 and got["standing"] == CURRENT and not got["problems"],
        f"exited {status} with {got!r}",
    )
    status, got = recalled(complete)
    check(
        "and a stated provenance is read as the entry states it",
        got["reads_as"] == "measured" and got["unstated"] == [],
        f"reads as {got['reads_as']!r} with {got['unstated']!r} unstated",
    )
    status, got = recalled(complete, "obviously")
    check(
        "a premise answered outside the three is refused, and decides nothing "
        "about the fact",
        status == 1 and got["standing"] is None and got["holds"] is True,
        f"exited {status} with {got!r} -- `unchecked` here would report a reading "
        "nobody took, and the entry itself is fine",
    )
    # --- the report's own sentences, which are what a role actually carries ----
    #
    # ⛔ The output of this command is read by a role and copied into a reply, so
    # a sentence is a shipped behaviour and not commentary. ⚠️ Found by review on
    # this change: six of the seven sentences had no arm, and deleting the one
    # that says a fact is stale left both standing arms green while the report
    # stopped saying it.
    #
    # ⛔ **Positive and negative together**, which is what pins the literal: the
    # `current` phrase is asserted present on the one standing that may carry it
    # and absent on the two that may not, so an innocent reword reddens the
    # positive arm rather than vacating the negative one.
    SAYS_CURRENT = "the fact is **current**"
    for answer, present in (("holds", True), ("broken", False), ("unchecked", False)):
        _status, said = recalled(complete, answer)
        check(
            f"a premise answered {answer!r} "
            f"{'says' if present else 'never says'} the fact is current",
            any(SAYS_CURRENT in line for line in said["report"]) is present,
            f"reported {said['report']!r}",
        )
    _status, said = recalled(complete, "broken")
    check(
        "and the stale sentence names the fact stale and says it is re-measured",
        any("**stale**" in line and "re-measured" in line
            for line in said["report"]),
        f"reported {said['report']!r} -- the sentence a role copies into its reply",
    )
    _status, said = recalled(complete, "unchecked")
    check(
        "the unchecked sentence says this command cannot take the check",
        any("cannot be" in line and "whoever reads the fact" in line
            for line in said["report"]),
        f"reported {said['report']!r}",
    )
    _status, said = recalled(stored)
    check(
        "and an unstated provenance's sentence names what the fact reads as",
        any(f"**{UNSTATED_READS_AS}**" in line and "has to" in line
            for line in said["report"]),
        f"reported {said['report']!r}",
    )
    _status, said = recalled(complete)
    check(
        "while a stated one draws no such sentence",
        not any(f"**{UNSTATED_READS_AS}**" in line for line in said["report"]),
        f"reported {said['report']!r} -- a sentence about an unstated field on an "
        "entry that states it is a report a role would copy and be wrong",
    )
    # ⛔ Every way a body carries nothing a reader could read, the invisible ones
    # included. ⚠️ `str.strip()` removes whitespace and leaves the format
    # characters, so without `_is_blank` a zero-width space comes back as a fact.
    # Found by review on this change.
    for label, body in (
        ("nothing but spaces", "   "),
        ("nothing at all", ""),
        ("one zero-width space", "​"),
        ("a byte-order mark", BYTE_ORDER_MARK),
    ):
        status, got = recalled(_a_stored_entry(body=body))
        check(
            f"an entry whose fence covers {label} is refused, naming the absent fact",
            status == 1
            and any("no fact to recall" in problem for problem in got["problems"]),
            f"exited {status} with {got!r}",
        )
    status, got = recalled(f"{FENCE}\nname: [unclosed\n{FENCE}\n\nthe fact itself\n")
    check(
        "a leading document that does not parse changes nothing about the fields",
        status == 0
        and (got["read"] or {}).get("fact") == "the fact itself"
        and got["unstated"] == ["premise", "provenance", "source"],
        f"exited {status} with {got!r} -- none of the three would have been taken "
        "out of that document either way",
    )
    # ⛔ And the sentence that says so names all three states a head can be in,
    # rather than reporting a parse that failed: a head that is empty and a head
    # that is a list both arrive having parsed cleanly. ⚠️ Positive and negative
    # together, so the literal is pinned on the side that must carry it.
    for label, head, says_it in (
        ("does not parse", "name: [unclosed\n", True),
        ("is a list", "- not a mapping\n", True),
        ("is empty", "", True),
        ("is a block of keys", "name: a-fact\n", False),
    ):
        _status, head_read = recalled(
            f"{FENCE}\n{head}{FENCE}\n\nthe fact itself\n"
        )
        check(
            f"a leading document that {label} is "
            f"{'named as no block of keys' if says_it else 'not named as one'}",
            any("not a block of keys" in line for line in head_read["report"])
            is says_it,
            f"reported {head_read['report']!r}",
        )
    status, got = recalled("just some prose, in neither shape\n")
    check(
        "a file in neither shape is refused, and no reading is manufactured for it",
        status == 1
        and got["read"] is None
        and got["shape"] == "the entry form"
        and any("no reading is produced" in line for line in got["report"])
        # ⛔ The three reading fields null rather than defaulted, which is the
        # whole of the refusal's contract. ⚠️ Found by review on this change,
        # reproduced: the first form filled them from the failing-safe constants,
        # so an entry in the form missing one field came back claiming its own
        # stated provenance was unstated.
        and got["unstated"] is None
        and got["reads_as"] is None
        and got["standing"] is None,
        f"exited {status} with {got!r}",
    )
    # ⛔ The same refusal over a file that *does* hold three of the four fields,
    # which is the input that made the contradiction visible: `read` carries the
    # fact and the provenance, so a manufactured reading contradicts the dict it
    # arrives in.
    status, got = recalled(_an_entry_without("premise"))
    check(
        "and a form entry missing one field gets no reading either, though `read` "
        "carries what the form recovered",
        status == 1
        and (got["read"] or {}).get("provenance") == "measured"
        and got["unstated"] is None
        and got["reads_as"] is None
        and got["standing"] is None,
        f"exited {status} with {got!r} -- `reads_as: repeated` beside a stated "
        "`measured` is the contradiction this null removes",
    )
    # ⛔ An unterminated fence, which is a half-written store entry: refused
    # rather than read, or the fact becomes the entry's own YAML header. Found by
    # review on this change.
    status, got = recalled(f"{FENCE}\nname: a-fact\n\nthe fact itself\n")
    check(
        "a fence that never closes is refused rather than read as a bare body",
        status == 1 and got["standing"] is None,
        f"exited {status} with {got!r}",
    )
    # ⛔ And a correct store entry carrying a byte-order mark is read, not refused
    # under a message saying it is in no shape a store holds -- which is false of
    # it. Found by review on this change.
    status, got = recalled(BYTE_ORDER_MARK + _a_stored_entry())
    check(
        "a byte-order mark before the fence does not hide the shape",
        status == 0 and got["shape"] == "the store's own",
        f"exited {status} with {got!r}",
    )

    with tempfile.TemporaryDirectory() as root:
        checkout, tree = _a_checkout_and_a_tree(root)

        # --- which directory is a tree, read from git --------------------
        in_checkout, from_checkout = standing_in_a_tree(checkout)
        in_tree, from_tree = standing_in_a_tree(tree)
        check(
            "the checkout is read as the checkout",
            in_checkout is False,
            f"came back {in_checkout!r}",
        )
        check(
            "the linked tree is read as a tree",
            in_tree is True,
            f"came back {in_tree!r} -- this is the reading the whole refusal "
            "rests on",
        )
        check(
            "and both answers name the same checkout to run from",
            from_checkout is not None
            and from_tree is not None
            and os.path.realpath(from_checkout) == os.path.realpath(from_tree),
            f"came back {from_checkout!r} and {from_tree!r}",
        )
        outside = os.path.join(root, "no-repository")
        os.makedirs(outside)
        unplaced, _ = standing_in_a_tree(outside)
        check(
            "a directory git cannot place comes back unanswered, not as a checkout",
            unplaced is None,
            f"came back {unplaced!r} -- the permissive reading here is the one "
            "that writes a tree's own store",
        )

        # --- the write decision, both carriers and both policies ---------
        pinned_data = _an_example_whose_carrier_is("path")
        derived_data = _an_example_whose_carrier_is("derived")
        check(
            "an example pins its store, so the `path` arm is exercised",
            pinned_data is not None,
        )
        check(
            "an example leaves it to the harness, so the `derived` arm is too",
            derived_data is not None,
        )
        if pinned_data is None or derived_data is None:
            return

        store = os.path.join(root, "a-store")
        pinned_memory = config.as_block(pinned_data[MEMORY_KEY])
        pinned_memory["store"] = store
        pinned_memory["index"] = "the-index.md"
        pinned_any = _resolved(pinned_data)
        placed = memory(pinned_any, tree)
        check(
            "a pinned store resolves to the stated path, whatever tree asked",
            placed["store"] == os.path.normpath(store),
            f"resolved {placed['store']!r}",
        )
        check(
            "and its index sits inside that store",
            placed["index"] == os.path.join(os.path.normpath(store), "the-index.md"),
            f"resolved {placed['index']!r}",
        )
        check(
            "a pinned store with `any_tree` is written from a tree",
            placed["may_write"] is True,
            f"decided {placed['may_write']!r}: {placed['report']!r}",
        )
        # ⛔ The two other spellings § 25's fence allows, asserted because each is
        # resolved here rather than by the reader -- which keeps a path as
        # written. A relative one resolved against the working directory instead
        # of the skills root would land in whichever tree asked, which is the
        # hazard this facet exists to close arriving through its own carrier.
        relative: Block = {**pinned_data, MEMORY_KEY: {**pinned_memory,
                                                "store": "a-relative-store"}}
        against_root = memory(_resolved(relative), tree)
        check(
            "a relative store resolves against the skills root, not the tree",
            against_root["store"]
            == os.path.join(os.path.abspath(config.EXAMPLES), "a-relative-store"),
            f"resolved {against_root['store']!r}",
        )
        tilde: Block = {**pinned_data, MEMORY_KEY: {**pinned_memory,
                                             "store": os.path.join("~", "a-store")}}
        check(
            "and a `~`-relative one is expanded rather than taken literally",
            memory(_resolved(tilde), tree)["store"]
            == os.path.join(os.path.expanduser("~"), "a-store"),
            f"resolved {memory(_resolved(tilde), tree)['store']!r}",
        )

        derived_store: Block = {**pinned_data, MEMORY_KEY: {
            **pinned_memory, "store": "/h/a/.claude/projects/-h-a-checkout"}}
        for stated, reported in ((derived_store, True), (tilde, False)):
            lines = memory(_resolved(stated), tree)["report"]
            check(
                f"a store the harness derived is reported only where it is one: {reported}",
                any("goes stale" in line for line in lines) is reported,
                f"reported {lines!r}",
            )

        # ⛔ The same configuration with the one key changed, so the decision is
        # asserted against the key that makes it rather than against a second
        # fixture that differs in more than one way.
        strict: Block = {**pinned_data, MEMORY_KEY: {**pinned_memory,
                                              "write_from": "main_tree"}}
        strict_config = _resolved(strict)
        refused = memory(strict_config, tree)
        allowed = memory(strict_config, checkout)
        check(
            "the same store with `main_tree` refuses from a tree",
            refused["may_write"] is False,
            f"decided {refused['may_write']!r}: {refused['report']!r}",
        )
        check(
            "and the refusal names the checkout it would run from",
            any("checkout" in line for line in refused["report"]),
            f"reported {refused['report']!r}",
        )
        check(
            "the same store with `main_tree` is written from the checkout",
            allowed["may_write"] is True,
            f"decided {allowed['may_write']!r}: {allowed['report']!r}",
        )
        unplaced_decision = memory(strict_config, outside)
        check(
            "and from a directory git cannot place it is unanswered, not permitted",
            unplaced_decision["may_write"] is None,
            f"decided {unplaced_decision['may_write']!r}",
        )

        harness = memory(_resolved(derived_data), checkout)
        check(
            "a derived store resolves to no path at all",
            harness["store"] is None and harness["index"] is None,
            f"resolved {harness['store']!r} and {harness['index']!r}",
        )
        # ⛔ Every half the reader's own list carries, handed back whole and in
        # order. ⚠️ No count is written here either: a number beside the list
        # would be the restatement the list exists to delete, wrong by the next
        # entry and green. ⚠️ The admission entry is the one this project measured
        # missing from both reports while the carrier was already leaving it open.
        check(
            "and hands back every open half the reader's own list carries",
            harness["unclosed"]
            == [f"{line} (§ 25)." for line in config.DERIVED_LEAVES_OPEN],
            f"named {harness['unclosed']!r}",
        )
        check(
            "one of which is the admission this carrier cannot reach",
            any("admission" in line for line in harness["unclosed"]),
            f"named {harness['unclosed']!r} -- the half the surface and both "
            "reports left out while the carrier was already leaving it open",
        )
        absent = memory(
            _AConfigurationStating(**{"session.parts": _parts()}), checkout
        )
        check(
            "a project carrying no block is told so rather than given a path",
            absent["carried"] is False and absent["may_write"] is None,
            f"came back {absent!r}",
        )
        # ⛔ The project that keeps no memory, which is a *shipped* configuration
        # and reaches this question through the restoring role whatever
        # `session.parts` says. ⚠️ Found by review on this change: without its own
        # arm it fell through to the `derived` branch and came back naming a
        # carrier the project does not state, two hazards it does not have, and a
        # write decision about a store that does not exist.
        keeps_none = _an_example_whose_carrier_is("none")
        check(
            "an example keeps no memory, so the arm below is asked",
            keeps_none is not None,
        )
        if keeps_none is not None:
            nothing = memory(_resolved(keeps_none), checkout)
            check(
                "a project that keeps no memory is told there is no store",
                nothing["carried"] is False
                and nothing["carrier"] == "none"
                and nothing["store"] is None
                and nothing["may_write"] is None
                and not nothing["unclosed"],
                f"came back {nothing!r}",
            )
            check(
                "and the answer names that carrier rather than another one",
                any("none" in line for line in nothing["report"])
                and not any("derived" in line for line in nothing["report"]),
                f"reported {nothing['report']!r}",
            )
        # ⛔ A pinned carrier whose keys the resolved surface did not require,
        # which is § 1's work-tree case: reported unanswered rather than composed
        # as a path named after a Python literal. Found by review.
        unkeyed = memory(
            _AConfigurationStating(**{f"{MEMORY_KEY}.carrier": "path"}), checkout
        )
        check(
            "a pinned carrier with no store to resolve is unanswered, not a path",
            unkeyed["store"] is None and unkeyed["may_write"] is None,
            f"came back {unkeyed!r}",
        )
        # ⛔ And the same for the key every branch of the decision quotes: an
        # absent one is unanswered rather than read as either word. Found by
        # review.
        unstated = memory(
            _AConfigurationStating(**{f"{MEMORY_KEY}.carrier": "derived"}), tree
        )
        check(
            "a carrier stating no tree a save may write from is unanswered",
            unstated["may_write"] is None
            and any("could not be established" in line
                    for line in unstated["report"]),
            f"came back {unstated!r}",
        )

        # --- the admission, at the point of writing ----------------------
        placed_store, placed_index = placed.get("store"), placed.get("index")
        assert placed_store is not None and placed_index is not None
        entry_path = os.path.join(root, "an-entry.yaml")
        with open(entry_path, "w", encoding="utf-8") as handle:
            handle.write(complete)
        bad_path = os.path.join(root, "a-bad-entry.yaml")
        with open(bad_path, "w", encoding="utf-8") as handle:
            handle.write(_an_entry_without("provenance"))

        status, given = remember(pinned_any, tree, bad_path, "a-fact.md", "- a line")
        check(
            "an entry with no provenance is refused before anything is written",
            status == 1
            and given["wrote"] is False
            and not os.path.exists(placed_index),
            f"exited {status} with {given!r}, and the index "
            f"{'exists' if os.path.exists(placed_index) else 'does not'}",
        )
        # ⛔ Read leniently, admitted strictly, and the two halves are held apart
        # here: the shape `recalled` above reads rather than refuses is still
        # refused at the point of writing, because a store that accepted it would
        # be a store carrying an unprovenanced fact by the one route the
        # admission exists to close.
        stored_path = os.path.join(root, "a-stored-entry.md")
        with open(stored_path, "w", encoding="utf-8") as handle:
            handle.write(_a_stored_entry())
        status, given = remember(pinned_any, tree, stored_path, "a-fact.md", "- a line")
        check(
            "an entry in the store's own shape is refused at write time, read or not",
            status == 1 and given["wrote"] is False,
            f"exited {status} with {given!r} -- the lenient reading is for a store "
            "whose entries are already there, never a second way into one",
        )
        status, given = remember(strict_config, tree, entry_path, "a-fact.md", "- a line")
        check(
            "a complete entry is still refused from a tree under `main_tree`",
            status == 1 and given["wrote"] is False,
            f"exited {status} with {given!r}",
        )
        status, given = remember(pinned_any, tree, entry_path, "a-fact.md", "   ")
        check(
            "an entry with a blank index line is refused, being reachable by nothing",
            status == 1 and given["wrote"] is False,
            f"exited {status} with {given!r}",
        )
        status, given = remember(
            _resolved(derived_data), checkout, entry_path, "a-fact.md", "- a line"
        )
        check(
            "a derived store has no index for this command to write, and says so",
            status == 1 and any("derived" in line for line in given["problems"]),
            f"exited {status} with {given!r}",
        )
        status, given = remember(
            pinned_any, tree, os.path.join(root, "no-such-entry.yaml"), "a-fact.md",
            "- a line",
        )
        check(
            "an entry whose file cannot be read exits two, not one",
            status == 2,
            f"exited {status} with {given!r}",
        )
        status, given = remember(
            pinned_any, tree, entry_path, "a-fact.md", "- the first line"
        )
        check(
            "a complete entry under a pinned store is written, and the index with it",
            status == 0 and given["wrote"] is True,
            f"exited {status} with {given!r}",
        )
        with open(placed_index, encoding="utf-8") as handle:
            check(
                "and the index carries the line it was handed",
                handle.read() == "- the first line\n",
                "the line the role handed over is not what the index holds",
            )
        check(
            "and the fact itself is placed in the store under the name handed over",
            given.get("fact") == os.path.join(placed_store, "a-fact.md")
            and os.path.isfile(given["fact"]),
            f"placed {given.get('fact')!r}",
        )
        with open(given["fact"], encoding="utf-8") as handle:
            check(
                "with the entry's own text in it, unchanged",
                handle.read() == complete,
                "the file in the store is not what the role wrote",
            )
        # ⛔ Both ways a name reaches out of the store, and ⚠️ the index asserted
        # untouched after each: a refusal that had already appended the line
        # would leave an index pointing at a fact nobody wrote.
        before = open(placed_index, encoding="utf-8").read()
        # ⛔ A store that will not take the fact, reported rather than raised out
        # of the one function whose contract is to name the problem. Planted by
        # making the name an existing directory, which is the cheapest real
        # instance of it. Found by review on this change.
        os.makedirs(os.path.join(placed_store, "a-directory.md"), exist_ok=True)
        status, given = remember(
            pinned_any, tree, entry_path, "a-directory.md", "- a line"
        )
        check(
            "a store that will not take the fact is reported, not raised",
            status == 1
            and given["wrote"] is False
            and any("would not take" in line for line in given["problems"]),
            f"exited {status} with {given!r}",
        )
        for label, named in (
            ("a name that is a path", "elsewhere/a-fact.md"),
            ("a name that climbs out of the store", "../a-fact.md"),
            ("a name that is absolute", "/tmp/a-fact.md"),
            ("a name that is blank", "   "),
        ):
            status, given = remember(
                pinned_any, tree, entry_path, named, "- a line"
            )
            check(
                f"{label} is refused, and the index is left alone",
                status == 1
                and given["wrote"] is False
                and open(placed_index, encoding="utf-8").read() == before,
                f"exited {status} with {given!r}",
            )

        # --- the index, which is the one file two sessions contend on -----
        #
        # ⛔ Two arms, because only one of them reaches the lock, and that was
        # **measured rather than reasoned about**: with the `flock` call removed
        # from `_append_under_lock`, twelve writers appending one short line each
        # still kept all twelve lines and the count arm below stayed green, while
        # the exclusion arm under it was the single assertion that reddened. So
        # the count arm holds the outcome § 25 states and the exclusion arm holds
        # the mechanism it rests on, and neither stands in for the other.
        child = [
            sys.executable,
            "-c",
            "import sys; sys.path.insert(0, sys.argv[1]); import save; "
            "save._append_under_lock(sys.argv[2], sys.argv[3])",
            os.path.dirname(os.path.abspath(__file__)),
        ]
        index = placed_index
        writers = [
            subprocess.Popen([*child, index, f"- line {n}\n"]) for n in range(12)
        ]
        for writer in writers:
            writer.wait()
        with open(index, encoding="utf-8") as handle:
            written = handle.read().splitlines()
        check(
            "twelve sessions writing at once lose none of each other's entries",
            all(f"- line {n}" in written for n in range(12))
            and len(written) == 13,
            f"the index holds {len(written)} lines: {written!r}",
        )

        lock = _locking()
        check(
            "this platform has the lock, so the exclusion below is asserted",
            lock is not None,
            "without `fcntl` the append happens and the lock does not, which is "
            "stated in `_append_under_lock` and is not what this runs on",
        )
        if lock is not None:
            holder = open(index, "a", encoding="utf-8")
            try:
                lock[0](holder.fileno(), lock[1])
                blocked = True
                try:
                    subprocess.run(
                        [*child, index, "- a line nobody should see yet\n"],
                        timeout=2, capture_output=True, check=False,
                    )
                    blocked = False
                except subprocess.TimeoutExpired:
                    pass
                check(
                    "a second writer waits while the lock is held",
                    blocked,
                    "the append completed with another process holding the lock, "
                    "so the whole read-edit-write-back failure § 25 names is "
                    "open: this is the arm that reddens when the `flock` call "
                    "goes",
                )
            finally:
                lock[0](holder.fileno(), lock[2])
                holder.close()


def self_test() -> int:
    failures: list[str] = []
    ran = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal ran
        ran += 1
        if condition:
            print(f"  ok    {label}")
        else:
            failures.append(label)
            print(f"  FAIL  {label}" + (f": {detail}" if detail else ""))

    print("the form, and the round trip that is what `resumable from the artifact` means")
    complete = _an_artifact()
    recovered, problems = read(complete)
    check("a complete artifact holds", not problems, f"reported {problems!r}")
    check(
        "and every field of the form is recovered from it",
        recovered is not None
        and all(recovered.get(name) for name, _ in FIELDS),
        f"recovered {recovered!r}",
    )
    # ⛔ The round trip asserted field by field rather than as a count: a form
    # that recovered the same number of fields under different names would pass a
    # count and fail a resume.
    for name, _carries in FIELDS:
        check(
            f"`{name}` survives the round trip",
            (recovered or {}).get(name) is not None,
            f"recovered {recovered!r}",
        )

    # ⛔ Every value of the set accepted by name, so a value added to it is held
    # by an arm of its own rather than by the one boundary the fixture defaults to.
    for value in BOUNDARIES:
        _recovered, found = read(_an_artifact(boundary=value))
        check(f"an artifact naming the boundary `{value}` holds", not found,
              f"reported {found!r}")
    printed = form()
    check(
        "the form prints the occasion of every boundary it names, and no other",
        sorted(printed["occasions"]) == sorted(printed["boundary"])
        and all(printed["occasions"].values()),
        f"occasions {printed['occasions']!r} against {printed['boundary']!r}",
    )
    check(
        "and a landing is placed by what the form prints, not by a comment",
        "landed" in printed["occasions"]
        and "landed" in printed["occasions"]["landed"],
        f"occasions {printed['occasions']!r}",
    )

    print()
    print("every way a written artifact fails the form")
    for label, write, named in PLANTED:
        _recovered, found = read(write())
        check(
            f"{label} is refused, naming it",
            any(named in problem for problem in found),
            f"reported {found!r}",
        )

    print()
    print("who wrote an artifact, and which one a resume reads (§ 23)")
    scripted, problems = read(_an_artifact(writer="script"))
    check("an artifact a script wrote holds, naming its writer",
          not problems and scripted is not None and writer_of(scripted) == SCRIPT_WRITER,
          f"reported {problems!r}")
    check("an artifact stating no writer reads as the role's",
          complete is not None and recovered is not None and writer_of(recovered) == ROLE_WRITER,
          f"recovered {recovered!r}")
    _freshness(check)

    print()
    print("the thirds, in the procedure's order rather than a configuration's")
    # ⛔ Built from the surface's own vocabulary and stated in reverse, so an
    # implementation that passed a configuration's order through would be caught:
    # a fixture written in the right order asserts nothing about the ordering.
    live = config.load(config.REPO_ROOT)
    backwards = [entry["part"] for entry in _place(list(reversed(ORDER)))]
    check(
        "a configuration stating the thirds backwards gets the procedure's order",
        backwards == ORDER,
        f"came back {backwards!r}",
    )
    placed = [entry["part"] for entry in thirds(live)]
    check(
        "this project's own thirds come back in the procedure's order",
        placed == [name for name in ORDER if name in config.as_list(live.get("session.parts"))],
        f"came back {placed!r}",
    )
    # ⛔ A third the surface states and this module places nowhere is reported as
    # unplaced rather than dropped, asserted on a stated third rather than on the
    # happy case.
    strange = _place(["commit", "telepathy"])
    check(
        "a third this module places nowhere comes back, reported as unplaced",
        [e["part"] for e in strange] == ["commit", "telepathy"]
        and [e["placed"] for e in strange] == [True, False],
        f"came back {strange!r}",
    )
    check(
        "and each one names what it reads",
        all(entry["reads"] for entry in thirds(live)),
        f"came back {thirds(live)!r}",
    )
    # ⛔ The availability arm, now that the one third whose mechanism was missing
    # has acquired one (§ 25). It is asserted in **both** directions over the two
    # configurations that produce them, rather than as an equivalence against a
    # set written here: a set would make this an assertion about this file's own
    # spelling, which is what the retired one was.
    live_memory = [e for e in thirds(live) if e["part"] == MEMORY_THIRD]
    check(
        "this project runs the memory third, so both arms below are asked",
        bool(live_memory) and live.get(f"{MEMORY_KEY}.carrier") is not None,
        f"came back {live_memory!r} -- with the third absent the arms assert "
        "nothing",
    )
    check(
        "a third whose block the project carries is reported available",
        all(entry["available"] for entry in live_memory),
        f"came back {live_memory!r}",
    )
    older = thirds(_AConfigurationStating(**{"session.parts": _parts()}))
    check(
        "a third whose block is absent is reported unavailable rather than dropped",
        [entry["part"] for entry in older] == list(ORDER)
        and [entry["available"] for entry in older]
        == [name != MEMORY_THIRD for name in ORDER],
        f"came back {older!r}",
    )
    # ⛔ The one thing holding this module's reading to the surface's own
    # spelling. A block renamed on the surface would otherwise leave every
    # project's memory third reported unavailable, in silence and green -- which
    # is the exact shape the availability question replaced.
    with config.open_surface(config.SURFACE) as handle:
        surface_text = handle.read()
    check(
        "the block this module reads is one the surface declares",
        f"{MEMORY_KEY}.carrier" in config.surface_keys(surface_text),
        f"`{MEMORY_KEY}.carrier` is declared nowhere on the surface, so this "
        "module reads a key no project can write",
    )
    check(
        "and the third it reads that block for is one the surface states",
        MEMORY_THIRD in live.facts.get("lists", {}).get("session.parts", []),
        f"`{MEMORY_THIRD}` is not a third the surface states",
    )
    check(
        "the order this module places and the surface's vocabulary agree",
        set(ORDER) == set(live.facts.get("lists", {}).get("session.parts", [])),
        "a third the surface states is placed nowhere here, or the other way "
        "round -- either leaves a third running in an order nothing decided",
    )
    check(
        "every third this module places names what it reads",
        set(ORDER) <= set(READS),
        f"placed {ORDER!r} and names {sorted(READS)!r}",
    )
    # ⛔ The reader's own § 25 report, held against this module's: the two name
    # the same open halves, and nothing but this keeps them doing so. A reader
    # reporting a hazard this module does not, or the other way round, is a role
    # whose reply names one of the two and acts on the other.
    # ⚠️ Each arm is conditioned on the value that makes the reader report it, so
    # a project that pinned its store and lets any tree write it asserts neither
    # -- and the guard below is what keeps *this* project from silently becoming
    # that one while these two stay green over nothing.
    reported = live.unavailable()
    asked = 0
    if live.get(f"{MEMORY_KEY}.carrier") == "derived":
        asked += 1
        check(
            "the reader names the derived carrier among what it cannot close",
            any(f"{MEMORY_KEY}.carrier" in line for line in reported),
            f"reported {reported!r}",
        )
        # ⛔ And what this module hands back is the reader's own list rather than
        # a second copy of it. ⚠️ Found by review on this change: its first form
        # kept two copies and compared them subject by subject, which synchronises
        # a restated enumeration instead of deleting it -- and the subject words
        # it compared on were this file's own spelling, one of them (`lock`)
        # matching inside the word `block`, so a one-word reword of the reader's
        # sentence would have passed it.
        derived = memory(live, ".")
        check(
            "the open halves this module hands back are the reader's own list",
            len(derived["unclosed"]) == len(config.DERIVED_LEAVES_OPEN)
            and all(
                stated in given
                for stated, given in zip(config.DERIVED_LEAVES_OPEN,
                                         derived["unclosed"])
            ),
            f"handed back {derived['unclosed']!r} against the reader's "
            f"{config.DERIVED_LEAVES_OPEN!r} -- a list written here again is a "
            "list allowed to price this carrier differently",
        )
    if live.get(f"{MEMORY_KEY}.write_from") == "main_tree":
        asked += 1
        check(
            "and names the directories a save may not refresh memory from",
            any(f"{MEMORY_KEY}.write_from" in line for line in reported),
            f"reported {reported!r}",
        )
    check(
        "this project states at least one of the two, so the pair above was asked",
        asked > 0,
        "neither value this repository configures reaches the reader's § 25 "
        "report, so the two arms above are asserted over nothing",
    )

    print()
    print("§ 25's store, the write decision, and the entry a save may admit")
    _memory_arms(check)

    print()
    print("every documented exit status, on the path that produces it")
    import tempfile  # noqa: PLC0415 -- the arms that need a directory

    with tempfile.TemporaryDirectory() as root:
        check(
            "a project stating no configuration is told so rather than refused",
            main(["--skills-root", root]) == NOTHING_TO_ANSWER,
            "whoever invoked this by name is owed the answer that the project "
            "states nothing, which § 7 makes an invitation rather than silence",
        )
        # ⛔ The other three are asserted here because only the `3` path was,
        # which left the `0`/`1` split that is the whole point of `check` proved
        # by nothing. Found by review on this change.
        held = os.path.join(root, "holds.yaml")
        with open(held, "w", encoding="utf-8") as handle:
            handle.write(complete)
        check(
            "an artifact that holds exits zero",
            main(["check", "--file", held]) == 0,
        )
        broken = os.path.join(root, "broken.yaml")
        with open(broken, "w", encoding="utf-8") as handle:
            handle.write(_without("acceptance"))
        check(
            "an artifact that does not hold exits one",
            main(["check", "--file", broken]) == 1,
        )
        check(
            "an artifact whose file cannot be read exits two, not one",
            main(["check", "--file", os.path.join(root, "no-such-file.yaml")]) == 2,
            "a file that could not be opened has not failed the form, and a role "
            "told it failed would rewrite a file that is already right",
        )
        # ⛔ Issue 850: `keep` writes a held draft into the store the reader resolves -- the
        # default under the clone's common git directory where no `dir` is stated -- and
        # nothing else: a draft failing the form, or a name carrying a directory, is not written.
        import subprocess  # noqa: PLC0415 -- a scratch clone for the default store

        clone = os.path.join(root, "clone")
        os.makedirs(os.path.join(clone, ".claude"))
        subprocess.run(["git", "init", "-q", clone], capture_output=True, check=True)
        example = os.path.join(config.EXAMPLES, "none.yaml")
        with open(example, encoding="utf-8") as handle:
            stated_text = handle.read()
        stated_text = re.sub(r"(?m)^context:\n(?:  .*\n)*", "", stated_text)
        stated_text += "context:\n  artifacts:\n    carrier: file\n    committed: false\n"
        with open(os.path.join(clone, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
            handle.write(stated_text)
        default_store = os.path.join(
            str(config.common_directory(clone)), config.SAVE_STORE_DEFAULT)
        kept_status = main(["keep", "--skills-root", clone, "--file", held,
                            "--name", "850-keep.yaml"])
        kept_file = os.path.join(default_store, "850-keep.yaml")
        kept_text = ""
        if os.path.isfile(kept_file):
            with open(kept_file, encoding="utf-8") as handle:
                kept_text = handle.read()
        check("⛔ a held draft is kept in the default store under the clone's git directory",
              kept_status == 0 and kept_text == complete,
              f"exit {kept_status}, {kept_file}")
        check("a draft failing the form is not kept, and exits one",
              main(["keep", "--skills-root", clone, "--file", broken,
                    "--name", "850-broken.yaml"]) == 1
              and not os.path.exists(os.path.join(default_store, "850-broken.yaml")))
        os.makedirs(os.path.join(default_store, "a-directory.yaml"))
        check("⛔ a write that fails exits two and leaves no draft in the store",
              main(["keep", "--skills-root", clone, "--file", held,
                    "--name", "a-directory.yaml"]) == 2
              and not [each for each in os.listdir(default_store) if each.endswith(".tmp")],
              repr(os.listdir(default_store)))
        with open(os.path.join(default_store, "850-earlier.yaml"), "w", encoding="utf-8") as handle:
            handle.write(complete)
        check("an earlier artifact named to drop is removed once the new one is kept",
              main(["keep", "--skills-root", clone, "--file", held, "--name", "850-keep.yaml",
                    "--drop", "850-earlier.yaml"]) == 0
              and not os.path.exists(os.path.join(default_store, "850-earlier.yaml"))
              and os.path.isfile(kept_file))
        unkept = os.path.join(root, "unkept")
        os.makedirs(os.path.join(unkept, ".claude"))
        with open(os.path.join(unkept, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as handle:
            handle.write(stated_text.replace("carrier: file", "carrier: none\n    absent_reason: "
                                             "a fixture that carries no store"))
        check("no store carried exits three and writes nothing",
              main(["keep", "--skills-root", unkept, "--file", held,
                    "--name", "850-keep.yaml"]) == NOTHING_TO_ANSWER)
        check("a name carrying a directory is refused, and nothing is written outside the store",
              main(["keep", "--skills-root", clone, "--file", held,
                    "--name", "../outside.yaml"]) == 1
              and not os.path.exists(os.path.join(os.path.dirname(default_store), "outside.yaml")))
        check("the form is answered with no configuration at all", main(["form"]) == 0)
        check(
            "and so is the entry form, which is procedure the same way",
            main(["entry"]) == 0,
        )
        entry = os.path.join(root, "an-entry.yaml")
        with open(entry, "w", encoding="utf-8") as handle:
            handle.write(_an_entry())
        check("an entry that holds exits zero", main(["recall", "--file", entry]) == 0)
        # ⛔ The two unlike things the `1` covers, each asserted on the path that
        # produces it: a form that failed, and a fact the reader reported stale.
        # ⚠️ A stale fact sharing the `0` of a current one is the restatement
        # § 25's standing rule exists against, read off the status alone.
        check(
            "and the same entry whose premise the reader found broken exits one",
            main(["recall", "--file", entry, "--premise", "broken"]) == 1,
        )
        check(
            "while one whose premise they found holding exits zero",
            main(["recall", "--file", entry, "--premise", "holds"]) == 0,
        )
        stored_file = os.path.join(root, "a-stored-entry.md")
        with open(stored_file, "w", encoding="utf-8") as handle:
            handle.write(_a_stored_entry())
        check(
            "an entry in the store's own shape exits zero rather than failing a "
            "form it is not in",
            main(["recall", "--file", stored_file]) == 0,
        )
        check(
            "and claiming its unstated premise holds exits one",
            main(["recall", "--file", stored_file, "--premise", "holds"]) == 1,
        )
        with open(entry, "w", encoding="utf-8") as handle:
            handle.write(_an_entry_without("premise"))
        check(
            "an entry that does not hold exits one",
            main(["recall", "--file", entry]) == 1,
        )
        check(
            "an entry whose file cannot be read exits two, not one",
            main(["recall", "--file", os.path.join(root, "no-entry.yaml")]) == 2,
        )
        # ⛔ The `memory` subcommand's own split, over a real skills root rather
        # than a fixture: a project that keeps no memory has nothing to answer
        # about, and reporting that as the status a failed question gets would
        # read a stated decision as a fault. Found by review on this change.
        source = _an_example_file_whose_carrier_is("none")
        keeps_none = _an_example_whose_carrier_is("none") or {}
        one_root = config.as_block(keeps_none.get("roots")).get("code") == "."
        check(
            "an example keeps no memory and states one code root, so the status "
            "below is asked",
            source is not None and one_root,
            "no example is in that shape, so this arm would be asserted over a "
            "configuration built here instead of one that ships",
        )
        if source is not None and one_root:
            adopter = os.path.join(root, "an-adopter")
            os.makedirs(os.path.join(adopter, ".claude"))
            with open(source, encoding="utf-8") as handle:
                written = handle.read()
            with open(os.path.join(adopter, config.CONFIG_PATH), "w",
                      encoding="utf-8") as handle:
                handle.write(written)
            check(
                "a project that keeps no memory exits with nothing to answer about",
                main(["memory", "--skills-root", adopter,
                      "--standing-in", adopter]) == NOTHING_TO_ANSWER,
                "a stated decision reported with the status a failed question "
                "gets reads as a fault",
            )

    print()
    print("the plan a person states for the next session (§ 24)")
    import subprocess  # noqa: PLC0415 -- the fixture's own git
    import tempfile  # noqa: PLC0415 -- the arm that needs a repository

    with tempfile.TemporaryDirectory() as plan_dir:
        subprocess.run(["git", "init", "--quiet", plan_dir], capture_output=True, check=False)
        try:
            record_plan(plan_dir, ["  ", ""], "2026-12-10T08:00:00+00:00", "now")
            empty_refused = False
        except ValueError:
            empty_refused = True
        check("⛔ a plan with no step is refused, never recorded as *no plan*", empty_refused)
        check("and nothing was written for it", read_plan(plan_dir)["plan"] is None)
        kept = record_plan(plan_dir, [" step one ", "step two"], "2026-12-10T08:00:00+00:00",
                           "2026-12-10T08:01:00+00:00")
        kept_plan = kept["plan"]
        check("⛔ the steps are kept in the person's order and words, trimmed only",
              kept_plan is not None and kept_plan["steps"] == ["step one", "step two"]
              and kept_plan["replaced"] is None, repr(kept))
        try:
            record_plan(plan_dir, ["a step"], "  ", "now")
            plan_undated = True
        except ValueError:
            plan_undated = False
        check("⛔ a plan with no statement of when the person stated it is refused",
              not plan_undated)
        check("⛔ a repository with no commit yet still has a branch the plan is kept on",
              kept["stated_on"] == _branch_of(plan_dir) and bool(kept["stated_on"]), repr(kept))
        check("and the store is the repository's own git directory, outside every tree",
              bool(kept["path"]) and f"{os.sep}.git{os.sep}" in str(kept["path"]), repr(kept))
    with tempfile.TemporaryDirectory() as no_repo:
        try:
            record_plan(no_repo, ["a step"], "2026-12-10T08:00:00+00:00", "now")
            plan_placed = True
        except ValueError:
            plan_placed = False
        check("⛔ where git places no repository, the plan is refused rather than put anywhere",
              not plan_placed)
        plan_nowhere = read_plan(no_repo)
        check("and the reading places no store there, rather than reading a plan as unread",
              plan_nowhere["path"] is None and plan_nowhere["plan"] is None
              and plan_nowhere["unestablished"] is None, repr(plan_nowhere))

    print()
    print("a plan the person said to drop, retired on their word (§ 24, #769)")
    import contextlib  # noqa: PLC0415 -- the subcommand's stderr, read back
    import io  # noqa: PLC0415

    import load  # noqa: PLC0415 -- the restoring role's reading of the same plan
    import plan_first  # noqa: PLC0415 -- the start's reading of the same plan

    def retire_cli(where: str, *extra: str) -> tuple[int, str]:
        said = io.StringIO()
        with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
            try:
                status = main(["retire-plan", "--standing-in", where, *extra])
            except SystemExit as exc:
                status = exc.code if isinstance(exc.code, int) else 2
        return status, said.getvalue()

    def file_bytes(where: str) -> bytes | None:
        located = plan_path(where)
        if located is None or not os.path.exists(located):
            return None
        with open(located, "rb") as handle:
            return handle.read()

    word = ["--said", "2026-12-19T09:00:00+00:00", "--word", "drop that plan, it is outdated"]
    with tempfile.TemporaryDirectory() as scratch:
        main_dir = os.path.join(scratch, "checkout")
        tree_dir = os.path.join(scratch, "tree")
        for args in (["init", "--quiet", "-b", "main", main_dir],
                     ["-C", main_dir, "-c", "user.email=t@t", "-c", "user.name=t",
                      "commit", "--quiet", "--allow-empty", "-m", "start"],
                     ["-C", main_dir, "worktree", "add", "--quiet", "-b", "item", tree_dir]):
            subprocess.run(["git", *args], capture_output=True, check=False)

        status, said = retire_cli(main_dir, *word)
        check("⛔ a retire on a branch with no plan file is refused and creates no file",
              status != 0 and file_bytes(main_dir) is None
              and not os.path.exists(os.path.dirname(str(plan_path(main_dir))))
              and "no plan is recorded on `main`" in said, f"{status}: {said}")
        # The plan retired below replaced an earlier one, so the retirement has history to keep.
        record_plan(main_dir, ["the first step"], "2026-12-13T08:00:00+00:00", "w")
        record_plan(main_dir, ["the project's step"], "2026-12-14T20:00:00+00:00", "x")
        before = file_bytes(main_dir)
        status, said = retire_cli(main_dir, "--word", "drop it")
        check("⛔ a retire with no `--said`, over a recorded plan, is refused and writes nothing",
              status != 0 and file_bytes(main_dir) == before, said)
        status, said = retire_cli(main_dir, "--said", "2026-12-19T09:00:00+00:00")
        check("⛔ a retire with no `--word`, over a recorded plan, is refused and writes nothing",
              status != 0 and file_bytes(main_dir) == before, said)
        try:
            retire_plan(main_dir, "2026-12-19T09:00:00+00:00", "  ", "now")
            blank_word = False
        except ValueError:
            blank_word = True
        check("⛔ and so is a blank word, below argparse", blank_word
              and file_bytes(main_dir) == before)
        status, said = retire_cli(tree_dir, *word)
        shown = read_plan(tree_dir)
        check("⛔ a tree showing only the main checkout's plan is refused, naming that branch, "
              "and the plan still shows there",
              status != 0 and "`main` in the main checkout" in said
              and "run from the main checkout" in said and file_bytes(tree_dir) is None
              and shown["from_checkout"] and shown["plan"] is not None, f"{status}: {said}")
        status, said = retire_cli(main_dir, "--said", "  ", "--word", "drop it")
        check("⛔ a blank `--said` is refused and writes nothing",
              status != 0 and read_plan(main_dir)["plan"] is not None, said)

        status, said = retire_cli(main_dir, *word)
        after = read_plan(main_dir)
        check("a retire of the branch's own plan exits 0, and the branch then reads no plan, "
              "with nothing unestablished",
              status == 0 and after["plan"] is None and after["unestablished"] is None,
              f"{status}: {said} {after}")
        located = plan_path(main_dir)
        with open(str(located), encoding="utf-8") as handle:
            loaded_record: object = json.load(handle)
        kept_record = config.as_block(config.as_value(loaded_record))
        kept_retired = config.as_block(kept_record.get("retired"))
        check("⛔ the file keeps the retired plan's steps and statement, and when, on whose word "
              "and at what clock it was retired",
              kept_record.get("steps") == ["the project's step"]
              and kept_record.get("stated") == "2026-12-14T20:00:00+00:00"
              and kept_retired.get("said") == "2026-12-19T09:00:00+00:00"
              and kept_retired.get("word") == "drop that plan, it is outdated"
              and bool(kept_retired.get("recorded")), repr(kept_record))
        check("⛔ and keeps the plan whole: its own stamp and the plan it had replaced",
              kept_record.get("recorded") == "x"
              and config.as_block(kept_record.get("replaced")).get("steps")
              == ["the first step"], repr(kept_record))
        started = plan_first.decide(main_dir, None)
        loaded = load.plan_reading(main_dir)
        check("⛔ the start then reads no plan, and the load says none was recorded, never unread",
              started["case"] == plan_first.NO_PLAN
              and "No plan for this session was recorded." in " ".join(loaded["report"])
              and "could not be read" not in " ".join(loaded["report"]),
              f"{started['case']} {loaded['report']}")
        before = file_bytes(main_dir)
        status, said = retire_cli(main_dir, *word)
        check("⛔ a second retire is refused, leaves the bytes, and names when and on whose word",
              status != 0 and file_bytes(main_dir) == before
              and "2026-12-19T09:00:00+00:00" in said
              and "drop that plan, it is outdated" in said, f"{status}: {said}")

        again = record_plan(main_dir, ["a new step"], "2026-12-19T10:00:00+00:00", "y")
        again_plan = again["plan"]
        earlier = again_plan["replaced"] if again_plan else None
        check("⛔ a plan recorded after the retire keeps the retired plan under `replaced`, with "
              "its steps, its statement and its retirement",
              earlier is not None and earlier["steps"] == ["the project's step"]
              and earlier["stated"] == "2026-12-14T20:00:00+00:00"
              and earlier["retired"] is not None
              and earlier["retired"]["word"] == "drop that plan, it is outdated", repr(again))
        # The load names that retirement; a plan naming no item is never spent, so no
        # tracker is read here.
        shown_again = " ".join(load.plan_reading(main_dir, finished=lambda _item: None,
                                                 values=[])["report"])
        check("⛔ the load names the replaced plan's retirement: when, and on whose word",
              "retired 2026-12-19T09:00:00+00:00 on the person's word "
              "\"drop that plan, it is outdated\"" in shown_again, shown_again)

        record_plan(tree_dir, ["the item's step"], "2026-12-19T11:00:00+00:00", "z")
        # ⛔ The retire waits on the branch's lock: a retire that read and wrote around it would
        # overwrite a plan another session recorded in between. Held here from outside, the
        # retire must still be waiting after half a second, and finish once it is let go.
        import threading  # noqa: PLC0415 -- the one arm that needs a second writer
        import time  # noqa: PLC0415

        lock = _locking()
        tree_plan = str(plan_path(tree_dir))
        outcome: list[PlanRetired] = []
        if lock is not None:
            with open(tree_plan + ".lock", "a", encoding="utf-8") as held_lock:
                lock[0](held_lock.fileno(), lock[1])
                waiting = threading.Thread(target=lambda: outcome.append(retire_plan(
                    tree_dir, "2026-12-19T12:00:00+00:00", "drop the item's plan", "w")))
                waiting.start()
                time.sleep(0.5)
                blocked = waiting.is_alive() and not outcome
                lock[0](held_lock.fileno(), lock[2])
            waiting.join(10)
            check("⛔ a retire waits while the branch's plan is locked, then goes on",
                  blocked and len(outcome) == 1, f"blocked={blocked} outcome={outcome}")
        else:
            outcome.append(retire_plan(tree_dir, "2026-12-19T12:00:00+00:00",
                                       "drop the item's plan", "w"))
        dropped = outcome[0]
        in_tree = read_plan(tree_dir)
        check("⛔ a tree whose own plan was retired reads the main checkout's plan again, and "
              "the retire names that branch",
              in_tree["from_checkout"] and in_tree["plan"] is not None
              and in_tree["stated_on"] == "main" and dropped["now_shows"] == "main",
              f"{in_tree} {dropped['now_shows']}")

        # ⛔ The plant: a retirement block a reader cannot apply is unread, while a whole one is
        # no plan. A reader that took every `retired` file as unread would fail the arm above;
        # one that took a broken block as no plan fails this one.
        with open(str(plan_path(tree_dir)), "w", encoding="utf-8") as handle:
            handle.write('{"steps": ["s"], "stated": "t", "retired": {"said": "only"}}\n')
        half_retired = read_plan(tree_dir)
        check("⛔ a retirement record without its three texts is read as unread, never as no plan",
              half_retired["unestablished"] is not None and half_retired["plan"] is None,
              repr(half_retired))
        before = file_bytes(tree_dir)
        status, said = retire_cli(tree_dir, *word)
        check("and a retire over that unreadable file is refused and leaves its bytes",
              status != 0 and file_bytes(tree_dir) == before and "Unread" in said, said)

        with contextlib.redirect_stderr(io.StringIO()):
            status = main(["plan", "--standing-in", main_dir,
                           "--stated", "2026-12-19T13:00:00+00:00"])
        check("⛔ `plan` with no step is still refused", status != 0)

    print()
    print("a plan the person said still stands, confirmed beside it (§ 24, #770)")

    def confirm_cli(where: str, *extra: str) -> tuple[int, str]:
        said = io.StringIO()
        with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
            try:
                status = main(["confirm-plan", "--standing-in", where, *extra])
            except SystemExit as exc:
                status = exc.code if isinstance(exc.code, int) else 2
        return status, said.getvalue()

    at = ["--said", "2026-12-19T10:00:00+00:00"]
    with tempfile.TemporaryDirectory() as scratch:
        main_dir = os.path.join(scratch, "checkout")
        tree_dir = os.path.join(scratch, "tree")
        for args in (["init", "--quiet", "-b", "main", main_dir],
                     ["-C", main_dir, "-c", "user.email=t@t", "-c", "user.name=t",
                      "commit", "--quiet", "--allow-empty", "-m", "start"],
                     ["-C", main_dir, "worktree", "add", "--quiet", "-b", "item", tree_dir]):
            subprocess.run(["git", *args], capture_output=True, check=False)
        status, said = confirm_cli(main_dir, *at)
        check("⛔ a confirm on a branch with no plan is refused and creates no file",
              status != 0 and file_bytes(main_dir) is None and "no plan is recorded" in said,
              f"{status}: {said}")
        first_plan = record_plan(main_dir, ["work 0.2.0"], "2026-12-14T20:14:48.465Z",
                                 "r")["plan"]
        assert first_plan is not None
        before = file_bytes(main_dir)
        status, said = confirm_cli(main_dir, "--said", "2026-12-19 10:00")
        check("⛔ a confirm whose `said` carries no zone is refused and leaves the file",
              status != 0 and file_bytes(main_dir) == before and "zone" in said, said)
        status, said = confirm_cli(tree_dir, *at)
        check("⛔ a confirm from a tree only showing the main checkout's plan is refused",
              status != 0 and "main checkout" in said and file_bytes(main_dir) == before, said)
        status, said = confirm_cli(main_dir, *at)
        confirmed_plan = read_plan(main_dir)["plan"]
        fields = ("steps", "stated", "recorded", "branch", "replaced")
        kept_whole = confirmed_plan is not None and all(
            confirmed_plan.get(key) == first_plan.get(key) for key in fields)
        confirmation = confirmed_plan.get("confirmed") if confirmed_plan is not None else None
        check("⛔ a confirm keeps the plan's steps, statement and record, and adds when the person "
              "said it stands",
              status == 0 and kept_whole and confirmation is not None
              and confirmation["said"] == "2026-12-19T10:00:00+00:00",
              f"{status}: {said} {confirmed_plan}")
        check("and the tree reading the checkout's plan reads the confirmation too",
              read_plan(tree_dir)["plan"] == confirmed_plan)
        load_text = "\n".join(load.brief_lines(
            [], {"values": [], "unread": ["none planned"], "why": []},
            load.plan_reading(main_dir), None))
        check("a load shows the confirmation next to the plan's date",
              "2026-12-14T20:14:48.465Z (you said it still stands 2026-12-19T10:00:00+00:00)"
              in load_text, load_text)
        later_plan = record_plan(main_dir, ["work 0.3.0"], "2026-12-20T09:00:00+00:00",
                                 "r2")["plan"]
        later_read = read_plan(main_dir)["plan"]
        check("⛔ a plan recorded later carries no confirmation",
              later_plan is not None and "confirmed" not in later_plan
              and later_read is not None and "confirmed" not in later_read)
        located = str(plan_path(main_dir))
        with open(located, encoding="utf-8") as handle:
            raw_plan: object = json.load(handle)
        torn_plan = dict(config.as_block(config.as_value(raw_plan)))
        torn_plan["confirmed"] = {"said": "2026-12-21T09:00:00+00:00"}
        with open(located, "w", encoding="utf-8") as handle:
            json.dump(torn_plan, handle)
        broken_read = read_plan(main_dir)["plan"]
        check("⛔ a confirmation without its two texts is read as none, so the start asks again",
              broken_read is not None and "confirmed" not in broken_read)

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


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
