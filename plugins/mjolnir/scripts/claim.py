#!/usr/bin/env python3
"""The claim on a work item: taking one, releasing it, and reading who holds it.

The rule is stated once, in `config/schema.md` § 10 -> *The claim on a work item*, and this
module performs it. ⛔ Nothing here restates the rule: the reasons the carrier is the published
ref and not anything on the work item live on the surface, and a paraphrase of them in a
docstring would be a second authority that is allowed to disagree.

What this module is for is the part a document cannot hold: that the test-and-set is real. A
claim that is *described* as atomic and implemented as read-then-write reads identically in
review, and the failure only shows up as two sessions on one item. So `_claim_suite.py` builds two
clones of one bare repository and has them race, and plants the lease away to prove the race is
what the lease is holding.

⚠️ No network. The suite's "host" is a bare repository on disk, which is the whole of what
the claim needs to arbitrate -- a ref namespace with one writer at a time. What a bare repository
cannot supply is the *record* of who pushed and when, which is exactly the half § 10 requires be
named as unestablished rather than guessed, so the absence is a fixture rather than a gap.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING, Callable, NoReturn

import throttle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _branch_names import (  # noqa: E402
    KEYED_ITEM as KEYED_ITEM, item_in_branch as item_in_branch,
    ref_is_for_item as ref_is_for_item,
)
from _git_refs import (  # noqa: E402
    ClaimError as ClaimError, LEASE, REFS_PREFIX as REFS_PREFIX, _claim_base, _entries, _fields,
    _local_branch as _local_branch, _push_created_ref, _ref_on_remote, _remote_tip, _string,
    a_work_tree as a_work_tree, absent_note, absent_takes_default, all_refs as all_refs,
    base_branch as base_branch, change_base as change_base, change_in as change_in, git as git,
    grouping_ref, host_slug as host_slug, main_checkout as main_checkout, merged_with_commit,
    record_base as record_base, refs_for_item, remote_ref_sha as remote_ref_sha,
    remote_url as remote_url, tree_root as tree_root,
)

if TYPE_CHECKING:
    # Read for the types only: every subcommand but `take` with an item runs without any of them.
    import config
    import holder
    import _ports as port


# How the refusal explains itself when the ref's own history is all there is. Read by the
# self-test, so a reword travels rather than breaking it.
UNESTABLISHED = "could not be established"

# How long after a ref is published its claim's tree may not exist yet. Inside this many seconds
# the orphaned reading is *provisional* rather than a person's call. That the window exists at all,
# why the reading inside it is read again rather than asked about, why the bound is not a
# configuration key, and the asymmetry that picks the value rather than a measurement of the
# interval, are the rule's and are stated with it -- `config/schema.md` § 10 -> *The claim on a
# work item*.
#
# ⚠️ What a reader editing *this* number needs and the surface does not say: nothing else reads it,
# and it is compared against the host's own `branch_creation` stamp, so a project whose remote
# records no such stamp never reaches this arm at all and keeps the orphaned reading.
CUT_WINDOW_SECONDS = 120

# How many times a start that gave its ref back to a winner which then vanished takes the item
# again, before it refuses instead. ⚠️ Bounded because a winner vanishing means something else
# raced the item -- a third ref it lost to, or a release -- and a re-take that met the same race
# again would loop. The value is a choice; nothing reads it but `take`.
RETAKE_ATTEMPTS = 2

# How long the command's take waits after its push before it reads the item again.
# ⚠️ It has to exceed the time a sibling takes from its last look to its ref existing on the host --
# one listing and one push -- since a sibling whose look came before this push is seen only once it
# has pushed. A sibling slower than this is the race left open (§ 10). ⛔ Passed by `main`, the one
# path a session takes a claim through; `take` itself defaults to no wait, so the suites that build
# claims through it as fixtures wait for no sibling they never start.
SETTLE_SECONDS = 5.0

# What the settle waits with: a name of this module's so the suite can read the wait a command's
# take made rather than sleep through it.
_sleep: Callable[[float], None] = time.sleep

# The line `take` prints where the title was not handed to the derivation.
SLUG_LINE = "slug:"

# How long a slug may be. A bound is needed for the cut to be part of the derivation rather than
# a thing the filesystem does later at a length that varies by machine; the value is a readability
# choice and nothing reads it but the derivation below. ⚠️ It bounds the **slug**: the tree's leaf
# and the branch's last segment carry `<identifier>-` in front of it, so a leaf runs a few
# characters longer than this.
SLUG_MAX = 18

# The words the derivation drops before it starts counting, so that what survives the bound is
# the title's own nouns and verbs rather than its first four articles and prepositions. That this
# is one language's list, what a repository writing its items in another is left holding, and why
# neither the list nor the bound is on the configuration surface, are the rule's and are stated
# with it -- `config/schema.md` § 10 -> *The branch name a claim is taken on*.
#
# ⛔ Negations are not here, which is the one thing about the list's *contents* that is a decision
# rather than a reading of the language: `no`, `not`, `nothing` and `never` carry the whole
# meaning of a great many titles, and a slug that drops them names the opposite of its item.
MINOR_WORDS = frozenset(
    """
    a an the this that these those it its their
    and or nor but so if than then as
    of to in on at by for from with into onto over under through
    about after before between against per
    is are was were be been being am
    has have had do does did can could will would may might must should
    which who whom whose what when where how why there here
    """.split()
)

# How a command a removal runs first is told which tree it is for (§ 10).
TREE_VARIABLE = "MJOLNIR_TREE"

# How a command that acts on one resource is told which one, beside the tree (§ 10).
RESOURCE_VARIABLE = "MJOLNIR_RESOURCE"

# What a person chose to keep of a tree's leftovers, in the tree's own metadata directory (§ 10).
KEPT_NAME = "mjolnir-kept.json"

# The least time worth starting a bounded teardown in. Below it the command would be stopped part
# way through for the sake of a few seconds, so it is not started and the report says so.
TEARDOWN_FLOOR_SECONDS = 5

# How long a command past its bound has between being asked to stop and being killed.
GRACE_SECONDS = 2

# How long a resource check has to answer, and the least time worth asking it in.
RESOURCE_UP_SECONDS = 10
RESOURCE_UP_FLOOR_SECONDS = 1

# How much of a failed command's own output a refusal carries: its end, where a command says why.
SAID_CHARACTERS = 300


# --------------------------------------------------------------------------------------------
# The branch name, derived
#
# ⛔ The derivation is **performed here and not described anywhere for a caller to follow**. A
# slug rule written as prose is a rule two readers may apply differently, and that is not a
# hypothetical: measured on 2026-10-19, two sessions starting one item from one title published
# `feature/41-done-is-configuration` and `feature/41-what-counts-as-done-is-configuration`, so the
# test-and-set on the ref name never engaged and the tree directory arbitrated a step later.
# A caller that composes the name itself reintroduces exactly that, which is why `take` accepts
# the three inputs and no role needs to hold the rule.
#
# The rule itself is `config/schema.md` § 10 -> *The branch name a claim is taken on*.
# --------------------------------------------------------------------------------------------


UNDER_WAY = ("schema.md § 10 → The claim on a work item → What the tracker says before a claim is "
             "taken")
TAKEN = "schema.md § 10 → The claim on a work item"
HELD = "schema.md § 10 → The session holding a claim"
CUT = "schema.md § 10 → Where a tree is created, and how the session comes to be in it"
NAMED = "schema.md § 10 → The branch name a claim is taken on"
EARLIER = "schema.md § 10 → An earlier version with no branch, and the start it stops"
OVER_CEILING = "schema.md § 10 → A rules file over its ceiling, and the start it stops"


def slug_for(
    title: str, limit: int | None = SLUG_MAX, minor: frozenset[str] = MINOR_WORDS
) -> str:
    """The item's title as a branch slug: a pure function of the string it is handed.

    ⚠️ **Of the string it is handed**, which is not always the title as the tracker stores it:
    where the item's language differs from the repository's, § 8 requires a translation, and the
    translation is the caller's. That is the one input two sessions are not guaranteed to agree
    on, and it is why the claim resolves on the *item* and not on the name -- see
    `refs_for_item` below.

    Normalised to NFC first so a decomposed title and a composed one slug alike; letters and
    numbers survive by Unicode category rather than by an ASCII range, because a project writing
    its items in its own script gets a ref it can read rather than a row of hyphens.

    ⛔ **Words are selected, and never cut.** The bound is spent on whole words of the title --
    its function words (`minor`) dropped first, a word already taken not taken twice, and words
    added in the title's own order while the next one still fits. A title whose *first* surviving
    word is longer than the bound keeps that word whole and overruns, because a slug holding half
    a word is less readable than a long one and the overrun is bounded by the title.

    ⚠️ `limit` is the derivation's own and `minor` is too; `None` and the empty set are what the
    suite reads the unbounded and unselected forms with. ⛔ **The bound is part of the rule
    rather than something the filesystem imposes later at a length that varies by machine.** It
    is the arm that has actually broken: of the three measured divergences, all three were one
    session carrying the whole title and another carrying the first few words, and a character
    mapping with no length rule licenses both.
    """
    text = unicodedata.normalize("NFC", title).strip().lower()
    kept = "".join(ch if unicodedata.category(ch)[0] in ("L", "N") else "-" for ch in text)
    every = [word for word in re.sub(r"-+", "-", kept).strip("-").split("-") if word]
    # A single character is dropped with the function words: it is what a possessive or a
    # contraction leaves behind once the apostrophe has become a separator (`host's` -> `host`,
    # `s`), and it carries nothing.
    major: list[str] = []
    for word in every:
        if len(word) > 1 and word not in minor and word not in major:
            major.append(word)
    # ⚠️ The fallback is the arm that keeps a short title from slugging to nothing: `A: b -- c`
    # and a title that is all function words have no major word at all, and the number alone is
    # a worse answer than the title's own words. ⛔ It drops repeats too, the no-word-twice half
    # of the rule holding on both paths rather than on the common one.
    chosen = major or list({word: None for word in every})
    if not chosen:
        return ""
    if limit is None:
        return "-".join(chosen)
    slug = chosen[0]
    for word in chosen[1:]:
        if len(slug) + 1 + len(word) > limit:
            break
        slug = f"{slug}-{word}"
    return slug


def branch_for(prefix: str, item: str | int, title: str) -> str:
    """`(prefix, number, slug)`, composed in one place.

    A title that slugs to nothing -- punctuation, or a script with no letters or numbers in it --
    leaves the number alone rather than a trailing hyphen, because `prefix/70-` is a ref name git
    accepts and nobody can read.
    """
    prefix = prefix.strip("/")
    item = str(item).strip()
    if not prefix:
        raise ClaimError("the branch prefix is empty; it is a function of the item's type (§ 4.1).")
    if not item:
        raise ClaimError("the item identifier is empty; a role with none stops rather than inventing one.")
    slug = slug_for(title)
    return f"{prefix}/{item}-{slug}" if slug else f"{prefix}/{item}"


def tree_for(tree_dir: str | Path, item: str | int, title: str) -> Path:
    """`(tree_dir, number, slug)` — the tree's path, composed where the branch name is.

    ⛔ **The identifier leads and the slug follows**, and that ordering is the whole of what the
    earlier leaf rule protected. A leaf of `<item>` alone was chosen so the directory would keep
    answering *is this item being worked* across a reworded title; `<item>-<slug>` keeps that
    answerable on the `<item>-` prefix, which is the form anything asking the directory has to
    match on anyway -- a leaf is a candidate test and never the answer, because the ref arbitrates
    (`refs_for_item`), exactly as `ref_is_for_item` is a candidate test over ref names.

    ⚠️ **It carries no divergence the branch name does not already carry.** The slug is
    `slug_for`'s, not a second rule and not prose for a role to apply: two sessions handed one
    title derive one leaf, and two sessions handed two titles derive two *leaves* only where they
    derive two **branch names**, which is the thing the ref refuses. A reword between two starts
    is therefore a second name before it is a second directory, and the refusal lands on the
    name. ⚠️ Since the bound is spent on a title's opening words, two titles that differ only
    past that point derive one name and one leaf -- the refusal landing on the name harder rather
    than less, there being only one name to take.

    A title that slugs to nothing leaves the identifier alone, as `branch_for` does: `70-` is a
    directory nobody can read.

    ⛔ **An item is required here, and a branch with no item passes its path instead.** Deriving
    from an empty identifier would put every such branch in one directory.
    """
    item = str(item).strip()
    if not str(tree_dir).strip():
        raise ClaimError(
            "the tree directory is empty; it is `branch_model.tree_dir` (§ 10) and not a value "
            "this module defaults."
        )
    if not item:
        raise ClaimError(
            "the tree cannot be derived without the item; a branch carrying no item states "
            "`--tree` instead."
        )
    slug = slug_for(title)
    return Path(tree_dir) / (f"{item}-{slug}" if slug else item)


def tree_at(root: str | Path, tree: str | Path) -> str:
    return str(tree) if Path(tree).is_absolute() else str((Path(root) / tree).resolve())


# --------------------------------------------------------------------------------------------
# Running git. Every call names its root: the working directory resets between calls, and a
# claim resolved against the wrong root is a claim on somebody else's branch namespace.
# --------------------------------------------------------------------------------------------


def _open_values(configuration: config.Config, grouping: str | None) -> list[str] | None:
    """The grouping's open values as the tracker lists them, or None where it went unread.

    A seam the self-test replaces. A tracker with no `open_groupings` reads as unread, never as
    no open value.
    """
    import config as reader  # noqa: PLC0415 -- the caller has already loaded it

    tracker = _load_tracker_port(configuration)
    if not tracker.implements("open_groupings"):
        return None
    try:
        outcome = tracker.open_in(grouping)
    except reader.ConfigError:
        return None
    if not outcome.performed or outcome.failed:
        return None
    answer = reader.as_block(reader.as_value(outcome.result))
    return [
        str(one.get("value"))
        for key in ("open", "unplaced")
        for one in reader.as_blocks(answer.get(key))
        if one.get("value") is not None
    ]


def earlier_unbranched(
    root: str | Path,
    remote: str,
    *,
    grouping_value: str,
    grouping: str | None,
    skills_root: str | Path,
) -> tuple[list[str], str | None]:
    """`(the earlier open values with no branch, a note on what went unread)` (§ 10).

    Read only where the value takes the default under `ref_absent: default`: two versions then
    both land on the default, and a cut of the earlier one would carry the later one's work. The
    order is `ordering.record.sequence`'s, the record kept for this grouping; which values are
    open is the tracker's. A value whose branch could not be read is counted, since a start that
    cannot tell is one that would carry the same hazard unseen.
    """
    import config as reader  # noqa: PLC0415 -- `grouping_ref` has already loaded it

    loaded, stop = reader.read_or_why(str(skills_root))
    if stop or loaded is None:
        return [], None
    # ⛔ Each key by its own path, never the record as a block: where `private.keys` lists the
    # record's `dir`, the reader refuses the whole block (§ 28).
    sequence = [str(one) for one in reader.as_list(loaded.get("ordering.record.sequence"))]
    try:
        named = loaded.grouping(grouping)["name"]
        kept_for = loaded.grouping(str(loaded.get("ordering.record.grouping") or "") or None)["name"]
    except reader.ConfigError:
        return [], "no order between the grouping's values is stated, so none was read"
    carrier = loaded.get("ordering.record.carrier")
    if carrier != "grouping" or kept_for != named or grouping_value not in sequence:
        return [], "no order between the grouping's values is stated, so none was read"
    earlier = sequence[: sequence.index(grouping_value)]
    listed = _open_values(loaded, grouping)
    note = None if listed is not None else (
        "which values are open went unread, so every earlier value in the order was read")
    found: list[str] = []
    for value in earlier:
        if listed is not None and value not in listed:
            continue
        composed = loaded.grouping_ref(value, grouping)
        if not composed:
            continue
        held, unread = _ref_on_remote(root, remote, composed, None)
        if unread or not held:
            found.append(value)
    return found, note


def version_branch(skills_root: str | Path, branch: str) -> str | None:
    """The `ref_prefix` that composes `branch` as a version's branch, or None (§ 34).

    A version's branch outlives its cut, so a release pointed at one is refused here rather than
    deleting it. Read off every grouping the project carries; no configuration reads as none.
    """
    import config as reader  # noqa: PLC0415 -- every other subcommand runs without it

    loaded, stop = reader.read_or_why(str(skills_root))
    if stop or loaded is None or not branch:
        return None
    for block in loaded.groupings.values():
        prefix = block.get("ref_prefix")
        if isinstance(prefix, str) and prefix and branch.startswith(prefix):
            return prefix
    return None


def record_split(root: str | Path, branch: str) -> None:
    """Mark beside the local branch that its claim was taken to split a rules file (§ 38).

    Kept where `record_base` keeps the base, so deleting the branch deletes the mark too. The
    merge guard reads it: a change so marked ends with no rules file over its ceiling.
    """
    import rules_files  # noqa: PLC0415 -- the one spelling of the mark's key

    git(root, "config", f"branch.{branch}.{rules_files.MARK_KEY}", "true")


# The mark beside a local branch naming the grouping run that took its claim (§ 51), kept where
# `record_base` keeps the base, so deleting the branch deletes it too.
RUN_KEY = "mjolnir-grouping-run"


def record_run(root: str | Path, branch: str, value: str) -> None:
    """Mark beside the local branch that the run of the grouping value `value` took its claim."""
    git(root, "config", f"branch.{branch}.{RUN_KEY}", value)


NO_ITEM_KEY = "mjolnir-no-item"


def record_no_item(root: str | Path, branch: str) -> None:
    git(root, "config", f"branch.{branch}.{NO_ITEM_KEY}", "true")


def recorded_no_item(root: str | Path, branch: str) -> bool:
    return bool(branch) and git(root, "config", "--get", f"branch.{branch}.{NO_ITEM_KEY}",
                                check=False).stdout.strip() == "true"


def recorded_run(root: str | Path, branch: str) -> str | None:
    """The grouping value whose run took the claim on `branch`, or None where none did."""
    if not branch:
        return None
    return git(root, "config", "--get", f"branch.{branch}.{RUN_KEY}",
               check=False).stdout.strip() or None


def rules_files_reading(
    root: str | Path,
    remote: str,
    *,
    cut_from: str,
    revision: str,
    stated: bool,
    splitting: bool,
    skills_root: str | Path,
) -> list[str]:
    """§ 38's reading before a claim: the lines the claim carries, or a refusal raised.

    ⛔ **Read at the base's tip on the remote**, fetched, never off this checkout's own copy of the
    branch: just after a split lands, the local one still holds the old file and would refuse a
    start the split has already cured. Where the remote gives no answer the local one is read and
    the line says so. A base the caller stated is read as stated. ⛔ What could not be read
    refuses no start, since no split would cure it, and is said as unread.
    """
    import config as reader  # noqa: PLC0415 -- every other subcommand runs without it
    import rules_files  # noqa: PLC0415 -- only a take reads the rules files

    loaded, stop = reader.read_or_why(str(skills_root))
    if loaded is None:
        if splitting:
            raise ClaimError(
                f"refused: `{rules_files.SPLIT_FLAG}` takes the item that splits a rules file, "
                f"and the ceiling could not be read: {stop or 'no configuration is stated here'} "
                f"({rules_files.CITATION})."
            )
        return [f"rules files: unread: {stop} ({rules_files.CITATION})."] if stop else []
    lines: list[str] = []
    at = revision
    if not stated:
        at, unread = _remote_tip(root, remote, cut_from)
        if unread:
            at = revision
            lines.append(
                f"rules files: read at this checkout's `{revision}`, since `{cut_from}` could not "
                f"be fetched from `{remote}` ({unread})."
            )
    try:
        refused, said = rules_files.start_reading(loaded, root, at, splitting)
    except reader.ConfigError as error:
        return [*lines, f"rules files: unread: {error} ({rules_files.CITATION})."]
    if refused:
        raise ClaimError(" ".join([refused, *lines]))
    return [*lines, *said]


# --------------------------------------------------------------------------------------------
# Who holds it, and since when
# --------------------------------------------------------------------------------------------


@dataclass
class Holder:
    """§ 10: a refusal names who holds the claim and since when, and names what it could not
    establish. Both halves are optional and each absence carries its own reason, because an
    omitted half reads as a non-problem and the next role inherits a guess as a fact (§ 11)."""

    actor: str | None = None
    since: str | None = None
    unestablished: list[str] = field(default_factory=list)

    def describe(self) -> str:
        parts = []
        parts.append(f"held by {self.actor}" if self.actor else f"who holds it {UNESTABLISHED}")
        parts.append(f"since {self.since}" if self.since else f"since when {UNESTABLISHED}")
        for reason in self.unestablished:
            parts.append(f"({reason})")
        return ", ".join(parts)


# ⚠️ What the host's client prints is JSON, read into `object` and narrowed here. The
# configuration reader's own vocabulary is not imported for it: every subcommand but two runs
# without that reader, which this module loads only where a configuration is read.


# The host's activity listing per repository, held for the extent of `one_activity_read`, and
# `None` outside it. ⛔ **Held only where a caller opens the extent**, never for a process: a take
# reads the record before its push and after it, and the second read has to see the ref the push
# created.
_ACTIVITY_HELD: dict[str, tuple[int, str]] | None = None


@contextlib.contextmanager
def one_activity_read(held: dict[str, tuple[int, str]] | None = None) -> Iterator[None]:
    """Read the host's activity listing at most once per repository inside this extent.

    `held` is a store a caller keeps across several extents, so a sweep holds one reading over
    every tree's reading while the acts between them -- a release reading the claim before it
    deletes a ref -- read the host afresh.

    ⛔ **What a sweep over many trees reads, once rather than once per tree** (issue 695): the
    listing is the same request for every branch -- it is not filtered by ref -- so a sweep of nine
    trees made nine identical requests. Every reading a tree gets is the one it got before: the
    held answer is the host's own, filtered per branch exactly as a fresh one is.
    """
    global _ACTIVITY_HELD  # noqa: PLW0603 -- the extent is the module's, opened and closed here
    previous = _ACTIVITY_HELD
    if held is not None:
        _ACTIVITY_HELD = held
    else:
        _ACTIVITY_HELD = {} if previous is None else previous
    try:
        yield
    finally:
        _ACTIVITY_HELD = previous


def _activity(slug: str) -> tuple[int, str]:
    """The host's activity listing for one repository: the client's exit and what it printed.

    ⛔ With the response's headers, where the host states how long a refusal for a
    rate limit lasts: taken out of a body that answered, and kept with standard
    error -- never the body -- where it did not (`throttle.refused_text`).
    """
    held = _ACTIVITY_HELD
    if held is not None and slug in held:
        return held[slug]
    proc = subprocess.run(
        ["gh", "api", "--include", f"repos/{slug}/activity?per_page=100"],
        capture_output=True,
        text=True,
    )
    answer = (
        (0, throttle.body_of(proc.stdout)) if proc.returncode == 0
        else (proc.returncode, throttle.refused_text(proc.stdout, proc.stderr))
    )
    # ⛔ A refused read is held as well: asked again per tree, a sweep the host is refusing for its
    # rate limit spends one more refused request a tree on the limit that refused it (issue 695).
    if held is not None:
        held[slug] = answer
    return answer


def host_record(root: str | Path, remote: str, branch: str) -> Holder:
    """Read the ref's creation from the host's own record of it.

    ⚠️ This is the only half of the claim that needs a credential, and it is needed for the
    *refusal's wording* rather than for the refusal itself: the ref existing is the whole of what
    the claim asserts. So every failure here degrades to a named absence and never to an error.
    """
    url = remote_url(root, remote)
    if not url:
        return Holder(unestablished=["the project has no remote, so the claim is local-only"])

    slug = host_slug(url)
    if not slug:
        return Holder(unestablished=["the remote is not the code host, so it records no actor"])
    if not shutil.which("gh"):
        return Holder(unestablished=["the host's own client is not installed here"])

    code, out = _activity(slug)
    if code != 0:
        return Holder(unestablished=[host_unread(
            subprocess.CompletedProcess(["gh"], code, "", out),
            "the host's record of the ref could not be read")])
    try:
        events: object = json.loads(out)
    except json.JSONDecodeError:
        return Holder(unestablished=["the host's record of the ref did not parse"])

    for entry in _entries(events):
        event = _fields(entry)
        if event.get("ref") != REFS_PREFIX + branch:
            continue
        if event.get("activity_type") != "branch_creation":
            continue
        return Holder(
            actor=_string(_fields(event.get("actor")).get("login")),
            since=_string(event.get("timestamp")),
        )
    # ⚠️ The record is paginated and bounded. A claim older than the window is a claim whose
    # creation this cannot see, which is an absence with a reason rather than a free ref.
    return Holder(
        unestablished=["the host's record does not reach back to when this ref was created"]
    )


def host_unread(proc: "subprocess.CompletedProcess[str]", unread: str) -> str:
    """What a failed host read leaves unestablished, a refusal for a rate limit named as one.

    ⛔ Never only *could not be read* where the host refused for a rate limit: the
    reading stays unestablished, as every failure here does, and says it was the
    limit and how long it lasts, so a reader waits rather than calling again.
    """
    found = throttle.reading(throttle.refused_text(proc.stdout, proc.stderr))
    return unread if found is None else throttle.noted(unread, found)


def moment(stamp: str | None) -> "datetime | None":
    """An instant from the host's own timestamp, or None where there is nothing to read."""
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def merge_lands_this_ref(created_at: str | None, merged_at: str | None) -> bool | None:
    """Whether a merged pull request found by branch *name* is about the ref standing there now.

    `True` where the ref already existed when the request merged, `False` where the merge
    predates the ref and so belongs to an earlier occupant of the name, and `None` where one of
    the two instants could not be read -- which the caller reports and never rounds to either.
    """
    born, merged = moment(created_at), moment(merged_at)
    if born is None or merged is None:
        return None
    # ⚠️ One instant carrying a zone and the other not makes the comparison raise rather than
    # answer, and this is reached from `status`, which a refusal's own wording calls -- so the
    # crash would land on the path that reports a refusal. The host stamps both in UTC, so the
    # mismatch is a shape nothing here has seen; it declines rather than trusting that.
    if (born.tzinfo is None) != (merged.tzinfo is None):
        return None
    return born <= merged


# --------------------------------------------------------------------------------------------
# Live, or merely held by nobody
# --------------------------------------------------------------------------------------------


@dataclass
class Liveness:
    """§ 10's table, read in order. `live` is a disjunction: any one arm is enough, and the arms
    that need no host are checked first so a claim is not called orphaned merely because the host
    was unreachable.

    ⛔ **`landed` is a third reading and not a flavour of the other two.** A claim whose work
    reached the integration branch is neither live nor orphaned: it is finished, and releasing it
    is routine rather than a judgement. Without it, a squash-merged claim reads *live* forever --
    its commits are not ancestors of anything, because the merge wrote a new one -- and giving it
    up then needs the override reserved for breaking somebody else's work, which empties that
    override of its meaning.
    """

    live: bool
    reason: str
    landed: bool = False
    # ⛔ **A fourth reading, and it qualifies the orphaned one rather than joining the disjunction
    # above.** It is set only where no live arm answered *and* the ref is young enough that its own
    # tree may not exist yet, so `live` stays false and `landed` stays false and nothing keyed on
    # either changes behaviour -- which is what keeps the release's *landed or held here* test and
    # the sweep's *not landed* branch exactly as they were. What it changes is the question a report
    # puts to a person: read it again, rather than decide.
    provisional: bool = False
    unestablished: list[str] = field(default_factory=list)


def tree_holds(root: str | Path, path: str | Path, branch: str) -> bool:
    """Whether `path` is a tree **of this repository** with `branch` checked out.

    ⛔ **What makes a *named* tree evidence rather than an argument.** `--tree` on
    its own says which tree to remove and could name anything; read against the
    branch it says the claim is held right here, wherever the directory sits.
    ⚠️ **Which is what a project mid-relocation has**: a tree cut under the old
    `tree_dir` answers neither reading in `a_work_tree`, so without this the
    ordinary release of one's own unlanded claim spends the override § 10 reserves
    for breaking somebody else's work -- the way an override stops meaning
    anything.

    ⛔ **Both halves, because the branch name alone is not this repository's.**
    ⚠️ **Reproduced while reviewing this function**: an unrelated repository with a
    branch of the same name checked out answered *held here*, and a claim read that
    way is released with no override at all -- the branch namespace being per
    repository while a name is just a string. So the repository is compared too,
    on the common directory rather than on the worktree's own, which is what a
    linked worktree and its checkout share.
    """
    proc = git(path, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if proc.returncode != 0 or proc.stdout.strip() != branch:
        return False
    return _same_repository(root, path)


def _same_repository(root: str | Path, path: str | Path) -> bool:
    """Whether two directories are the same repository, read through git.

    ⚠️ The common directory is resolved against the directory it was read in: git
    answers relatively where the question was asked at a repository's own root.
    """
    here = git(path, "rev-parse", "--git-common-dir", check=False)
    mine = git(root, "rev-parse", "--git-common-dir", check=False)
    if here.returncode != 0 or mine.returncode != 0:
        return False
    return os.path.realpath(
        os.path.join(str(path), here.stdout.strip())
    ) == os.path.realpath(os.path.join(str(root), mine.stdout.strip()))


def tree_for_branch(
    root: str | Path, branch: str, tree_dir: str | Path | None = None
) -> str | None:
    """The working tree holding this branch on this machine, or None.

    ⛔ A helper's tree is not an answer here. `git worktree list` reports every
    registered worktree, which includes the per-agent trees a harness cuts inside
    the checkout, and this function's answer is what `release` removes: pointed
    at a finished helper's tree it removed it as though it were the item's, and
    at a live one it demanded the override § 10 reserves for breaking another
    session's work. `a_work_tree` above states which is which.

    ⚠️ **`tree_dir` is handed down rather than resolved here**, for the reason it
    is a parameter at all one function up: this module reads no configuration, and
    the directory is the project's own value. Omitted, the answer is the fallback
    reading `a_work_tree` states -- which for a project whose trees are nested is
    *no tree found*, and which is why every caller on the route passes it.
    """
    proc = git(root, "worktree", "list", "--porcelain")
    # ⚠️ The first entry is the main worktree, which is what the directory is
    # anchored on -- rather than `root`, which may be any worktree of the
    # repository, including the one this process is standing in.
    main_tree: str | None = None
    path: str | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree ") :].strip()
            if main_tree is None:
                main_tree = path
        elif line.startswith("branch ") and line[len("branch ") :].strip() == REFS_PREFIX + branch:
            # A branch is checked out in at most one worktree, so this is the
            # only candidate and there is nothing further to read.
            if path and main_tree and a_work_tree(path, main_tree, tree_dir):
                return path
            return None
    return None


def process_in(path: str) -> bool | None:
    """Whether any live process is working *at or below* `path`. None where it cannot be read.

    ⚠️ This is the one liveness arm that reads the machine rather than the repository, and it is
    #34's test rather than a second one: a tree another live session occupies is read from the
    open-file table.

    ⛔ **At or below, not equal.** A session's working directory is often a subdirectory of the
    tree rather than its root, and filtering the open-file table by the tree's own path matches
    only an exact cwd -- so a session two directories down reads as nobody there, and the claim it
    is actively working reads as an orphaned candidate. The table is therefore enumerated and the
    prefix compared here, rather than handed to the tool as a filter.

    ⛔ Three answers, not two: *yes*, *no*, and **unreadable**. The caller records the third as
    unestablished, because "the table could not be read" and "the tree is idle" are the same
    answer otherwise, and the wrong one of the two is the one that lets a claim be taken.
    """
    if not shutil.which("lsof"):
        return None
    # `-F n` prints one field per line, each tagged; `n` is the name. Failure is expected and
    # routine here -- lsof exits non-zero when it merely skipped something it could not stat --
    # so the output is read regardless and only an empty result counts as unreadable.
    proc = subprocess.run(
        ["lsof", "-a", "-d", "cwd", "-F", "n"], capture_output=True, text=True
    )
    names = [line[1:] for line in proc.stdout.splitlines() if line.startswith("n")]
    if not names:
        return None
    root = os.path.realpath(path)
    for name in names:
        cwd = os.path.realpath(name)
        if cwd == root or cwd.startswith(root + os.sep):
            return True
    return False


def standing_in(path: str, here: str | None = None) -> bool:
    """Whether *this* process's working directory -- or `here`, where one is given -- is at or
    below `path`.

    ⛔ **`here` is for a caller acting on behalf of a session rather than for itself**, and it is a
    parameter rather than a second function because the *at or below* comparison is the rule and a
    copy of it elsewhere would be allowed to disagree. ⚠️ Measured on the sweep over landed trees:
    a hook runs in a process of its own and its working directory is the harness's business, while
    the directory that must not be removed is the **session's** -- which every hook in this plugin
    is handed in its payload. Reading `getcwd()` there made the one stop between a live session and
    the removal of its own tree depend on an unstated guarantee about where hooks are run.

    ⛔ **§ 10's *leave, then remove*, and the only half of it a carrier can enforce.** The rest of
    that rule is an ordering in a role's text; this is the refusal that catches a pass which
    skipped it. A removal asked for from inside the tree either fails or succeeds into a session
    whose working directory no longer exists, and the second is the worse of the two: the session
    keeps running, every call that names a root explicitly still works, and every call that does
    not writes wherever the shell lands -- the directory the session was launched in, which under
    this branch model is the shared checkout.

    ⛔ **At or below, never equal**, for the same reason `process_in` carries that correction: a
    session's working directory is routinely a subdirectory of its tree, and an equality test
    answers *not standing there* for a session that is.

    ⚠️ This reads **this** process and `process_in` reads every other one. They answer different
    questions and `release` takes both: the caller's own tree is stopped on, with the stop
    clearable by leaving, and a sibling's is refused until that session is done. ⛔ **Neither
    substitutes for the other** -- this one cannot see a sibling, and `process_in` cannot tell the
    caller apart from one, so a release holding only `process_in` would refuse itself forever.
    """
    try:
        here = os.path.realpath(here if here is not None else os.getcwd())
    except OSError:
        # ⚠️ An unreadable cwd *is* the deleted-out-from-under case, already arrived. There is no
        # live directory left to protect, so the removal may proceed and clean up after it.
        return False
    root = os.path.realpath(path)
    return here == root or here.startswith(root + os.sep)


def own_session_ids() -> set[int]:
    """The POSIX sessions this run spans: this process's, and every ancestor's.

    ⛔ **This process's own session is not enough, and assuming it was shipped a fix that did not
    fix the measured case.** Measured 2026-10-19: the harness runs each command in a session of
    its own, so the caller is the odd one out rather than the helper -- the keep-awake process sat
    in session 29936 with the harness that spawned it, while the release sat in 30947, newly made
    for that one call. Comparing the two said *another session* about a sibling of the caller.

    ⚠️ **So the run is the ancestor chain, not the process.** Walking it collects the harness's
    session along the way, which is the one anything the harness started will be in.

    ⛔ **The failure direction is deliberate.** An ancestor that cannot be read stops the walk, so
    the set is smaller, so more processes read as foreign -- which refuses a removal rather than
    performing one. ⚠️ And what a too-large set can misread is another run's *helper*, never its
    work: a sibling doing work holds a session of its own, made the same way this caller's was,
    and no ancestor of this process is in it.
    """
    ids: set[int] = set()
    pid = os.getpid()
    seen: set[int] = set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        try:
            ids.add(os.getsid(pid))
        except OSError:
            pass
        proc = subprocess.run(
            ["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True
        )
        parent = proc.stdout.strip()
        if not parent.isdigit():
            break
        pid = int(parent)
    return ids


def foreign_occupants(path: str) -> list[tuple[int, str]] | None:
    """Live processes of **another session** working at or below `path`. None where unreadable.

    ⛔ **Occupancy is not "any process holding this working directory", which is what `release`
    shipped first and what refused its own cleanup inside the hour.** Measured 2026-10-19: a
    `caffeinate` the harness had started *while* the session was in its tree still carried that
    directory after the session left, so the tree read as occupied by a process holding an
    inherited descriptor and doing nothing. The refusal was correct on its own terms and wrong
    about the world, and the override reserved for destroying somebody's work had to be passed to
    clean up a tree nobody was in -- which is how an override stops meaning anything.

    ⛔ **The distinction is the POSIX session, which is what *another live session* already
    says** -- but of the **run** rather than of this process, which is `own_session_ids`'s whole
    subject and the correction that made this work on the case it was written for. A helper the
    run started sits in a session this run spans; a separate run -- another terminal, another
    agent -- does not. ⚠️ **The working directory alone cannot carry it**: a
    session doing work and an abandoned helper are identical in the open-file table, the
    directory being the only tie either has. So the reading is on identity, not on behaviour.

    ⛔ **And a list of process names is not the answer.** `caffeinate` is one harness's helper and
    the next ships something else, so a carrier naming it would be a project's value in shared
    code -- which this repository's own sweep refuses.

    ⚠️ **Returns the occupants rather than a verdict.** A refusal that cannot say *who* costs the
    reader an `lsof` of their own, which is exactly what the measured incident cost.
    """
    if not shutil.which("lsof"):
        return None
    proc = subprocess.run(
        ["lsof", "-a", "-d", "cwd", "-F", "pcn"], capture_output=True, text=True
    )
    root = os.path.realpath(path)
    mine = own_session_ids()
    found: list[tuple[int, str]] = []
    pid: int | None = None
    command = ""
    read_any = False
    for line in proc.stdout.splitlines():
        tag, value = line[:1], line[1:]
        if tag == "p":
            pid = int(value) if value.isdigit() else None
            command = ""
        elif tag == "c":
            command = value
        elif tag == "n" and pid is not None:
            read_any = True
            cwd = os.path.realpath(value)
            if cwd != root and not cwd.startswith(root + os.sep):
                continue
            try:
                theirs = os.getsid(pid)
            except ProcessLookupError:
                # ⚠️ Gone between the listing and the question: not an occupant.
                continue
            except OSError:
                # ⛔ Unaskable is not absent. A process we may not ask about counts, for the same
                # reason an unreadable table does -- the failure direction here deletes a tree.
                found.append((pid, command))
                continue
            if theirs not in mine:
                found.append((pid, command))
    if not read_any:
        return None
    return found


def lease_reading(tree: str, now: "datetime | None" = None) -> str | None:
    """Why the tree's holding session reads live off its lease, or None where it does not.

    ⛔ Live only on a lease inside its bound with no ended mark: an ended holder or a stale lease
    declines, and the arms below go on to read the claim as they always did.
    """
    import holder  # noqa: PLC0415 -- the one reader of the holder record

    path = holder.record_path(tree)
    held = holder.read_record(path) if path is not None else None
    if not held or not isinstance(held.get("session"), str) or held.get("ended"):
        return None
    stamp = held.get("lease")
    lease = moment(stamp if isinstance(stamp, str) else None)
    if lease is None:
        return None
    at = now or datetime.now(timezone.utc)
    if (lease.tzinfo is None) != (at.tzinfo is None):
        return None
    age = int((at - lease).total_seconds())
    if age > holder.LEASE_SECONDS:
        return None
    return (f"the session holding it ({holder.short(str(held.get('session')))}) refreshed its "
            f"lease {age}s ago, inside the {holder.LEASE_SECONDS}-second bound, wherever its "
            "process's working directory is")


def session_line(root: str | Path, branch: str, tree_dir: str | Path | None = None) -> str:
    """Which session holds the claim on `branch`, said from the asking session's side. Empty
    where no tree holds the branch here or no session is recorded (§ 10 → The session holding
    a claim). ⛔ A reading: it takes nothing over."""
    tree = tree_for_branch(root, branch, tree_dir)
    if not tree:
        return ""
    import holder  # noqa: PLC0415 -- the one reader of the holder record

    reading = holder.verdict_for_tree(tree, holder.identity(), take_over=False)
    return "" if reading.kind == holder.FREE else reading.line()


def read_liveness(
    root: str | Path,
    remote: str,
    branch: str,
    integration: str,
    ref_sha: str,
    created_at: str | None = None,
    now: "datetime | None" = None,
    window: int = CUT_WINDOW_SECONDS,
    tree_dir: str | Path | None = None,
    base_unread: str | None = None,
    lease_arm: bool = True,
    occupant_arms: bool = True,
) -> Liveness:
    """`created_at` is when *this* ref came into existence, read from the host's own record.

    `lease_arm` exists for the suite alone, which plants the holder's lease arm away to show it
    is what sees a holder whose process stands outside its tree.

    `occupant_arms` is left off by a caller asking only whether the work landed: who works in the
    tree answers before the host's record of the merge is read, and says nothing about it.

    `base_unread` is why the branch the claim was cut from could not be read, where it could not.
    ⛔ The content arm is then not taken at all, rather than taken against a stale tip or the
    remote's default: a base that cannot be established reads as not landed, which keeps the tree.

    `now` is the instant the window arm at the end measures the ref's age against, and it exists
    so the suite can stand on both sides of the bound without sleeping. ⛔ Every caller leaves it
    unset: a role reading a claim reads it at the moment it asks.

    `window` is that arm's bound, and it is a parameter for one reason: ⛔ **the suite plants the
    arm away by setting it to zero**, which is how the measured defect is reproduced rather than
    described — a 36-second-old sibling claim reading `orphaned-candidate … ask`. It is the same
    lever `slug_for`'s `limit` is, and for the same reason.

    ⛔ **The host's pull-request arms are keyed on a branch *name*, and a name outlives the ref
    that wore it.** Measured 2026-10-19: a ref published at 14:47:34 read back `landed: the host
    records pull request #114 for this ref as merged` -- a pull request that merged 16½ hours
    earlier, against a different ref that had held the same name and been deleted. The reading
    was the dangerous one of the two: *spent, releasing it needs no override*, on a claim another
    session had taken thirty-three seconds before. It is a window rather than a steady state,
    because the occupied-tree arm takes over once the tree is cut -- which is to say it is open
    exactly across the interval between the publish and the cut, the interval `take` performs as
    one operation and a pre-filter does not.

    So a merged pull request lands this ref only where the ref already existed when it merged.
    ⚠️ Where the creation time cannot be established the arm **declines** rather than asserting:
    an unreadable creation time is not evidence the ref predates the merge, and the cost of
    declining is a claim read as live -- which refuses a start and asks for an override to
    release, both of which are the safe direction.
    """
    unestablished: list[str] = []
    carries_own_commits = False

    # The ref's own object is needed locally to compare against anything, so it is fetched
    # without a destination refspec rather than onto any branch.
    git(root, "fetch", "--quiet", remote, f"{REFS_PREFIX}{branch}", check=False)
    integration_sha = git(root, "rev-parse", integration, check=False)

    if base_unread:
        unestablished.append(
            f"the branch this claim was cut from, `{integration}`, could not be read ({base_unread})"
        )
    elif integration_sha.returncode != 0:
        unestablished.append(f"the integration branch `{integration}` could not be resolved")
    else:
        tip = integration_sha.stdout.strip()

        # ⛔ **Ancestry answers one question only: does the ref carry work of its own.** It is
        # *not* the landed test, and reading it as one is wrong in the direction that matters --
        # a ref just claimed points at the integration tip, so it is an ancestor too, and a
        # brand-new claim would read as spent. Measured: the first attempt at this fix did
        # exactly that and the suite caught it on the orphan case.
        ancestor = git(root, "merge-base", "--is-ancestor", ref_sha, tip, check=False)
        if ancestor.returncode not in (0, 1):
            unestablished.append("whether the ref carries commits of its own")
        carries_own_commits = ancestor.returncode == 1

        # ⛔ **Landed needs both halves: the ref carried work, and that work is now in the
        # integration branch.** Ancestry cannot supply the second half, because ancestry is
        # trustworthy in one direction only -- a true answer proves content landed, a false one
        # proves nothing, since a squash or a rebase writes new commits and the old hashes become
        # unreachable. So the second half is read from **content**: where a ref that carries its
        # own commits differs from the integration branch in nothing, its work is in there
        # whatever the hashes say.
        #
        # The defect this replaces: non-ancestry alone was read as *live*, so every
        # squash-merged claim read as in flight forever and the ordinary cleanup after a merge
        # had to pass the override meant for breaking somebody else's work. Found on this
        # module's own branch one minute after it merged.
        if carries_own_commits:
            same = git(root, "diff", "--quiet", ref_sha, tip, check=False)
            if same.returncode == 0:
                return Liveness(
                    False,
                    "the ref carries its own commits and differs from the integration branch in "
                    "nothing, so its work has landed",
                    landed=True,
                )
            if same.returncode not in (0, 1):
                unestablished.append(
                    "whether the ref's content is already on the integration branch"
                )

        # ⛔ Nothing is concluded from `carries_own_commits` here. It is the weakest signal in
        # this function and the one that was wrong, so it is carried to the end and read only
        # after every arm that could overturn it -- the host's record of a merge sits two arms
        # below, and an early return made it unreachable.

    # Arm 2: a tree on this machine, with someone in it. ⛔ The configured directory reaches this
    # arm or the arm goes blind: for a project whose trees are nested, the fallback reading
    # resolves none of them, and a live sibling's tree stops being visible here at all -- which is
    # one of the two protections § 10 keeps against two sessions on one item.
    tree = tree_for_branch(root, branch, tree_dir) if occupant_arms else None
    if tree:
        occupied = process_in(tree)
        if occupied:
            return Liveness(True, f"a live process is working at or below {tree}")
        if occupied is None:
            unestablished.append("whether a process occupies the tree holding this branch")
        # Arm 2b: the lease the holding session's own calls refresh. ⛔ It sees a holder that
        # stands in its tree only through a shell `cd`, whose process stays at the main checkout
        # and which no open-file reading can find (§ 10 → The session holding a claim).
        if lease_arm:
            leased = lease_reading(tree, now)
            if leased:
                return Liveness(True, leased)

    # Arm 3: the host's own record of this branch's pull requests. It answers both readings -- a
    # merged one lands the claim, an open one keeps it live -- and it is the only thing that
    # settles the residue the two tests above leave.
    url = remote_url(root, remote)
    slug = host_slug(url) if url else None
    if slug and shutil.which("gh"):
        proc = subprocess.run(
            ["gh", "pr", "list", "--repo", slug, "--head", branch, "--state", "all",
             "--json", "number,state,mergedAt"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            try:
                parsed: object = json.loads(proc.stdout or "[]")
            except json.JSONDecodeError:
                parsed = None
                unestablished.append("what the host records about this branch's pull requests")
            if parsed is not None:
                requests = [_fields(entry) for entry in _entries(parsed)]
                merged = [r for r in requests if r.get("state") == "MERGED"]
                # ⛔ Each merged request is read against *this* ref's own birth, not against the
                # name it shares with the one that merged. A request that merged before the ref
                # existed is residue from a previous occupant of the name.
                for request in merged:
                    verdict = merge_lands_this_ref(created_at, _string(request.get("mergedAt")))
                    if verdict is None:
                        unestablished.append(
                            f"whether pull request #{request['number']}, which the host records "
                            "as merged for this branch name, is about this ref or about an "
                            "earlier one that wore the name"
                        )
                        continue
                    if verdict:
                        return Liveness(
                            False,
                            f"the host records pull request #{request['number']} for this ref "
                            "as merged",
                            landed=True,
                        )
                if [r for r in requests if r.get("state") == "OPEN"]:
                    return Liveness(True, "an open pull request references the ref")
        else:
            unestablished.append(
                host_unread(proc, "what the host records about this branch's pull requests"))
    else:
        unestablished.append("what the host records about this branch's pull requests")

    # ⚠️ The weakest signal, read last and stated with its residue. A claim that was
    # squash-merged *and* then had other work land on top of it differs from the integration
    # branch in that other work, so neither landed test fires; without a credential the host
    # cannot say it merged either, and this reads it as live. That errs towards refusing a start
    # rather than towards taking a held claim, which is the direction to be wrong in.
    if carries_own_commits:
        return Liveness(
            True, "the ref carries commits beyond the integration branch", unestablished=unestablished
        )

    # ⛔ The window in front of the orphaned row, read **after** every arm above and never instead
    # of one: a ref young enough that its own tree may not be cut yet declines every live arm
    # for timing rather than for state, so the orphaned reading is provisional and the remedy is to
    # read it again. § 10's rule; the bound is `CUT_WINDOW_SECONDS` above.
    #
    # ⚠️ `created_at` is the ref's own birth as the host records it, which is the same half the
    # landed arm needs -- so an unreadable one declines here exactly as it declines there, and the
    # reading stays orphaned-candidate rather than becoming provisional on a guess.
    born = moment(created_at)
    if born is None:
        unestablished.append(
            "whether this ref is young enough that its own tree may not be cut yet, the ref's "
            f"creation having {UNESTABLISHED}"
        )
    else:
        at = now or datetime.now(timezone.utc)
        # ⚠️ One instant carrying a zone and the other not makes the subtraction raise rather than
        # answer, and this is reached from a refusal's own wording -- so it declines, for the
        # reason `merge_lands_this_ref` declines on the same mismatch.
        if (born.tzinfo is None) != (at.tzinfo is None):
            unestablished.append(
                "whether this ref is young enough that its own tree may not be cut yet, its "
                "creation and the current instant not being comparable"
            )
        elif at - born < timedelta(seconds=window):
            # ⚠️ The **age** is in the reason and not only the bound, because the bound alone
            # leaves a reader to subtract two instants to find out how close to it this ref is --
            # and how close is the whole of what decides whether reading it again is worth it.
            age = int((at - born).total_seconds())
            return Liveness(
                False,
                f"no arm of the liveness test answered yes, and this ref is {age}s old -- inside "
                f"the {window}-second window a start takes between publishing its ref "
                "and cutting its tree",
                provisional=True,
                unestablished=unestablished,
            )

    return Liveness(
        False, "no arm of the liveness test answered yes", unestablished=unestablished
    )


# --------------------------------------------------------------------------------------------
# The three operations
# --------------------------------------------------------------------------------------------


@dataclass
class Status:
    taken: bool
    ref_sha: str | None
    holder: Holder
    liveness: Liveness | None
    local_only: bool
    # Which session holds the claim, from the asker's side (`session_line`); empty where none is
    # recorded here.
    session: str = ""

    def report(self) -> str:
        if not self.taken:
            where = "on this machine" if self.local_only else "on the host"
            free = f"free: no ref named this exists {where}."
            # ⚠️ A ref that is gone and a branch that landed are two facts, and the second is the
            # one a reader of a *tree* needs. Said here rather than left to the caller, so the one
            # reading is still the one statement.
            if self.liveness is not None and self.liveness.landed:
                return f"{free}\nlanded: {self.liveness.reason}, read from the branch on this machine."
            return free
        lines = [f"taken: the ref exists at {(self.ref_sha or '')[:7]}, {self.holder.describe()}."]
        if self.session:
            lines.append(self.session)
        if self.liveness:
            if self.liveness.landed:
                # Neither live nor orphaned: finished. Releasing it is bookkeeping, so it is
                # said plainly rather than handed to anyone as a judgement.
                lines.append(
                    f"landed: {self.liveness.reason}. The claim is spent and releasing it "
                    "needs no override."
                )
            elif self.liveness.live:
                lines.append(f"live: {self.liveness.reason}.")
            elif self.liveness.provisional:
                # ⛔ Read again, never asked about. The orphaned wording below is a person's call
                # because its two readings cannot be told apart by waiting; this one can, so
                # putting it to a person hands over a question that answers itself.
                # ⛔ Never wording a session can read as possibly its own claim (§ 10 → The session
                # holding a claim): a take is one operation, so a session reading this has no
                # start of its own in flight on the ref.
                lines.append(
                    "provisional: "
                    f"{self.liveness.reason}. A start publishes its ref before it cuts its tree, "
                    "so this is another session mid-start, never this session's claim: read it "
                    "again rather than asking, and a second provisional or taken reading means "
                    "the item is taken."
                )
            else:
                # ⛔ Reported, never broken. The two readings are stated because they are
                # genuinely indistinguishable from here.
                lines.append(
                    "orphaned-candidate: "
                    f"{self.liveness.reason}. A session that died holds the same ref as one "
                    "about to commit into it, so this is reported and not broken: ask."
                )
            for item in self.liveness.unestablished:
                lines.append(f"  unestablished: {item}")
        for item in self.holder.unestablished:
            lines.append(f"  unestablished: {item}")
        return "\n".join(lines)


def reading_base(
    root: str | Path, remote: str, branch: str, stated: str | None = None
) -> tuple[str, str | None]:
    """`(the revision a claim's landed reading is taken against, why it could not be read)`.

    ⛔ The branch the claim was cut from, as `take` recorded it from `claim_base`, and never a
    second derivation: a reader of a tree is handed no item, so the grouping value is not available
    here to compose anything from. Where nothing is recorded the base is the remote's default,
    exactly as before the record existed. An explicit value overrides both.
    """
    if stated:
        return stated, None
    name, recorded = base_branch(root, remote, branch)
    if not recorded:
        return name, None
    return _remote_tip(root, remote, name)


def status(
    root: str | Path,
    branch: str,
    remote: str = "origin",
    integration: str | None = None,
    tree_dir: str | Path | None = None,
    occupant_arms: bool = True,
) -> Status:
    url = remote_url(root, remote)
    integration, base_unread = reading_base(root, remote, branch, integration)
    if not url:
        # Local-only: the branch itself is the whole claim, and it still arbitrates every session
        # on this machine -- which is every session there can be, with no remote to reach.
        proc = git(root, "rev-parse", "--verify", "--quiet", REFS_PREFIX + branch, check=False)
        sha = proc.stdout.strip() or None
        return Status(
            taken=bool(sha),
            ref_sha=sha,
            holder=Holder(unestablished=["the project has no remote, so the claim is local-only"]),
            liveness=(
                read_liveness(root, remote, branch, integration, sha, tree_dir=tree_dir,
                              base_unread=base_unread, occupant_arms=occupant_arms)
                if sha
                else None
            ),
            local_only=True,
            session=session_line(root, branch, tree_dir) if sha else "",
        )

    sha = remote_ref_sha(root, remote, branch)
    if not sha:
        # ⛔ **A ref that is gone is not a question nobody may ask.** The claim is free -- `taken`
        # stays false, which is what every caller keys on -- but *has this landed* still has an
        # answer, and it is read from the local branch where there is one.
        #
        # ⚠️ For the consumer that needs it: under § 2's `delete_branch: host` the host
        # deletes the ref on merge, so every landed branch reaches here, and a reading that
        # returned no liveness at all made the sweep over landed trees a **no-op on exactly the
        # projects whose refs are tidied up for them** -- the accumulation that facet exists to
        # stop, reported as *has not landed* with nothing unestablished.
        #
        # ⛔ Not a second oracle: the same `read_liveness` on the same integration branch, handed
        # the sha this machine has instead of the one the host no longer carries.
        local = git(root, "rev-parse", "--verify", "--quiet", REFS_PREFIX + branch, check=False)
        here = local.stdout.strip() or None
        return Status(
            taken=False,
            # ⛔ **The sha the reading was taken on, which here is this machine's.** `taken` is
            # what says whether a ref is published, and this field is what a consumer compares
            # the tree against -- so leaving it empty here told the sweep that the commit its
            # verdict rested on could not be established, and a project whose host deletes its
            # refs would prune nothing again, one fix defeating the other.
            ref_sha=here,
            holder=Holder(
                unestablished=["the ref does not exist on the host, so it records no actor"]
            ),
            liveness=(
                read_liveness(root, remote, branch, integration, here, tree_dir=tree_dir,
                              base_unread=base_unread, occupant_arms=occupant_arms)
                if here
                else None
            ),
            local_only=False,
        )
    # ⛔ The holder is read **before** liveness and not beside it: `since` is when this ref came
    # into existence, and the landed arm cannot tell a merge of this ref from a merge of the one
    # that last wore its name without it.
    holder = host_record(root, remote, branch)
    return Status(
        taken=True,
        ref_sha=sha,
        holder=holder,
        liveness=read_liveness(
            root, remote, branch, integration, sha, holder.since, tree_dir=tree_dir,
            base_unread=base_unread, occupant_arms=occupant_arms,
        ),
        local_only=False,
        session=session_line(root, branch, tree_dir),
    )


# --------------------------------------------------------------------------------------------
# The same question, asked about a work item rather than about a name
# --------------------------------------------------------------------------------------------


@dataclass
class ItemStatus:
    """What the branch namespace says about one work item.

    ⛔ **Advisory, and the surface says so.** Two measured misses sit behind this type and only
    one of them is a question this can answer: a filter asked about the wrong *name* (which this
    fixes), and a filter asked at the right moment that was overtaken before the push (which
    nothing asked before the attempt can fix). The authority is `take`.
    """

    item: str
    readings: list[tuple[str, Status]]
    local_only: bool

    def contending(self, mine: str | None = None) -> list[tuple[str, Status]]:
        """Refs claiming this item that are neither spent nor this session's own.

        ⛔ **`taken` first.** The candidates are listed and then read one at a time, so a ref
        deleted in between answers `free` and would otherwise be counted as a claim: a refusal
        naming a ref that does not exist, and a report saying `taken` and `free` about one name
        two lines apart. ⚠️ The deletion that opens that window is this module's own -- the
        post-check below rolls a losing sibling's ref back -- so the two sessions this guard is
        for are the pair most likely to see it.
        """
        return [
            (branch, held)
            for branch, held in self.readings
            if branch != mine and held.taken and not (held.liveness and held.liveness.landed)
        ]

    def report(self) -> str:
        where = "on this machine" if self.local_only else "on the host"
        if not self.readings:
            return f"free: no ref claims item {self.item} {where}."
        lines = []
        contending = self.contending()
        if not contending:
            lines.append(
                f"free: every ref claiming item {self.item} has landed, so none of them holds it."
            )
        elif len(contending) > 1:
            # ⛔ Not a tidy answer, because the state is not tidy: this is the failure the claim
            # exists to prevent, already happened, and collapsing it into "taken" would hide
            # which of the two a person has to settle.
            lines.append(
                f"contested: {len(contending)} refs claim item {self.item} and none has landed. "
                "Two sessions hold one item; which survives is a person's call."
            )
        else:
            lines.append(f"taken: one ref claims item {self.item}.")
        for branch, held in self.readings:
            if not held.taken:
                # Listed a moment ago and gone now. Said as gone, rather than printed under its
                # own `free:` line where it reads as a contradiction of the verdict above.
                lines.append(f"  {branch} — gone since the refs were listed")
                continue
            lines.append(f"  {branch}")
            for line in held.report().splitlines():
                lines.append(f"    {line}")
        return "\n".join(lines)


def status_for_item(
    root: str | Path,
    item: str,
    remote: str = "origin",
    integration: str | None = None,
    tree_dir: str | Path | None = None,
) -> ItemStatus:
    # ⛔ Each ref is read against its own base, so nothing is resolved once for all of them here:
    # two claims on one item may have been cut from different branches.
    local_only = not remote_url(root, remote)
    readings = [
        (branch, status(root, branch, remote, integration, tree_dir))
        for branch, _ in refs_for_item(root, remote, item)
        if not recorded_no_item(root, branch)
    ]
    return ItemStatus(item=str(item), readings=readings, local_only=local_only)


def claim_winner(contenders: list[str]) -> str:
    """The one ref of several claiming an item that keeps the claim: the first by name.

    ⛔ **The name, because both racers read it alike.** A rule over the host's record of each ref's
    creation was the first answer and review measured it giving two: each racer reads that record
    at its own moment, one may be refused for the rate limit or see it lag the push, it stamps
    whole seconds, and a remote that is not the code host keeps none -- so two racers computed two
    winners and both kept their refs, or both gave them back. Lock recipes order entries by a
    creation the store assigns; nothing here assigns one both racers can read, so `take` instead
    makes both see both refs (its last look and its settle) and orders them by what they see.
    """
    return min(contenders)


def slug_title(title: str, skills_root: str | Path = ".") -> tuple[str, str | None]:
    """The string the slug is derived from, and why the title was dropped where it was.

    ⛔ **Where `language.work_item` differs from `language.repo`, the title is not handed to the
    derivation and the name is the number alone.** § 8 wanted a translation there, and two sessions
    translate one title two ways: each derived its own name, each push *created* a ref, and the
    common arm of the test-and-set never engaged (issue 772). With the number alone, both racers
    publish one ref and the host's create-or-fail decides.

    The second half is the line a role says it from, so a bare `<prefix>/<item>` is never left to be
    told apart from a title that slugged to nothing. A configuration that cannot be read, or that
    states either language as something other than a string, leaves the title as handed: the rule
    is the derivation's input, never a stop on a take.
    """
    import config  # noqa: PLC0415 -- loaded only where a name is derived from a configuration

    loaded, stop = config.read_or_why(str(skills_root))
    if stop or loaded is None:
        return title, None
    written, repository = loaded.get("language.work_item"), loaded.get("language.repo")
    if isinstance(written, str) and isinstance(repository, str) and written != repository:
        return "", (
            f"{SLUG_LINE} none: the title was dropped, because `language.work_item` is {written!r} "
            f"and `language.repo` is {repository!r}, so the name is the number alone (§ 10)."
        )
    return title, None


# --------------------------------------------------------------------------------------------
# What the taking session already holds
# --------------------------------------------------------------------------------------------

# The surface's statement of the rule, and the two openings a caller tells the answers apart by.
FLIGHT_CITATION = "schema.md § 10 → An item in flight in the session"
FLIGHT_LINE = "in flight:"
NO_ITEM_CITATION = "schema.md § 10 → A change with no issue, and the claim it takes"

NOTHING_HELD, ITEM_HELD, HELD_UNREAD = "none", "held", "unread"

# A caller branches on the exit, never on the wording.
FLIGHT_EXITS = {NOTHING_HELD: 0, ITEM_HELD: 1, HELD_UNREAD: 3}


@dataclass(frozen=True)
class InFlightAnswer:
    kind: str
    text: str
    without_item: bool = False


def claim_ended(
    root: str | Path,
    stood: "holder.Stood",
    remote: str = "origin",
    tree_dir: str | Path | None = None,
) -> tuple[bool, str]:
    """`(whether a held item no longer blocks a start, what about it could not be read)`.

    Its tree standing is not enough to block one (§ 10): it has ended where its work landed, where
    its ref is gone from the remote, or where a merged pull request carries its commit. ⛔ The last
    is read by the commit because the first declines a merge whose ref's creation the host's
    listing no longer reaches. A landing nobody could read has not ended, and says so.
    """
    if not stood.branch:
        return False, "its tree is on no branch, so whether its work landed could not be read"
    try:
        name, _ = base_branch(root, remote, stood.branch)
        # The base's tip as the remote has it: a local branch left behind the merge would read a
        # landed item as work still ahead of it.
        tip, unread = _remote_tip(root, remote, name)
        # ⛔ Who occupies the tree is not asked, as `landed_before_release` does not: this session's
        # own lease reads live before the host's record of the merge is reached.
        read = status(root, stood.branch, remote, None if unread else tip, tree_dir,
                      occupant_arms=False)
    except ClaimError as error:
        return False, f"whether its work landed could not be read ({error})"
    if not read.taken or (read.liveness is not None and read.liveness.landed):
        return True, ""
    standing = bool(stood.tree) and Path(stood.tree).is_dir()
    merged, why = merged_with_commit(
        stood.tree if standing else root, stood.branch, ROUTE_TIMEOUT_SECONDS, remote,
        "HEAD" if standing else REFS_PREFIX + stood.branch,
    )
    if merged:
        return True, ""
    reasons = [f"the base it was cut from, `{name}`, could not be read ({unread})"] if unread else []
    if merged is None:
        reasons.append(why or "no code host answered whether its change was merged")
    return False, "; ".join(reasons)


def claim_roots(repo_root: str | Path | None, skills_root: str | Path) -> tuple[list[str], str]:
    """`(the checkouts whose clones a session's claims are read in, why some went unread)`.

    The root stated, and every code root the configuration names, each clone once: a session may
    hold an item in another repository of the project. A configured root no repository is at has
    no claim in it and is left out; ⛔ one git refuses to read is unread, never left out in silence.
    """
    import config as reader  # noqa: PLC0415 -- every other subcommand runs without it

    loaded, stop = reader.read_or_why(str(skills_root))
    named = [str(repo_root)] if repo_root is not None else []
    views = [view.code_root for view in loaded.views.values()] if loaded is not None else []
    if not named and not views:
        views = [str(skills_root)]
    roots: list[str] = []
    clones: set[str] = set()
    missing = ([f"the configuration could not be read, so other code roots were not asked: {stop}"]
               if stop else [])
    for one in [*named, *views]:
        if not Path(one).is_dir():
            continue
        found = git(one, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)
        clone = found.stdout.strip()
        if found.returncode != 0 or not clone:
            at = Path(one).resolve()
            if any((where / ".git").exists() for where in (at, *at.parents)):
                missing.append(f"the repository at {one} could not be read "
                               f"({found.stderr.strip() or 'no output'})")
            continue
        if clone in clones:
            continue
        clones.add(clone)
        roots.append(one)
    return roots, "; ".join(missing)


def _resume_line(stood: "holder.Stood") -> str:
    """How the held item is gone back to, as the refusal ends on it."""
    if stood.tree and Path(stood.tree).is_dir():
        return (f"To resume item {stood.item}, enter its tree {stood.tree} and enter the "
                "implementing role there, or the restoring role to read where it stands first.")
    return (f"The tree of item {stood.item} is gone from disk, so release its claim, or take the "
            "work up from its branch.")


def in_flight_answer(
    roots: list[str],
    *,
    item: str | None = None,
    grouping_run: str | None = None,
    remote: str = "origin",
    tree_dir: str | Path | None = None,
    session: str | None = None,
    unread: str = "",
) -> InFlightAnswer:
    """What this session holds that a start may not be taken beside (§ 10), as one answer.

    ⛔ *none* is never said beside a reading that failed. An item the run of `grouping_run` took is
    let through, and only that: an unrelated unfinished item stops the run like any other start.
    """
    import holder  # noqa: PLC0415 -- the one reader of what a session holds

    asker = holder.identity() if session is None else session
    missing = [unread] if unread else []
    if not roots:
        missing.append("no repository whose claims could be read was found")
    without_item: list[str] = []
    held: list[tuple[holder.Stood, str, str]] = []
    for root in roots:
        found = holder.in_flight(asker, root)
        missing += [line for line in found.unread if line not in missing]
        without_item += [f"  this session holds branch `{branch}` in {at}, and it has no issue "
                         "behind it." for branch, at in found.without_item]
        for stood in found.held:
            if grouping_run and recorded_run(root, stood.branch) == grouping_run:
                continue
            ended, why = claim_ended(root, stood, remote, tree_dir)
            if not ended:
                held.append((stood, found.previous.get(stood.tree, ""), why))
    if not held:
        if missing:
            return InFlightAnswer(HELD_UNREAD, "\n".join([
                f"{FLIGHT_LINE} unread: {'; '.join(missing)}. Whether this session already holds "
                f"an unfinished item is unknown ({FLIGHT_CITATION}).", *without_item]),
                bool(without_item))
        return InFlightAnswer(NOTHING_HELD, "\n".join([
            f"{FLIGHT_LINE} none: this session holds no unfinished item.", *without_item]),
            bool(without_item))
    # By the one test of whether a claim is an item's: a keyed item's may carry its number alone.
    own = next((stood for stood, _, _ in held
                if item and (stood.item == str(item) or ref_is_for_item(stood.item, str(item)))),
               None)
    if own is not None:
        lines = [f"refused: item {own.item} is already this session's own claim, so there is no "
                 f"second claim to take. Nothing was published or cut ({FLIGHT_CITATION})."]
    else:
        lines = [f"refused: this session already holds item {held[0][0].item}, which is "
                 "unfinished, so no other item is started beside it. Nothing was published or cut "
                 f"({FLIGHT_CITATION})."]
    for stood, previous, why in held:
        lines.append(f"  item {stood.item}: branch "
                     f"{'`' + stood.branch + '`' if stood.branch else 'unread'}, tree "
                     f"{stood.tree or 'unread'}.")
        if previous:
            lines.append(f"    taken over from session {holder.short(previous)}.")
        if why:
            lines.append(f"    unread: {why}.")
    lines += [f"  unread: {line}." for line in missing]
    lines += without_item
    lines.append(_resume_line(own or held[0][0]))
    if own is None:
        lines.append("To start another item, land or release the one held first, hand its claim "
                     "over with its branch and tree kept (`holder.py hand-over`), or start the "
                     "other in another session.")
    return InFlightAnswer(ITEM_HELD, "\n".join(lines))


def require_run(skills_root: str | Path, value: str) -> None:
    """Refuse `--grouping-run` where the project runs no grouping's items as a set (§ 51)."""
    import config as reader  # noqa: PLC0415 -- every other subcommand runs without it
    import _run_modes as run_modes  # noqa: PLC0415 -- the one reading of whether a set is run

    loaded, stop = reader.read_or_why(str(skills_root))
    why = stop or "no configuration is stated here"
    if loaded is not None:
        try:
            answer = run_modes.decide(loaded)
        except (run_modes.MilestoneError, reader.ConfigError) as error:
            why = str(error)
        else:
            if answer.get("runs") is True:
                return
            why = str(answer.get("reason"))
    raise ClaimError(f"refused: `--grouping-run {value}` marks a claim a grouping's run takes, "
                     f"and no set is run here: {why} (§ 51).")


def _own_standing_claim(
    root: str | Path, remote: str, branch: str, session: str | None
) -> bool:
    """Whether the ref standing on `branch` is the asking session's own. ⛔ Takes nothing over.

    ⛔ Read of the ref refused and never of its item: another clone may hold the same item under
    another name, or have published this name again, and calling that one *own* would send this
    session to release it. So this session's tree holds the branch, and one of the two tips carries
    the other, which a ref published again from the base does not.
    """
    tree = _checked_out_at(root, branch)
    published = remote_ref_sha(root, remote, branch) if tree else None
    if not tree or not published:
        return False
    import holder  # noqa: PLC0415 -- the one reader of the holder record

    asker = holder.identity() if session is None else session
    if holder.verdict_for_tree(tree, asker, take_over=False).kind != holder.HOLDS:
        return False
    here = REFS_PREFIX + branch
    return any(git(root, "merge-base", "--is-ancestor", *pair, check=False).returncode == 0
               for pair in ((published, here), (here, published)))


def _checked_out_at(root: str | Path, branch: str) -> str | None:
    """The registered worktree `branch` is checked out in, of any kind, or None.

    ⚠️ Not `tree_for_branch`: that answer is filtered to the trees a release may remove, and this
    one asks where git will refuse to delete the branch from — which is any worktree at all, a
    helper's or one cut under an older `tree_dir` included.
    """
    path: str | None = None
    for line in git(root, "worktree", "list", "--porcelain", check=False).stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):].strip()
        elif line.startswith("branch ") and line[len("branch "):].strip() == REFS_PREFIX + branch:
            return path
    return None


def take(
    root: str | Path,
    branch: str | None = None,
    tree: str | None = None,
    remote: str = "origin",
    integration: str | None = None,
    *,
    item: str | None = None,
    prefix: str | None = None,
    title: str | None = None,
    tree_dir: str | None = None,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
    earlier_on_default: bool = False,
    rules_split: bool = False,
    grouping_run: str | None = None,
    no_item: bool = False,
    session: str | None = None,
    _lease: bool = True,
    _require_created: bool = True,
    _release_on_tree_failure: bool = True,
    _item_precheck: bool = True,
    _item_postcheck: bool = True,
    _winner_rule: bool = True,
    _retakes: int = RETAKE_ATTEMPTS,
    _settle: float = 0.0,
    _wait: Callable[[float], None] | None = None,
    _last_look: bool = True,
    _after_publish: Callable[[], None] | None = None,
    _after_give_back: Callable[[], None] | None = None,
    before_publish: Callable[[bool], None] | None = None,
) -> str:
    """Claim the item, then cut the tree. Raises `ClaimError` on a refusal.

    The branch name is **derived here** from `(prefix, item, title)` where those are given, so
    that two sessions handed one title cannot publish two names for one item. An explicit
    `branch` is still accepted, for the roles that already have a name in hand.

    **The tree's path is derived the same way**, from `(tree_dir, item, title)`, and for the same
    reason: the leaf carries a slug, and a leaf slugged by a role rather than by `slug_for` is the
    divergence the branch derivation exists to close, reintroduced one argument over. An explicit
    `tree` is still accepted — it is what a branch carrying no item uses, and `tree_dir` is the
    configured directory rather than a path.

    ⛔ **The ref name is not the whole of the test-and-set, and the measurements say so.** Three
    times on 2026-10-19 two sessions started one item under two names -- twice by abbreviating
    the title differently, once by carrying the whole of it -- and each time the push *created*
    the ref, so the arm that was supposed to refuse never engaged and the tree directory
    arbitrated one step later. The derivation above closes that for sessions that hand over the
    same title; the guard below closes it for the ones that do not, which is § 8's translation
    case and anything taken by hand.

    The underscore arguments exist for `_claim_suite.py` and for nothing else: they are how the
    suite plants each arm away in turn, to show that the race is held by the arm it is attributed
    to and that the no-residue rule is held by the release rather than by luck.
    """
    if branch is None:
        if not (prefix and item and title is not None):
            raise ClaimError(
                "a claim needs either `--branch`, or `--branch-prefix`, `--item` and `--title` "
                f"for the name to be derived from ({NAMED})."
            )
        branch = branch_for(prefix, item, title)
    if tree is not None and tree_dir is not None:
        raise ClaimError(
            "state one: `--tree-dir` is the configured directory and the leaf is derived, "
            f"`--tree` is the whole path stated ({CUT})."
        )
    if tree is None and tree_dir is not None:
        if not (item and title is not None):
            raise ClaimError(
                "deriving the tree needs `--item` and `--title`; a branch carrying no item "
                f"states `--tree` instead ({CUT})."
            )
        tree = str(tree_for(tree_dir, item, title))
    if tree is None:
        raise ClaimError(
            "a claim needs the tree it is cut into: `--tree-dir` for the derived path, or "
            f"`--tree` where the path is stated ({CUT})."
        )
    tree = tree_at(root, tree)
    # Where the caller named no item, one is recovered from the branch where that can be done
    # without guessing -- so a role that already holds a name still gets the guard.
    if no_item:
        _require_no_item(item, branch, tree)
    item = None if no_item else str(item) if item else item_in_branch(branch)

    # ⛔ § 10's base, resolved once: the grouping's branch where the item's grouping value names
    # one, the remote's default otherwise. `integration` is the revision every reading below is
    # taken against, so the liveness arms read the same branch the claim is cut from.
    stated_base = integration
    cut_from, integration, grouped = _claim_base(
        root, remote, integration,
        grouping_value=grouping_value, grouping=grouping, skills_root=skills_root,
    )
    base = git(root, "rev-parse", integration).stdout.strip()
    # ⛔ § 10: a value taking the default while an earlier open value has no branch either puts
    # two versions' work on one branch, so the start stops before any ref is published, unless the
    # person has answered to go on with both on the default.
    order_note = None
    if (grouping_value and not grouped and not stated_base
            and grouping_ref(skills_root, grouping_value, grouping)
            and absent_takes_default(skills_root, grouping)):
        earlier, order_note = earlier_unbranched(
            root, remote, grouping_value=grouping_value, grouping=grouping,
            skills_root=skills_root,
        )
        if earlier and not earlier_on_default:
            unread = f" ({order_note})" if order_note else ""
            raise ClaimError(
                f"refused before any claim: {', '.join(repr(v) for v in earlier)} "
                f"{'is' if len(earlier) == 1 else 'are'} earlier than {grouping_value!r} and "
                f"unbranched{unread}, so both would land on `{cut_from}` and a cut of the earlier "
                "would carry this one's work. Ask the person: branch the earlier value now (the "
                "release role's branch step), or go on with both on the default "
                f"(`--earlier-on-default`) ({EARLIER})."
            )
    url = remote_url(root, remote)
    published = False

    same_name_live = False
    landed_change = False
    if item and _item_precheck:
        held = status_for_item(root, item, remote, integration)
        contending = held.contending(mine=branch)
        if contending:
            raise ClaimError(
                f"refused: item {item} is already claimed under "
                f"{', '.join('`' + b + '`' for b, _ in contending)}, which is not the name this "
                f"start would have used (`{branch}`) ({TAKEN}).\n{held.report()}"
            )
        same_name_live = any(
            name == branch and reading.taken and not (reading.liveness and reading.liveness.landed)
            for name, reading in held.readings
        )
        landed_change = any(
            reading.taken and bool(reading.liveness and reading.liveness.landed)
            for _, reading in held.readings
        )

    # ⛔ § 38's reading, after the item's own refusals, which say more about an item already
    # taken, and before the tracker is read or any ref published, so a refusal leaves nothing
    # behind. Only a start reads it: no later leg of an item in hand is stopped by the size.
    if rules_split and not item:
        raise ClaimError("refused: `--rules-split` marks the claim on an item, and this claim "
                         f"names none ({OVER_CEILING}).")
    split_lines = [] if same_name_live else rules_files_reading(
        root, remote, cut_from=cut_from, revision=integration, stated=bool(stated_base),
        splitting=rules_split, skills_root=skills_root,
    )

    # ⛔ § 10's tracker reading, once no ref claims the item and before this session's own is
    # published: a hold raises here and leaves nothing behind, since nothing has been written yet.
    # ⛔ Not where a live ref of this very name already stands: the push below refuses on it with
    # the true answer -- a claim that is taken -- and a tracker reading would call that sibling's
    # item one with no ref claiming it. Whether a landed change sits under the item is handed over,
    # since that is what places an item past `in_flight` legitimately (§ 10).
    if before_publish is not None and not same_name_live:
        before_publish(landed_change)

    # ⛔ A last look at the item, after the tracker reading and immediately before the push. The
    # read above is taken before that reading, which is network calls long, and a sibling whose
    # ref appeared inside it would otherwise be seen only after this session had published too.
    # With this look the window between a session's last read and its push is one listing, which
    # is what lets the settle below be short and still see every sibling that pushed in it.
    if item and _item_precheck and _last_look:
        looked = status_for_item(root, item, remote, integration)
        contending = looked.contending(mine=branch)
        if contending:
            raise ClaimError(
                f"refused: item {item} was claimed under "
                f"{', '.join('`' + b + '`' for b, _ in contending)} while this start read the "
                f"tracker, which is not the name this start would have used (`{branch}`) "
                f"({TAKEN}).\n"
                f"{looked.report()}"
            )

    if url:
        args = ["push", "--porcelain", remote, f"{base}:{REFS_PREFIX}{branch}"]
        if _lease:
            args.append(LEASE.format(ref=REFS_PREFIX + branch))
        proc = git(root, *args, check=False)
        created = _push_created_ref(proc.stdout, branch)
        if proc.returncode != 0 or (_require_created and not created):
            holding = status(root, branch, remote, integration)
            # The one refusal over this session's own claim: `in_flight_answer` let the item
            # through because its work landed, and its ref still stands.
            if _own_standing_claim(root, remote, branch, session):
                raise ClaimError(
                    f"refused: the claim on `{branch}` is this session's own, and its ref still "
                    f"stands. Release it, then take the item again ({HELD}).\n"
                    f"{holding.report()}"
                )
            # ⛔ Said as another session's, never left for the loser to work out: this push
            # created no ref, so the ref standing there is not this session's claim whatever its
            # times read like next to this session's own calls (§ 10 → The session holding a
            # claim).
            raise ClaimError(
                f"refused: the claim on `{branch}` is taken by another session. This session's "
                "push created no ref, so the ref standing there is not this session's claim and "
                f"its tree is not this session's to enter ({HELD}).\n{holding.report()}"
            )
        published = True

    if _after_publish is not None:
        _after_publish()

    # ⛔ Read again, now that this session's own ref is published. The check above is a read
    # followed by a write and so has a window; this one closes it, because a sibling that
    # published a differently-named ref inside that window is visible here.
    #
    # ⛔ **Every racer is made to see every ref, and one of them keeps the claim** (issue 772).
    # Giving the ref back on *any* contending ref left the item claimed by nobody wherever both
    # sessions reached this read together, each reporting it taken by the other. A session that
    # published waits out the settle before it reads: a sibling whose last look came before this
    # push pushes within one listing of that look, so by then it stands. ⚠️ The wait comes before
    # the read whatever an earlier read would have found, because a session that saw one sibling
    # and beat it would otherwise cut at once, and a third whose push followed would keep its ref
    # too. Seeing the same refs, the racers compute one winner from one input -- the ref names.
    if item and _item_postcheck:
        if published and _settle > 0:
            (_wait or _sleep)(_settle)
        after = status_for_item(root, item, remote, integration)
        contending = after.contending(mine=branch)
        if contending and not published:
            # ⛔ With no remote the claim is the local branch, which exists only once its tree is
            # cut, so a contending branch here is a finished claim rather than a racer: the old
            # refusal holds, and no name order may keep a second one beside it.
            raise ClaimError(
                f"refused: item {item} is claimed under "
                f"{', '.join('`' + b + '`' for b, _ in contending)} on this machine, which is not "
                f"the name this start would have used (`{branch}`) ({TAKEN}).\n{after.report()}"
            )
        if contending:
            names = [b for b, _ in contending]
            winner = claim_winner([branch, *names]) if _winner_rule else None
            if winner != branch:
                given = git(root, "push", remote, "--delete", branch, check=False)
                if given.returncode != 0:
                    # ⛔ Never *given back* over a delete the host refused: the ref stands beside
                    # the winner's, and the item reads contested until a person settles it.
                    raise ClaimError(
                        f"refused: item {item} is claimed under `{winner or names[0]}`, and this "
                        f"session could not give `{branch}` back: {given.stderr.strip()}. Both "
                        f"refs stand, so the item reads contested, a person's call ({TAKEN})."
                    )
                if _after_give_back is not None:
                    _after_give_back()
                # ⛔ Read once more before refusing: a winner that is gone by now -- it lost to a
                # third ref, or its session was released -- leaves the item claimed by nobody,
                # and refusing over it is the outcome this rule exists to remove. So the item is
                # taken again, a bounded number of times, rather than reported as taken.
                standing = status_for_item(root, item, remote, integration).contending(mine=branch)
                if not standing and _retakes > 0:
                    return take(
                        root, branch, tree, remote, stated_base,
                        item=item, grouping_value=grouping_value, grouping=grouping,
                        skills_root=skills_root, earlier_on_default=earlier_on_default,
                        rules_split=rules_split, grouping_run=grouping_run, no_item=no_item,
                        session=session, _lease=_lease, _require_created=_require_created,
                        _release_on_tree_failure=_release_on_tree_failure,
                        _item_precheck=_item_precheck, _item_postcheck=_item_postcheck,
                        _winner_rule=_winner_rule, _retakes=_retakes - 1, _settle=_settle,
                        _wait=_wait, _last_look=_last_look, before_publish=before_publish,
                    )
                if not standing:
                    # ⛔ Never *claimed under* a ref that is gone: the item is claimed by nobody,
                    # and saying otherwise is the report this item exists to remove.
                    raise ClaimError(
                        f"refused: item {item} is claimed by no ref. This session gave `{branch}` "
                        f"back to {', '.join('`' + b + '`' for b in names)}, which is gone since, "
                        f"and the retakes are spent. Read the item again and take it ({TAKEN})."
                    )
                still = [b for b, _ in standing]
                held_by = winner if winner in still else still[0]
                raise ClaimError(
                    f"refused: item {item} is claimed under `{held_by}`, which keeps the claim "
                    f"over `{branch}` published in the same window, by the first ref name "
                    f"({TAKEN}). "
                    "This session's ref has been given back."
                )

    # The local half. Atomic too, but only against this machine -- which is why it is second.
    #
    # ⚠️ The cut fails in two shapes and only one of them fails cleanly, measured 2026-10-19. A
    # *branch name* already taken fails before anything is created. A *tree directory* already
    # taken fails after the branch is created -- `Preparing worktree (new branch …)`, then
    # `fatal: … already exists` -- so the refusal leaves a local branch pointing at the base with
    # no tree and no commits. That residue is a false claim rather than cosmetic: a pre-filter
    # matching the item's number against the ref tail reads it as *taken* forever, including
    # after the real claim lands and its tree is removed, so the item is skipped on behalf of a
    # session that never held it. Hence whether this call made the branch is what decides whether
    # it may be deleted after: deleting unconditionally would delete somebody else's.
    cut = git(root, "branch", branch, base, check=False)
    made_branch = cut.returncode == 0
    if made_branch:
        cut = git(root, "worktree", "add", str(tree), branch, check=False)
    if cut.returncode != 0:
        left = _give_back_cut(
            root, remote, branch, _checked_out_at(root, branch) if made_branch else None,
            published=published, made_branch=made_branch,
        ) if _release_on_tree_failure else []
        raise ClaimError(
            f"refused: the ref was claimed but no tree could be cut: {cut.stderr.strip()} ({CUT})"
            + (f"\n{_not_whole(left)}" if left else "")
        )
    try:
        # ⛔ The base is recorded where the grouping composed it, because nothing reading the claim
        # later is handed the item: `status` and the sweep read the record and never derive it
        # again.
        if grouped:
            record_base(root, branch, cut_from)
        if rules_split:
            record_split(root, branch)
        if grouping_run:
            record_run(root, branch, grouping_run)
        if no_item:
            record_no_item(root, branch)
        _record_claim(tree, branch, item, no_item=no_item)
        # ⛔ Which session took the claim, recorded in the tree's own metadata so it lives and dies
        # with the tree: every check on the item reads it (§ 10 → The session holding a claim).
        holding_line = _record_holder(tree, session)
    except ClaimError as unrecorded:
        left = _give_back_cut(root, remote, branch, _checked_out_at(root, branch) or tree,
                              published=published, made_branch=True)
        raise ClaimError(
            f"refused: the tree for `{branch}` was cut at {tree}, and the claim could not be "
            f"recorded: {unrecorded}.\n"
            "A claim with no holder record reads as held by nobody "
            "(schema.md § 10 → The session holding a claim).\n"
            + (_not_whole(left) if left else "What the start made is given back. Clear the cause "
               "and take the item again.")
        ) from unrecorded

    where = "published and cut" if published else "cut (local-only: the project has no remote)"
    said = f"claimed `{branch}`: {where} from `{cut_from}`, tree at {tree}."
    note = None if grouped or stated_base else absent_note(
        root, remote, grouping_value=grouping_value, grouping=grouping,
        skills_root=skills_root, base=cut_from,
    )
    if note and order_note:
        note = f"{note} Whether an earlier value is unbranched: {order_note}."
    import awake  # noqa: PLC0415

    kept = awake.start_for_claim(holder_of(session), str(tree))
    return "\n".join([f"{said} {note}" if note else said, holding_line,
                      *([f"awake: {kept}"] if kept else []), *split_lines])


def _give_back_cut(
    root: str | Path, remote: str, branch: str, tree: str | None, *,
    published: bool, made_branch: bool,
) -> list[str]:
    left: list[str] = []
    at = f"git -C {shlex.quote(str(root))}"
    if published:
        dropped = git(root, "push", remote, "--delete", branch, check=False)
        if dropped.returncode != 0:
            clear = f"`{at} push {remote} --delete {branch}`"
            try:
                if remote_ref_sha(root, remote, branch) is not None:
                    left.append(f"still there: the ref `{branch}` on {remote} "
                                f"({dropped.stderr.strip()}); clear it with {clear}")
            except ClaimError as unread:
                left.append(f"unread: whether the ref `{branch}` is still on {remote} ({unread}); "
                            f"where it is, clear it with {clear}")
    if tree is not None:
        removed = git(root, "worktree", "remove", "--force", tree, check=False)
        git(root, "worktree", "prune", check=False)
        if Path(tree).exists():
            left.append(f"still there: the tree {tree} ({removed.stderr.strip()}); clear it with "
                        f"`{at} worktree remove --force {shlex.quote(tree)}`")
    if made_branch and _local_branch(root, branch):
        deleted = git(root, "branch", "-D", branch, check=False)
        if _local_branch(root, branch):
            left.append(f"still there: the local branch `{branch}` ({deleted.stderr.strip()}); "
                        f"clear it with `{at} branch -D {branch}`")
    return left


def _not_whole(left: list[str]) -> str:
    return "\n".join(["It was not given back whole. Clear what is left, then take the item again.",
                      *(f"- {one}." for one in left)])


def holder_of(session: str | None) -> str:
    import holder  # noqa: PLC0415

    return holder.identity() if session is None else session


def _require_no_item(item: str | None, branch: str | None, tree: str | None) -> None:
    if item:
        raise ClaimError(f"refused: `--no-item` says the claim has no issue behind it, and "
                         f"`--item {item}` names one ({NO_ITEM_CITATION}).")
    if not (branch and tree):
        raise ClaimError("refused: `--no-item` derives no name, so it needs `--branch` and "
                         f"`--tree` ({NO_ITEM_CITATION}).")


def _record_claim(tree: str | Path, branch: str, item: str | None, *, no_item: bool) -> None:
    import holder  # noqa: PLC0415 -- the one writer of what a claimed tree records

    named = None if no_item else item or holder.item_of(branch)
    try:
        written = holder.write_claim(tree, branch, named)
    except OSError as failed:
        raise ClaimError(
            f"the claim's own record could not be written ({type(failed).__name__}: {failed})"
        ) from failed
    if written is None:
        raise ClaimError(_unplaced(tree))


def _unplaced(tree: str | Path) -> str:
    return (f"{tree} is there, and git's metadata directory for it could not be read"
            if Path(tree).exists() else f"nothing is at {tree}")


def _record_holder(tree: str | Path, session: str | None) -> str:
    """Record the taking session as the tree's holder, and the `holder:` line saying so."""
    import holder  # noqa: PLC0415 -- the one writer of the holder record

    asker = holder.identity() if session is None else session
    if not asker:
        return (f"holder: none recorded: this session carries no readable identity "
                f"({holder.SESSION_ENV} unset), so the claim is read as every claim was before a "
                f"holder was recorded ({holder.CITATION}).")
    try:
        written = holder.record(tree, asker)
    except OSError as failed:
        raise ClaimError(
            f"the holder record could not be written ({type(failed).__name__}: {failed})"
        ) from failed
    if written is None:
        raise ClaimError(_unplaced(tree))
    return (f"holder: this session ({holder.short(asker)}) is recorded as holding the claim; only "
            f"it enters the tree and writes the item's stores ({holder.CITATION}).")


# The identity § 3's `assign` writes where no map answers: the one the tracker authenticates as,
# in the spelling every adapter translates for itself.
AUTHENTICATED = "@me"

# How every assignee line opens, so a role reading the output finds it without parsing prose.
ASSIGNEE_LINE = "assignee:"


def _load_tracker_port(configuration: config.Config) -> port.Port:
    """The tracker port over a configuration already read. A seam the self-test replaces."""
    import _ports as port  # noqa: PLC0415 -- only `take` with an item needs the tracker

    return port.Port(configuration, port.port_spec())


def tracker_identifier(item: str, *, skills_root: str | Path = ".") -> str:
    """The item as the tracker's own `item_number` answers it, which every name here derives from.

    ⛔ **Read before the branch, the tree and the by-item lookup are derived**, so two forms of
    one item cannot publish two names: on a tracker whose identifier is a key, `693` and
    `<KEY>-693` would otherwise slug to two refs, and `refs_for_item` matches neither from the
    other -- two sessions holding one item, each believing the claim is free. The answer is the
    operation's, which makes no host call, so `status` asks it as cheaply as `take` does.

    A refusal is a stop naming what the tracker said, never the argument used as given. Where
    nothing can answer -- no configuration, or a tracker with no `item_number` -- the item is
    the argument, which is § 3's fallback for that operation.
    """
    import config  # noqa: PLC0415 -- only a command with an item needs the configuration

    configuration, _why = config.read_or_why(str(skills_root))
    if configuration is None:
        return item
    tracker = _load_tracker_port(configuration)
    if not tracker.implements("item_number"):
        return item
    try:
        outcome = tracker.invoke("item_number", item)
    except config.ConfigError as refused:
        raise ClaimError(
            f"refused: the tracker does not read {item!r} as an item, so no branch can be "
            f"named for it: {refused}"
        ) from refused
    answered = str(outcome.result).strip() if outcome.performed and outcome.result else ""
    return answered or item


# --------------------------------------------------------------------------------------------
# An item routed to the person (§ 7 -> An item routed to the person)
# --------------------------------------------------------------------------------------------

# Where an item's own answer carries the words a route is matched on, in the host's own field
# names: a label list, and a type, at the top or under `fields`.
ROUTE_FIELDS = ("labels", "type", "issuetype", "issue_type")

# What reads an item's labels and type: the words, or a `ClaimError` naming why they went unread.
WordsReader = Callable[[str], list[str]]


@dataclass
class Route:
    """§ 7's route for one item, read off the item itself.

    `person` is None where the route went unread, and `why` then says why: an unread route is
    never read as *not the person's* by a caller that would otherwise ask a person about it, nor
    as *the person's* by one that would otherwise hand work back.
    """

    person: bool | None
    answer: Mapping[str, object] | None = None
    why: str | None = None

    def line(self) -> str:
        if self.person is None:
            return f"route: unread: {self.why}"
        if self.person:
            return "route: the person's, by hand (§ 7)."
        detail = (self.answer or {}).get("detail")
        return f"route: not the person's: {detail}"


def _words_from_tracker(skills_root: str | Path) -> WordsReader:
    """The tracker's `read_item`, read for the words § 7's routes match on."""
    import config  # noqa: PLC0415 -- only a route read needs the configuration
    import _ports as port  # noqa: PLC0415 -- only a route read needs the tracker

    def read(item: str) -> list[str]:
        configuration, why = config.read_or_why(str(skills_root))
        if configuration is None:
            raise ClaimError(why or "no configuration is stated at the skills root")
        tracker = _load_tracker_port(configuration)
        if not tracker.implements("read_item"):
            raise ClaimError("this tracker cannot be asked for an item")
        try:
            answered = tracker.invoke("read_item", item)
        except config.ConfigError as refused:
            raise ClaimError(str(refused)) from refused
        if not answered.performed:
            raise ClaimError(str(answered.detail))
        held = config.as_block(config.as_value(answered.result))
        places = [held, config.as_block(held.get("fields"))]
        words: list[str] = []
        for place in places:
            for key in ROUTE_FIELDS:
                words += port._named_words(place.get(key))  # noqa: SLF001 -- the port's one reader
        return words

    return read


# How long a route read may wait on the tracker before it is unread. ⚠️ The hooks that read a route
# run under their own timeout, so this bound is what keeps a slow tracker from silencing the hook
# whole -- a goal arm cut off by its hook gives no answer at all, which reads as a goal met.
ROUTE_TIMEOUT_SECONDS = 10.0

# What `claim.py route` exits with: the person's, not the person's, and unread. ⚠️ Not 2, which
# argparse spends on a malformed invocation and which would read as the same unread answer.
ROUTE_EXITS = {True: 0, False: 3, None: 4}


def person_route_stated(configuration: config.Config) -> bool:
    """Whether the project states any route to the person at all (§ 7)."""
    import config  # noqa: PLC0415 -- only a route read needs the configuration

    stated = configuration.get(config.ROUTES_KEY)
    return isinstance(stated, list) and any(
        isinstance(entry, dict) and entry.get("kind") == config.PERSON_KIND for entry in stated
    )


def _bounded(read: WordsReader, item: str, timeout: float | None) -> list[str]:
    """`read(item)`, or a `ClaimError` where it has not answered within `timeout` seconds."""
    if timeout is None:
        return read(item)
    import threading  # noqa: PLC0415 -- only a bounded read needs a thread

    answered: list[list[str]] = []
    failed: list[BaseException] = []

    def run() -> None:
        try:
            answered.append(read(item))
        except BaseException as error:  # noqa: BLE001 -- carried back to the caller as is
            failed.append(error)

    # ⛔ A daemon, so a read the bound gave up on never holds the process open behind it.
    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout)
    if failed:
        raise failed[0]
    if not answered:
        raise ClaimError(f"the tracker did not answer within {timeout:.0f}s")
    return answered[0]


def route_of(
    item: str | None, *, skills_root: str | Path = ".", read: WordsReader | None = None,
    timeout: float | None = None,
) -> Route:
    """Whether § 7 routes `item` to the person, read from the item's own labels and type.

    ⛔ **Never raises.** Every reader of it is a reading that already has an answer without it --
    the claim's table, the goal arm's ledger -- so what it could not read is said and the caller
    keeps that answer. ⛔ **A project stating no route to the person is answered from its
    configuration alone**, with no tracker read, so it runs exactly as it did before the route
    existed. `item` is None where a branch names none readably, which is unread on a project
    that states a route to the person.
    """
    import config  # noqa: PLC0415 -- only a route read needs the configuration

    try:
        configuration, why = config.read_or_why(str(skills_root))
        if configuration is None:
            return Route(None, why=why or "no configuration is stated at the skills root")
        if not person_route_stated(configuration):
            return Route(False, answer={
                "detail": "this project states no route to the person, so nothing was read (§ 7)."
            })
        if not item:
            return Route(None, why="no item could be read off the branch to read its route")
        named = item if read else tracker_identifier(item, skills_root=skills_root)
        words = _bounded(read or _words_from_tracker(skills_root), named, timeout)
        answer = configuration.route_for(words)
    except ClaimError as unread:
        return Route(None, why=f"item {item}'s labels and type went unread: {unread}")
    except config.ConfigError as stopped:
        return Route(None, why=f"item {item}'s route is a stop: {stopped}")
    except Exception as failed:  # noqa: BLE001 -- a reader failure is the same unread answer
        return Route(None, why=f"item {item}'s route went unread: {type(failed).__name__}")
    return Route(answer.get("kind") == config.PERSON_KIND, answer=answer)


# Each of these opens a line of the person's brief, so a reader of it finds the line by its word.
BRIEF_LINES = ("tree:", "branch:", "upstream:", "checks:", "commit:", "push:", "when done:")


def _configured_commands(configuration: config.Config) -> list[str]:
    """Every command the project states for its checks, quoted as stated, with where it is stated."""
    def entries(value: object) -> list[Mapping[str, object]]:
        return [one for one in value if isinstance(one, Mapping)] if isinstance(value, list) else []

    found: list[str] = []
    for entry in entries(configuration.get("host.checks")):
        workflow = entry.get("workflow")
        mirrors = [entry.get("mirrors")] + [job.get("mirrors") for job in entries(entry.get("jobs"))]
        found += [f"`{command}` (the host's run `{workflow}`)" for command in mirrors if command]
    for entry in entries(configuration.get("checks_local")):
        if entry.get("command"):
            found.append(f"`{entry['command']}` (`checks_local`, run by nothing but you)")
    return found


def _no_upstream(root: str | Path, tree: str, branch: str) -> str:
    settle = "Settle it before any push."
    if not tree_holds(root, tree, branch):
        return (f"unread: `{tree}` could not be read as a tree of this repository with "
                f"`{branch}` checked out. {settle}")
    stated = git(tree, "config", "--get", f"branch.{branch}.merge", check=False)
    if stated.returncode == 1:
        return "none, which is wanted: the first push names the remote branch below."
    if stated.returncode == 0:
        return (f"unread: `{stated.stdout.strip()}` is configured, and git could not resolve it. "
                f"{settle}")
    return f"unread: git could not read the configuration: {stated.stderr.strip()}. {settle}"


def brief(
    repo_root: str | Path, item: str, branch: str, tree: str, *,
    remote: str = "origin", skills_root: str | Path = ".",
) -> str:
    """The person's working brief for a claimed item routed to them (§ 7), from the tree as cut.

    ⛔ The tree and the branch are the ones the claim reported, never derived again here; the base
    and the upstream are read off the repository, and the commands off the configuration.
    """
    import config  # noqa: PLC0415 -- only the brief needs the configuration

    tree = tree_at(repo_root, tree)
    base, _recorded = base_branch(repo_root, remote, branch)
    upstream = git(tree, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}",
                   check=False)
    tracked = upstream.stdout.strip() if upstream.returncode == 0 else ""
    if not tracked:
        upstream_line = _no_upstream(repo_root, tree, branch)
    elif tracked.split("/", 1)[-1] == branch:
        upstream_line = f"`{tracked}`, this claim's own branch."
    else:
        upstream_line = (
            f"`{tracked}`, which is not this claim's branch: clear it with "
            f"`git -C {tree} branch --unset-upstream` before any push, or a bare push writes there."
        )
    configuration, why = config.read_or_why(str(skills_root))
    commands = _configured_commands(configuration) if configuration is not None else []
    if configuration is None:
        checks = [f"unread: {why or 'no configuration is stated at the skills root'}."]
    elif commands:
        checks = ["the commands this project configures, as configured:"] + [
            f"  - {command}" for command in commands
        ]
    else:
        checks = ["this project configures none."]
    lines = [
        f"Item {item} is yours to write by hand (§ 7 → An item routed to the person). "
        "Nothing was written into the tree.",
        f"tree: `{tree}`",
        f"branch: `{branch}`, cut from `{base}`",
        f"upstream: {upstream_line}",
        f"checks: {checks[0]}",
        *checks[1:],
        f"commit: `git -C {tree} add <paths>`, then `git -C {tree} commit`.",
        f"push: the first time `git -C {tree} push --set-upstream {remote} {branch}`, "
        f"then `git -C {tree} push`.",
        f"when done: invoke the finishing role on item {item} from the tree. It commits "
        "nothing of its own and names any uncommitted path for you to commit, pushes, opens "
        "the change and reads the host's runs; the reviewing role then records its findings and "
        "fixes none, so each one comes back to you; the merge is asked of you.",
    ]
    return "\n".join(lines)


def brief_misses(text: str, tree: str, branch: str) -> list[str]:
    """What a brief lacks of what § 7 says it carries; empty where it carries all of it."""
    missing = [f"no `{word}` line" for word in BRIEF_LINES
               if not any(line.startswith(word) for line in text.splitlines())]
    if f"`{tree}`" not in text:
        missing.append("the tree's path")
    if f"`{branch}`" not in text:
        missing.append("the branch")
    return missing


def _role_to_assign(configuration: config.Config, stated: str | None) -> tuple[str | None, str]:
    """`(the role whose holder is written, what the output says about the choice)`.

    ⛔ **The gate's role wins.** The identity the gate's `assignee_matches_role` compares against
    is the identity the start writes, so a role stated on the invocation is read only where the
    gate names none, and a stated role the gate overrides is named rather than dropped in silence
    (§ 27, § 5). A gate naming several roles names no one person an assignee can be, so no role
    is chosen among them and the output says so.
    """
    gated = configuration.assignee_roles()
    if len(gated) > 1:
        named = ", ".join(repr(one) for one in gated)
        return None, (
            f"the gate's `assignee_matches_role` names several roles ({named}), "
            "and one assignee cannot be each"
        )
    if gated:
        if stated and stated != gated[0]:
            return gated[0], (
                f"; `--assign-role` {stated!r} was not used, the gate comparing against "
                f"{gated[0]!r}"
            )
        return gated[0], ""
    if stated:
        return stated, ""
    return None, (
        "no role was named to look up: neither `--assign-role` nor an "
        "`assignee_matches_role` entry in `readiness` states one"
    )


def _identity_to_assign(configuration: config.Config, stated: str | None) -> tuple[str, str]:
    """`(who, where it came from)`: the map's answer for the role, or the authenticated identity.

    Every way the lookup stops falls back to the authenticated identity, and the second element
    says which stop it was. § 27 admits the session's own identity for a write about who *took*
    an item and never for the comparison, so the fallback is stated rather than silent.
    """
    import config  # noqa: PLC0415 -- only `take` with an item needs the configuration

    fallback = f"the identity the tracker authenticates as (`{AUTHENTICATED}`)"
    if configuration.get(f"{config.PEOPLE_KEY}.carrier") == "none":
        return AUTHENTICATED, (
            f"{fallback}, because the project carries no role-to-person map "
            f"(`{config.PEOPLE_KEY}.carrier: none`)"
        )
    role, note = _role_to_assign(configuration, stated)
    if not role:
        return AUTHENTICATED, f"{fallback}, because {note}"
    try:
        answer = configuration.person_for(role)
    except config.ConfigError as error:
        return AUTHENTICATED, f"{fallback}, because the map lookup for {role!r} stopped: {error}"
    if answer.get("key") != "handle":
        # ⛔ Only a handle is an account the tracker can assign. A field value or a label is where
        # this project writes a person instead, and handing one to `assign` names nobody.
        return AUTHENTICATED, (
            f"{fallback}, because the map for {role!r} reads people by `{answer.get('key')}` "
            "rather than `handle`, which `assign` cannot write"
        )
    identity = str(answer.get("identity"))
    return identity, (
        f"`{identity}`, the role-to-person map's answer for {role!r} "
        f"(`{config.PEOPLE_KEY}.source` {answer.get('source')!r}, key `handle`){note}"
    )


# The person's two answers to a take-over (§ 10): the identity written beside the existing
# assignee, or in their place.
TAKE_OVER_KEEP = "keep"
TAKE_OVER_REPLACE = "replace"
TAKE_OVER = (TAKE_OVER_KEEP, TAKE_OVER_REPLACE)

# How a take the tracker held opens, so a role tells it from a ref that is taken.
HELD_ON_TRACKER = "held on the tracker"

# § 4.2's roles short of `in_flight`, in its own order. An item standing in any other role reads as
# under way or further on, whether or not this project maps `in_flight` itself.
SHORT_OF_IN_FLIGHT = ("initial", "ready")

# § 4.2's role an item nobody has started stands in.
INITIAL = "initial"

# The keys an assignee is matched on, across the shapes the adapters give one.
_PERSON_KEYS = ("id", "login", "username")


def _named_person(one: Mapping[str, object]) -> str:
    """An assignee by the most readable name its shape carries."""
    for key in ("login", "username", "name", "id"):
        value = one.get(key)
        if isinstance(value, str) and value:
            return value
    return "an assignee with no name"


def _names(group: list[dict[str, config.Value]]) -> str:
    return ", ".join(f"`{_named_person(one)}`" for one in group)


def same_person(one: Mapping[str, object], other: Mapping[str, object]) -> bool:
    """Whether two assignee shapes name one person, on any key both carry.

    The one match, so a start reading whose items are the person's own (§ 12) and a claim
    reading whose an item already is (§ 10) cannot disagree about who somebody is.
    """
    return any(
        isinstance(one.get(key), str) and one.get(key) and one.get(key) == other.get(key)
        for key in _PERSON_KEYS
    )


def claiming_identity(
    configuration: config.Config, tracker: port.Port, role: str | None
) -> tuple[dict[str, object] | None, str]:
    """`(the identity the claim would write, why it is unestablished)`, in an assignee's shape.

    The one reading of who the person taking an item is: a start putting the person's own items
    first (§ 12) asks it too, so the two cannot name different people.
    """
    who, _provenance = _identity_to_assign(configuration, role)
    if who != AUTHENTICATED:
        handle = who.lstrip("@")
        # Every key an adapter matches a person on, the map's handle being whichever one this
        # tracker addresses people by: a login, a username, or an account id.
        return {"id": handle, "login": handle, "username": handle}, ""
    if not tracker.implements("read_identity"):
        return None, f"`read_identity` is unavailable here, so {tracker.fallback('read_identity')}"
    outcome = tracker.invoke("read_identity")
    if not outcome.performed or not isinstance(outcome.result, dict):
        return None, f"`read_identity` did not answer: {outcome.detail}"
    return dict(outcome.result), ""


def tracker_hold(
    item: str,
    *,
    skills_root: str | Path = ".",
    role: str | None = None,
    landed_change: bool = False,
    notes: list[str] | None = None,
    already_ours: list[str] | None = None,
) -> str | None:
    """What the tracker says against taking `item`, or `None` where it says nothing (§ 10).

    `landed_change` is whether a change under the item has already landed, which places an item
    past `in_flight` legitimately: a second change under it is an ordinary take, so only
    `in_flight` itself holds it then. `notes` collects what the reading did not take and does not
    hold the take on -- a project that maps no status to a role has no status to read.
    `already_ours` collects the assignees of an item read as unstarted and already this claim's
    own: standing in the `initial` role, assigned to the claiming identity alone. That item is not
    held, and the assignee line says it already read as ours rather than writing it again.

    Read once no ref claims the item and before this session's own is published. ⛔ **Every
    reading that could not be taken holds the take**, named unread: an item whose status or
    assignees went unread is never read as free. The ref stays the claim, and nothing here is
    read as one.
    """
    import config  # noqa: PLC0415 -- only `take` with an item needs the configuration

    configuration, stop = config.read_or_why(str(skills_root))
    if configuration is None:
        why = stop or f"no configuration was found at {str(skills_root)!r}"
        return f"{HELD_ON_TRACKER}: the tracker could not be addressed, {why}, so item {item}'s " \
            "status and assignees are unread."
    found: list[str] = []
    # Whether the status was read as `initial`: the one reading under which an item assigned to
    # this claim's own identity alone is unstarted rather than a possible orphan.
    unstarted = False
    try:
        tracker = _load_tracker_port(configuration)
        if not tracker.implements("read_item"):
            return (
                f"{HELD_ON_TRACKER}: `read_item` is unavailable here, so item {item}'s status "
                "and assignees are unread."
            )
        if not tracker.roles():
            if notes is not None:
                notes.append(
                    f"item {item}'s status was not read: no status here maps a role, so there is "
                    "no status to read and the take is not held on one"
                )
        else:
            held_role, word, unread_why = tracker.role_held(item)
            unstarted = held_role == INITIAL
            if held_role is None:
                found.append(f"its status is unread ({unread_why})")
            elif held_role not in SHORT_OF_IN_FLIGHT and (
                held_role == IN_FLIGHT or not landed_change
            ):
                found.append(
                    f"it stands in the `{held_role}` status (`{word}`), under way or further on, "
                    "with no ref claiming it"
                )
        outcome = tracker.invoke("read_item", item)
        if not outcome.performed or not isinstance(outcome.result, dict):
            found.append(f"its assignees are unread ({outcome.detail})")
        else:
            raw = outcome.result.get("assignees")
            if raw is None:
                found.append("its assignees are unread (the read carried no assignee field)")
            else:
                people = [dict(one) for one in config.as_list(raw) if isinstance(one, dict)]
                if people:
                    mine, unknown = claiming_identity(configuration, tracker, role)
                    others = [one for one in people if mine is None or not same_person(one, mine)]
                    ours = [one for one in people if mine is not None and same_person(one, mine)]
                    if mine is None:
                        found.append(
                            f"it is assigned to {_names(people)}, and whether that is the identity "
                            f"this claim would write is unestablished ({unknown})"
                        )
                    elif others:
                        found.append(f"it is assigned to {_names(others)}, not to this claim's identity")
                    if ours and not others and unstarted:
                        # ⛔ Unstarted and already ours: a tracker assigning new items to their
                        # filer reads every self-filed item this way, so it is no evidence of work
                        # under way and holds nothing (§ 10).
                        if already_ours is not None:
                            already_ours.extend(_named_person(one) for one in ours)
                    elif ours and not others:
                        found.append(
                            f"it is assigned to {_names(ours)}, the identity this claim would write, "
                            "with no ref claiming it: a possible orphan or an item started by hand"
                        )
    except Exception as error:  # noqa: BLE001 -- a reading that raised is unread, never free
        found.append(f"the reading raised {error.__class__.__name__}: {error}")
    if not found:
        return None
    return (
        f"{HELD_ON_TRACKER}: item {item} is not claimed, because "
        + "; and ".join(found)
        + ". An item the ordering picked is skipped and named; an item named on the invocation is "
        "put to the person, and `--take-over keep` or `--take-over replace` carries their answer."
    )


def already_ours_line(item: str, ours: list[str]) -> str:
    """The assignee line for an item the tracker read as unstarted and already this claim's (§ 10).

    Nothing is written: the item already says on the tracker what the claim would have it say.
    """
    names = ", ".join(f"`{one}`" for one in ours)
    return (
        f"{ASSIGNEE_LINE} not rewritten: item {item} already read as ours, assigned to {names}, "
        "the identity this claim would write, in its `initial` status. Nothing was written."
    )


def assign_claimed(
    item: str,
    *,
    skills_root: str | Path = ".",
    role: str | None = None,
    take_over: str | None = None,
) -> str:
    """Write the assignee beside a claim already taken, and say what was written or why not.

    `take_over` is the person's answer where the tracker held the take (§ 10): `keep` writes
    beside the existing assignee, `replace` in their place, and the line says what the item reads
    afterwards.

    ⛔ **Nothing here can undo the claim.** The ref is the claim and the assignee sits beside it
    (§ 10). A write that could not be made is reported in words the reply carries, the claim
    stands, and a failed write is never reported as written. Every exit is a line, never a raise.
    """
    import config  # noqa: PLC0415 -- only `take` with an item needs the configuration

    stands = "The claim stands; the assignee was not written."
    configuration, stop = config.read_or_why(str(skills_root))
    if configuration is None:
        why = stop or f"no configuration was found at {str(skills_root)!r}"
        return f"{ASSIGNEE_LINE} not written: the tracker could not be addressed, {why}. {stands}"
    who, provenance = _identity_to_assign(configuration, role)
    replace = take_over == TAKE_OVER_REPLACE
    try:
        tracker = _load_tracker_port(configuration)
        if not tracker.implements("assign"):
            return (
                f"{ASSIGNEE_LINE} not written: `assign` is unavailable here, so "
                f"{tracker.fallback('assign')} {stands}"
            )
        outcome = (
            tracker.invoke("assign", item, who, replace=True) if replace
            else tracker.invoke("assign", item, who)
        )
    except Exception as error:  # noqa: BLE001 -- any failure is reported, never raised past the claim
        return (
            f"{ASSIGNEE_LINE} not written: the write raised {error.__class__.__name__}: "
            f"{error}. {stands}"
        )
    if outcome.performed:
        written = f"{ASSIGNEE_LINE} written on item {item} as {provenance}."
        if take_over is None:
            return written
        # ⛔ What the write left, read back off the item the port answered with, so the line says
        # which of the person's answers was carried out rather than which was asked for (§ 10).
        result = outcome.result
        raw = result.get("assignees") if isinstance(result, dict) else None
        people: list[config.Value] = raw if isinstance(raw, list) else []
        left = [_named_person(one) for one in people if isinstance(one, dict)]
        now = ", ".join(f"`{one}`" for one in left) if left else "nobody it could name"
        asked = "replace" if replace else "keep"
        return f"{written} Taken over, asked to {asked} the existing assignee; the item now reads {now}."
    kind = "failed" if outcome.failed else "was not performed"
    return f"{ASSIGNEE_LINE} not written: the write {kind}: {outcome.detail} {stands}"


# How a release that stopped with the ref already gone opens, read by the command to tell it
# from a refusal that left the claim whole.
NOT_RELEASED_WHOLE = "not released whole"

# How every status line opens, for the reason the assignee line has an opening of its own.
STATUS_LINE = "status:"

# § 4.2's role an item under way stands in, which a taken claim advances the item to.
IN_FLIGHT = "in_flight"

# How a status line opens its reason where the move is the person's: the starting role puts it
# to them rather than reporting a refusal.
ASK_PERSON = "ask the person:"

# § 32's trigger a release of an unlanded claim asks for a step back on.
CLAIM_RELEASED = "claim_released"


def _status_moved(
    item: str,
    skills_root: str | Path,
    move: Callable[[port.Port], port.Outcome | str],
    verb: str,
    stands: str,
) -> str:
    """Ask the port for one move of `item`'s status, and say what moved or why nothing did.

    `move` answers with the port's outcome, or with the reason it asked the port for nothing.

    ⛔ **Every exit is a line, never a raise**, for `assign_claimed`'s reason: the move sits
    beside the claim and outside it, so nothing here can undo a claim or hold up a release.
    """
    import config  # noqa: PLC0415 -- only a claim with an item needs the configuration

    configuration, stop = config.read_or_why(str(skills_root))
    if configuration is None:
        why = stop or f"no configuration was found at {str(skills_root)!r}"
        return f"{STATUS_LINE} not moved: the tracker could not be addressed, {why}. {stands}"
    try:
        tracker = _load_tracker_port(configuration)
        outcome = move(tracker)
        if isinstance(outcome, str):
            return f"{STATUS_LINE} not moved: {outcome} {stands}"
        word = tracker.status_named(outcome.to_role, item) if outcome.to_role else None
    except Exception as error:  # noqa: BLE001 -- any failure is reported, never raised past the claim
        return (
            f"{STATUS_LINE} not moved: the move raised {error.__class__.__name__}: "
            f"{error}. {stands}"
        )
    if outcome.performed:
        named = f" (`{word}`)" if word else ""
        return f"{STATUS_LINE} item {item} {verb} the `{outcome.to_role}` status{named}."
    why = outcome.detail if outcome.detail.rstrip().endswith(".") else f"{outcome.detail.rstrip()}."
    return f"{STATUS_LINE} not moved: {why} {stands}"


def advance_claimed(item: str, *, skills_root: str | Path = ".") -> str:
    """Advance a claimed item to the `in_flight` role, and say that it moved or why it did not.

    ⛔ **By role and through the port** (§ 4.2): which status word that is, whether this project
    maps one and who may write it are the port's answers, reported as they came back.

    ⛔ **Only over an item read short of that role.** The item's own role is read here, where it
    is acted on (§ 32), and an item standing at or past `in_flight` is left where it is: writing
    `in_flight` over a later role is a step backwards, which § 32 lets no advance perform. An
    item whose role could not be read is not moved either.
    """

    def asked(tracker: port.Port, stands_in: str) -> port.Outcome | str:
        # The port's own answer, with the status the item was read in said beside a refusal.
        outcome = tracker.advance_to(IN_FLIGHT, item)
        if outcome.performed or not stands_in:
            return outcome
        detail = outcome.detail.rstrip()
        return f"{detail if detail.endswith('.') else detail + '.'} {stands_in}"

    def move(tracker: port.Port) -> port.Outcome | str:
        role, word, why = tracker.role_held(item)
        stands_in = f"Item {item} is in the `{role}` status (`{word}`)." if role else ""
        if tracker.status_named(IN_FLIGHT, item) is None:
            # No status to stand short of: the port's own answer for an unmapped role, or for
            # an item whose type is unread under a workflow per type.
            return asked(tracker, stands_in)
        if role is None:
            return (
                f"the status item {item} holds could not be read ({why}), and an advance is "
                f"asked for only over an item read short of `{IN_FLIGHT}`."
            )
        if role == IN_FLIGHT:
            return f"item {item} already stands in the `{IN_FLIGHT}` status (`{word}`)."
        if role not in tracker.roles_before(IN_FLIGHT, item):
            return (
                f"item {item} stands in the `{role}` status (`{word}`), which is not short of "
                f"`{IN_FLIGHT}`: moving it there is a step backwards, and only a reverse edge "
                "§ 32 rules performs one."
            )
        import _ports as port  # noqa: PLC0415 -- see `_load_tracker_port`

        if tracker.status_writer(IN_FLIGHT, item) == port.ORDERER:
            # ⛔ The person's move on this item's workflow (§ 4.2): put to them, never refused
            # in silence, and made only on their recorded go.
            return (
                f"{ASK_PERSON} the `{IN_FLIGHT}` status (`{tracker.status_named(IN_FLIGHT, item)}`) "
                f"on item {item}'s workflow is written by `{port.ORDERER}`, the person. Ask them, "
                f"and on their go move it with `port.py --advance-to {IN_FLIGHT} --argument {item} "
                "--approval <where their answer is recorded>`."
            )
        return asked(tracker, stands_in)

    return _status_moved(item, skills_root, move, "advanced to", "The claim stands.")


def step_back_released(item: str, *, skills_root: str | Path = ".") -> str:
    """Ask for the step back § 32 rules for a claim released with its work unlanded.

    ⛔ **Asked for as a reversal, on its trigger, and never as an advance to wherever the item
    was.** A project ruling no edge for `claim_released` has the ask refused with the key named.

    ⛔ **Only over an item read in `in_flight`**, which is where a claim puts one. An item
    somebody closed, dropped or moved on while it was claimed is not where the claim left it, so
    stepping it to the edge's role would overwrite a move this release knows nothing about.
    """

    def move(tracker: port.Port) -> port.Outcome | str:
        role, word, why = tracker.role_held(item)
        if role is None:
            return (
                f"the status item {item} holds could not be read ({why}), and a step back is "
                f"asked for only over an item read in `{IN_FLIGHT}`."
            )
        if role != IN_FLIGHT:
            return (
                f"item {item} stands in the `{role}` status (`{word}`), not in the "
                f"`{IN_FLIGHT}` status a claim advances an item to, so no step back is asked for."
            )
        return tracker.revert_to(CLAIM_RELEASED, item)

    return _status_moved(item, skills_root, move, "stepped back to", "The claim is released.")


def landed_before_release(
    root: str | Path,
    branch: str,
    remote: str = "origin",
    integration: str | None = None,
    tree_dir: str | Path | None = None,
) -> bool | None:
    """Whether the claim's work landed, read **before** the release removes what answers it.

    `None` where no claim is standing to read or the reading stopped: an unread landing is not
    an unlanded one, and a step back is asked for on the second alone (§ 2's rule that absence of
    signal is not an answer).

    ⛔ Who occupies the tree is not asked: the session releasing its own landed claim holds a fresh
    lease on it, which reads live before the host's record of the merge is reached, and the landing
    then read as *no* wherever the base had moved on since.
    """
    try:
        standing = status(root, branch, remote, integration, tree_dir, occupant_arms=False)
    except ClaimError:
        return None
    if standing.liveness is None:
        return None
    if standing.liveness.landed:
        return True
    return False if standing.taken else None


def given_up(root: str | Path, branch: str, landed: bool | None) -> None:
    """Take a claim released before its work landed off what its session is read as standing on.

    ⛔ On a landing read as *no* alone: one that landed, or went unread, stays the session's, since
    work found after it belongs to that item (§ Nothing is deferred).
    """
    if landed is False:
        import holder  # noqa: PLC0415 -- the release alone asks for it

        holder.forget(root, branch)


def released_status_line(
    branch: str, landed: bool | None, *, keep_ref: bool, skills_root: str | Path = ".",
    no_item: bool = False,
) -> str:
    """The status line a release prints: the step back where one is owed, or why none was asked.

    ⛔ **Only an unlanded claim that was given up asks for anything.** A landed claim's item is
    moved by the merge's own route, a kept ref is a claim still standing, and a landing nobody
    could read is no ground for a move.
    """
    item = None if no_item else item_in_branch(branch)
    if not item:
        return f"{STATUS_LINE} not moved: `{branch}` names no item to step back."
    if landed:
        return (
            f"{STATUS_LINE} not moved: the work on `{branch}` landed, so no step back is asked "
            "for and the item's move is the merge's."
        )
    if landed is None:
        return (
            f"{STATUS_LINE} not moved: whether the work on `{branch}` landed went unread -- no "
            "claim was standing to read, or the reading stopped -- so no step back was asked "
            f"for on item {item}."
        )
    if keep_ref:
        return (
            f"{STATUS_LINE} not moved: the ref of `{branch}` is kept, so the claim on item "
            f"{item} still stands and no step back is asked for."
        )
    return step_back_released(item, skills_root=skills_root)


def _stop_group(proc: subprocess.Popen[bytes]) -> None:
    """End a command and everything it started in its own process group."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            # A group whose members are all gone answers with either, by platform.
            pass
        try:
            proc.wait(timeout=GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            continue


def _run_for_tree(
    root: str | Path, tree: str | Path, command: str, bound: float | None,
    stderr: int | None = None,
) -> tuple[str, str, str | None]:
    """`run_at_checkout` told which tree it is for, in `MJOLNIR_TREE`."""
    return run_at_checkout(
        root, command, bound, {TREE_VARIABLE: os.path.realpath(tree)}, stderr=stderr
    )


def run_at_checkout(
    root: str | Path,
    command: str,
    bound: float | None,
    variables: dict[str, str] | None = None,
    stderr: int | None = None,
) -> tuple[str, str, str | None]:
    """`(what it printed, what it complained, why it did not succeed)`, the last None where it did.

    The command runs at the repository's main checkout with `variables` added to its environment.
    `stderr` is where its error stream goes, unstated being a stream of its own.

    ⚠️ Its output goes to files and not to pipes: a process the command leaves behind holds a pipe
    open, and reading one to its end would wait on that process rather than on the command.
    """
    where = main_checkout(root)
    environment = dict(os.environ)
    environment.update(variables or {})
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as complaint:
        try:
            # A group of its own, so that stopping it reaches what the shell started.
            proc = subprocess.Popen(
                command,
                shell=True,
                cwd=where,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=stderr if stderr is not None else complaint,
                start_new_session=True,
            )
        except OSError as error:
            return "", "", f"it could not be started: {error}"
        late = False
        try:
            proc.wait(timeout=bound)
        except subprocess.TimeoutExpired:
            late = True
            _stop_group(proc)
        except BaseException:
            # A person interrupting the release interrupts this too: it is in a group of its own,
            # so their signal reaches this process and not that one.
            _stop_group(proc)
            raise
        output.seek(0)
        complaint.seek(0)
        said = output.read().decode("utf-8", "replace")
        complained = complaint.read().decode("utf-8", "replace")
    if late:
        return said, complained, f"it did not finish in {bound:.0f}s and was stopped"
    # Read through `poll`, which answers the code the wait above already collected.
    code = proc.poll()
    if code != 0:
        return said, complained, f"it exited {code}"
    return said, complained, None


def resources_listed(
    root: str | Path, command: str, bound: float
) -> tuple[list[tuple[str, str]], list[str], str | None]:
    """`(each (tree, resource) the listing printed, lines naming no tree, why it went unanswered)`.

    The listing is § 10's `resources_running`, read here and nowhere else. A line is the tree's
    path, a tab, and the resource; a relative path is read against the main checkout, where the
    command runs. A failed, unstartable or late listing is unanswered, never nothing running.
    """
    said, complained, why = run_at_checkout(root, command, bound)
    if why is not None:
        return [], [], why + _ended(complained)
    base = main_checkout(root)
    pairs: list[tuple[str, str]] = []
    unread: list[str] = []
    for line in said.splitlines():
        if not line.strip():
            continue
        tree, tab, resource = line.partition("\t")
        if not tab or not tree.strip() or not resource.strip():
            unread.append(" ".join(line.split()))
            continue
        pairs.append(
            (os.path.realpath(os.path.join(base, tree.strip())), " ".join(resource.split()))
        )
    return pairs, unread, None


def _ended(said: str) -> str:
    """The end of what a command said, for a refusal to carry."""
    end = " ".join(said.split())[-SAID_CHARACTERS:]
    return f"; it ended with: {end}" if end else ""


def tear_down(
    root: str | Path, tree: str | Path, command: str, bound: float | None = None
) -> str | None:
    """Run the project's teardown for `tree`. None where it succeeded, else why it did not.

    The rule is § 10's *The teardown a removal runs first* and is not restated here.
    """
    if bound is not None and bound < TEARDOWN_FLOOR_SECONDS:
        return (
            f"it did not run: {max(bound, 0):.0f}s were left of the time this run may take, and "
            f"it is not started with less than {TEARDOWN_FLOOR_SECONDS}s"
        )
    said, _, why = _run_for_tree(root, tree, command, bound, stderr=subprocess.STDOUT)
    return None if why is None else why + _ended(said)


def read_resource_up(
    root: str | Path, tree: str | Path, command: str, left: float | None = None
) -> tuple[str, str | None]:
    """`(what the tree's resource check says is up, why it went unanswered)`.

    The rule is § 10's *The resource a tree started* and is not restated here. `left` is how many
    seconds the caller has, unstated where nothing bounds it but the check's own limit.
    """
    up, why = resources_up(root, tree, command, left)
    return ", ".join(up), why


def resources_up(
    root: str | Path, tree: str | Path, command: str, left: float | None = None
) -> tuple[list[str], str | None]:
    """`(each resource the tree's check prints, one per line, why it went unanswered)`.

    The reading `read_resource_up` joins into one sentence, kept line by line for a caller that
    acts on each resource rather than naming them.
    """
    lines, why = lines_for_tree(root, tree, command, left)
    return [" ".join(line.split()) for line in lines], why


def lines_for_tree(
    root: str | Path, tree: str | Path, command: str, left: float | None = None
) -> tuple[list[str], str | None]:
    """`(each line the command prints for the tree, why it went unanswered)`, only its ends cut.

    Inside a line nothing is changed: one a stack left is handed back to the command that
    removes it, and a blank run collapsed would name something else.
    """
    bound = RESOURCE_UP_SECONDS if left is None else min(RESOURCE_UP_SECONDS, left)
    if bound < RESOURCE_UP_FLOOR_SECONDS:
        return [], (
            f"it was not asked: {max(bound, 0):.0f}s were left of the time this run may take"
        )
    said, complained, why = _run_for_tree(root, tree, command, bound)
    if why is not None:
        return [], why + _ended(complained)
    return [line.strip() for line in said.splitlines() if line.strip()], None


@dataclass(frozen=True)
class StackLeft:
    """What a project states about what a stopped stack leaves (§ 10 -> What a stopped stack
    leaves): the command that prints it, the one that removes one, and what is kept, with why."""

    listing: str
    remove: str | None = None
    kept: tuple[tuple[str, str], ...] = ()


def stack_left(stated: Callable[[str], object]) -> StackLeft | None:
    """§ 10's three leftover keys off a configuration's `get`, or None where none is listed."""
    listing = stated("branch_model.resource_left")
    if not isinstance(listing, str) or not listing.strip():
        return None
    remove = stated("branch_model.resource_remove")
    return StackLeft(
        listing,
        remove if isinstance(remove, str) and remove.strip() else None,
        tuple(
            (str(entry.get("matches")), str(entry.get("why")))
            for entry in map(_fields, _entries(stated("branch_model.resource_kept")))
        ),
    )


@dataclass(frozen=True)
class BeforeRemoval:
    """The commands a project states for a removal to run first (§ 10), each None where unstated."""

    teardown: str | None = None
    resource_up: str | None = None
    left: StackLeft | None = None


def stated_before_removal(
    skills_root: str | Path, root: str | Path
) -> tuple[BeforeRemoval, str]:
    """`(what the configuration states for this repository, what could not be read)`.

    ⛔ Read through the shared reader, by the command that performs the release rather than passed
    to it: a flag a caller leaves off is a command skipped with nothing saying so.

    ⛔ A configuration that is stated and does not resolve raises. Whether it states either command
    is then unknown, and the removal is the act that cannot be taken back.
    """
    try:
        import config  # noqa: PLC0415 -- every other subcommand runs without a configuration
    except Exception as error:  # noqa: BLE001 -- any failure is the answer here
        raise ClaimError(
            f"refused: the configuration reader could not be loaded ({error}), so whether this "
            "project states a resource check or a teardown is unknown, and so is what it states "
            "about what a stack leaves."
        ) from None
    loaded, stop = config.read_or_why(str(skills_root))
    if stop:
        raise ClaimError(
            "refused: this project's configuration did not resolve, so whether it states a "
            f"resource check or a teardown is unknown. {config.REFUSAL_PREFACE} {stop}"
        )
    if loaded is None:
        return BeforeRemoval(), (
            f"no configuration at `{skills_root}`, so no teardown and no resource check was read"
        )
    for key in loaded.root_keys:
        view = loaded.root(key)
        if Path(view.code_root).exists() and _same_repository(root, view.code_root):
            teardown = view.get("branch_model.teardown")
            resource_up = view.get("branch_model.resource_up")
            return BeforeRemoval(
                teardown if isinstance(teardown, str) else None,
                resource_up if isinstance(resource_up, str) else None,
                stack_left(view.get),
            ), ""
    return BeforeRemoval(), (
        f"the configuration at `{skills_root}` states no code root in this repository, so no "
        "teardown and no resource check was read"
    )


def kept_path(tree: str | Path) -> Path | None:
    """Where a person's choices to keep a leftover of `tree` are recorded, or None for no tree."""
    import holder  # noqa: PLC0415 -- the one reading of a tree's own metadata directory

    beside = holder.record_path(tree)
    return beside.with_name(KEPT_NAME) if beside is not None else None


def kept_by_person(tree: str | Path) -> dict[str, str]:
    """`{what is kept: the person's words}` for `tree`.

    ⛔ A record that is there and cannot be read raises: read as empty, it would remove what a
    person asked to keep.
    """
    where = kept_path(tree)
    if where is None or not where.exists():
        return {}
    unread = ""
    chosen: dict[str, str] = {}
    try:
        loaded: object = json.loads(where.read_text(encoding="utf-8"))
        entries = _fields(loaded).get("kept")
        if not isinstance(entries, list):
            unread = "it carries no list under `kept`"
        for entry in map(_fields, _entries(entries)):
            resource = _string(entry.get("resource"))
            if resource is None:
                unread = "an entry names no resource"
            else:
                chosen[resource] = _string(entry.get("why")) or ""
    except (OSError, ValueError) as error:
        unread = type(error).__name__
    if unread:
        raise ClaimError(
            f"refused: what a person chose to keep of `{tree}`'s stack is recorded at `{where}` "
            f"and could not be read ({unread}), so the tree and its claim are kept."
        )
    return chosen


def keep_resource(
    root: str | Path, tree: str | Path, resource: str, why: str, stated: StackLeft | None
) -> str:
    """Record that a person chose to keep `resource`, one line the tree's listing prints.

    ⛔ A line the listing does not print now is recorded all the same, and said: the choice comes
    before the release, whose teardown is what stops the stack, and a listing of what a stopped
    stack left may print nothing until then. A line that never prints costs nothing it names:
    `clear_left` then removes nothing it would otherwise have taken for this tree's.
    """
    import holder  # noqa: PLC0415 -- the one writer beside a tree's holder record

    if stated is None:
        raise ClaimError(
            "refused: this project states no `branch_model.resource_left`, so no release reads "
            "what a stack left and there is nothing to record a choice against (§ 10)."
        )
    if not why.strip():
        raise ClaimError("refused: --why carries the person's own words, and it is empty.")
    tree = tree if Path(tree).is_absolute() else Path(root) / tree
    where = kept_path(tree)
    if where is None:
        raise ClaimError(f"refused: `{tree}` is not a linked tree, so it holds no claim's stack.")
    lines, unanswered = lines_for_tree(root, tree, stated.listing)
    unseen = ""
    if unanswered is not None:
        unseen = f" The listing went unanswered, so it is not read as one of its lines: {unanswered}."
    elif resource.strip() not in lines:
        unseen = (
            f" The listing does not print it now; it prints: {'; '.join(lines) or 'nothing'}. "
            "Where the release does not find it either, it removes nothing of this stack's."
        )
    if not resource.strip():
        raise ClaimError("refused: --resource carries the line to keep, and it is empty.")
    with holder._locked(where):  # noqa: SLF001 -- the sibling record's own lock and replace
        kept = kept_by_person(tree)
        kept[resource.strip()] = " ".join(why.split())
        holder._write(where, {  # noqa: SLF001
            "kept": [{"resource": one, "why": words} for one, words in kept.items()]
        })
    return f"kept: the release of `{tree}` leaves `{resource.strip()}` and says why.{unseen}"


def _other_trees(root: str | Path, tree: str | Path) -> list[str]:
    """Every registered worktree but `tree` and its own attempt trees, the main checkout first."""
    own = {os.path.realpath(tree)}
    own.update(os.path.realpath(attempt) for attempt in attempt_trees(root, tree))
    listed = git(root, "worktree", "list", "--porcelain", "-z").stdout
    return [
        path for field_ in listed.split("\0") if field_.startswith("worktree ")
        if os.path.realpath(path := field_[len("worktree "):]) not in own
    ]


def clear_left(
    root: str | Path, tree: str | Path, stated: StackLeft,
    seconds_left: Callable[[], float] | None = None,
) -> list[str]:
    """Remove what `tree`'s stopped stack left, and say what became of each line it printed.

    The cases and their order are § 10's *What a stopped stack leaves* and are not restated here.

    ⛔ **A line another tree's listing also prints is that tree's too, and is kept**, so a listing
    that ignores the tree it is asked about removes nothing. ⛔ A tree whose listing went
    unanswered may print any line, so it keeps every line it was asked over.

    ⛔ **The second listing is the verdict on a removal, never the exit**: a command that failed on
    something already gone has removed it, and one that exited zero may have removed nothing.
    """
    def left() -> float | None:
        return seconds_left() if seconds_left is not None else None

    ran: list[str] = []

    def refuse(why: str) -> NoReturn:
        # ⛔ A removal that ran is said even where nothing read it back: the data may be gone.
        told = said + [f"the removal of `{line}` ran and was not read back" for line in ran]
        before = f"\nAlready done for its stack: {', '.join(told)}." if told else ""
        raise ClaimError(f"refused: {why}, so the tree `{tree}` and its claim are kept.{before}")

    said: list[str] = []
    printed, unanswered = lines_for_tree(root, tree, stated.listing, left())
    if unanswered is not None:
        refuse(f"what the stack of `{tree}` left on the machine went unanswered ({unanswered})")
    lines = sorted(set(printed), key=printed.index)
    if not lines:
        return ["nothing left by its stack"]
    chosen = kept_by_person(tree)
    unfound = [f"`{line}`" for line in chosen if line not in lines]
    owned: list[str] = []
    for line in lines:
        by_project = next((why for matches, why in stated.kept if re.search(matches, line)), None)
        if by_project is not None:
            said.append(f"kept `{line}`, which this project keeps: {by_project}")
        elif line in chosen:
            said.append(f"kept `{line}`, which the person chose to keep: {chosen[line]}")
        elif stated.remove is None:
            said.append(
                f"left `{line}`: this project states no `branch_model.resource_remove`, so "
                "nothing here removes it"
            )
        elif unfound:
            said.append(
                f"kept `{line}`: the person chose to keep {', '.join(unfound)}, which the listing "
                "does not print, so whether this is it could not be told"
            )
        else:
            owned.append(line)
    if not owned or stated.remove is None:
        return said
    shared: dict[str, str] = {}
    unread: list[str] = []
    for other in _other_trees(root, tree):
        remaining = left()
        if remaining is not None and remaining < RESOURCE_UP_FLOOR_SECONDS:
            refuse("the time this run may take ran out before every other tree was asked whether "
                   "what the stack left is its own too")
        theirs, why = lines_for_tree(root, other, stated.listing, remaining)
        if why is not None:
            unread.append(f"`{other}` ({why})")
        for line in theirs:
            shared.setdefault(line, other)
    ours: list[str] = []
    for line in owned:
        if line in shared:
            said.append(f"kept `{line}`, which `{shared[line]}` lists as its own too")
        elif unread:
            said.append(
                f"kept `{line}`: whether it is another tree's too could not be read for "
                f"{', '.join(unread)}"
            )
        else:
            ours.append(line)
    if not ours:
        return said
    failed: dict[str, str] = {}
    for line in ours:
        remaining = left()
        if remaining is not None and remaining < TEARDOWN_FLOOR_SECONDS:
            refuse("the time this run may take ran out before everything the stack left was "
                   "removed")
        output, _, why = run_at_checkout(
            root, stated.remove, remaining,
            {TREE_VARIABLE: os.path.realpath(tree), RESOURCE_VARIABLE: line},
            stderr=subprocess.STDOUT,
        )
        ran.append(line)
        if why is not None:
            failed[line] = why + _ended(output)
    after, unanswered = lines_for_tree(root, tree, stated.listing, left())
    if unanswered is not None:
        refuse("the removal of what the stack left ran and could not be read back "
               f"({unanswered})")
    ran.clear()
    said += [f"removed `{line}`, which its stack left" for line in ours if line not in after]
    still = [
        f"`{line}` ({failed.get(line, 'the removal exited zero')})"
        for line in ours if line in after
    ]
    if still:
        refuse(f"what the stack left is still there after its removal: {'; '.join(still)}")
    return said


def _refuse_occupied(doomed: str) -> None:
    """Raise where a session other than this one is working in the tree, or where nothing says.

    ⛔ Another *session*, not any process: this run's own helpers inherit the tree's directory and
    outlive its use of the tree, and counting them refused this command's own cleanup.
    `foreign_occupants` carries that reading and the measurement behind it.
    """
    occupants = foreign_occupants(doomed)
    # ⛔ Three answers, not two, and the two that are not "nobody" both refuse. An unreadable
    # open-file table is *unestablished*, never *idle* -- the arm's own rule, and here the
    # direction that matters, since reading it as idle removes the tree it could not clear.
    if occupants is None:
        raise ClaimError(
            f"refused: whether another session is working in `{doomed}` could not be read, "
            "and unreadable is not idle.\n"
            "The machine's open-file table was unavailable, so the reading that protects a "
            "sibling session could not be taken. Pass --force to remove the tree regardless."
        )
    if occupants:
        who = ", ".join(f"{command} ({pid})" for pid, command in occupants)
        raise ClaimError(
            f"refused: another session is working at or below `{doomed}`, which this release "
            f"would remove: {who}.\n"
            "§ 10 keeps a tree another session occupies. Wait for that session to finish, or "
            "pass --force — which here destroys whatever the tree holds that git does not "
            "track, not only a ref."
        )


def place_giver(skills_root: str | Path) -> Callable[[str], str]:
    """What `release` gives a removed tree's places back through: the lease store's own rule."""
    def give(tree: str) -> str:
        import _leases as leases  # noqa: PLC0415 -- the lease store's one implementation

        return leases.tree_giver(skills_root)(tree)

    return give


def release(
    root: str | Path,
    branch: str,
    tree: str | None = None,
    remote: str = "origin",
    integration: str | None = None,
    *,
    force: bool = False,
    keep_ref: bool = False,
    here: str | None = None,
    tree_dir: str | Path | None = None,
    teardown: str | None = None,
    resource_up: str | None = None,
    left_behind: StackLeft | None = None,
    seconds_left: Callable[[], float] | None = None,
    give_back: Callable[[str], str] | None = None,
) -> str:
    """Give the claim up: the ref first, then the tree and the local branch.

    Order mirrors `take`: the published ref is what another machine reads, so it is what stops
    being true first. A release is idempotent -- each half reports what was already gone, since a
    half-released claim is exactly the state a failed release leaves and it has to be re-runnable.

    ⛔ **A tree still on disk after the removal raises**, naming git's reason and what became of
    the ref, which is gone or kept by then: § 10 requires the removal to be read back.

    ⛔ **A live claim held somewhere else is refused rather than released.** § 10 states that a
    claim is never broken automatically, and a release that deletes any ref it is pointed at makes
    this command the automatic breaker -- one argument away from ending a session's claim while it
    is mid-item. So liveness is read first, and a live claim with no tree *here* needs `--force`,
    which is a person saying it. The local-only case needs none of this: there is no ref to
    publish and nothing another machine could be holding.

    ⛔ **A claim whose work has landed is not live and needs no override.** That is what makes the
    rule above affordable: without the landed reading, every squash-merged claim reached this
    guard as live, and the ordinary cleanup after a merge had to pass the flag reserved for
    breaking somebody else's work -- which is how an override stops meaning anything.

    ⛔ **A release asked for from inside the tree it would remove is refused, and `--force` does
    not cover it.** The override exists for breaking another session's claim, which is a person's
    call; standing in the tree is not a call anybody can make, because forcing it removes the
    directory this process is in either way. § 10 orders the exit first, so leaving is what clears
    this and nothing else does.

    ⛔ **A tree a *sibling* session is working in is refused too, and `--force` does cover that
    one.** The two refusals are deliberately asymmetric: nothing the caller can do clears its own
    occupancy except leaving, while a sibling's is a person's call -- the same call `--force`
    already names. ⚠️ **What it costs is stated in the refusal rather than left to the flag**,
    because forcing here destroys whatever the tree holds that git does not track, and everywhere
    else `--force` costs only a ref.

    ⛔ **`keep_ref` gives up everything but the published ref.** Who deletes a branch on the host
    is § 2's `delete_branch` and nothing else, and under `never` nobody does -- so a release that
    took the ref regardless would undo a stated value from the one step whose business is the
    tree. ⚠️ **It costs the claim nothing, which is the whole reason the option is affordable**:
    `status` reads a claim whose work has landed as spent whether or not its ref is still
    standing, so the item is free again either way and a kept ref holds nothing against anybody.

    ⛔ **`teardown` runs after every refusal above and before the ref goes**, so one that fails
    leaves the claim whole. `seconds_left` answers how many seconds it may take and is asked at
    that moment, the readings before it having cost time; unstated, nothing bounds it, a release
    being a call somebody is waiting through. `force` does not skip it.

    ⛔ **`resource_up` is asked after the teardown**, so what it reads is what the teardown left, and
    a tree it keeps keeps its claim whole. `force` does not skip it either: what clears it is the
    resource being stopped, or the check being made to answer.

    ⛔ **`left_behind` is read once nothing is up**, and what the stack left is removed or named with
    its reason before the ref goes, by `clear_left`. What it refuses keeps the tree and its claim
    whole, and `force` does not skip it.

    ⛔ **`give_back` is handed the removed tree only where that check printed nothing**, and
    answers what it gave back, in words: the places on an exclusive resource the tree held
    (§ 10 → The resource a merged change's tree holds). With no check stated nothing says the
    resource is down, so a backgrounded place stays until its work ends or its `ttl`.
    """
    # ⛔ A relative `--tree` is anchored on the code root, which is where `take` cut it: `take`
    # hands the path to `git -C <root> worktree add`, so git resolved it there. Read against this
    # process's own directory instead, a release run from a sibling tree looked for a path that
    # does not exist there, removed nothing, and reported the claim released.
    if tree and not Path(tree).is_absolute():
        tree = str(Path(root) / tree)
    if tree and not Path(tree).exists():
        # ⛔ A named tree that is not there, while the branch is still checked out in another
        # worktree, is reported as **no such tree**: the release's point is that the tree is gone,
        # and the one holding the branch is still standing. A branch checked out nowhere is the
        # opposite case — the named tree's absence is a removal that already happened, and the
        # re-run of a half-released claim finishes it, as it always did.
        held = _checked_out_at(root, branch)
        if held and os.path.realpath(held) != os.path.realpath(tree):
            raise ClaimError(
                f"refused: no such tree `{tree}` — nothing is there, so nothing was removed and "
                f"the claim on `{branch}` is untouched.\n"
                f"`{branch}` is checked out at `{held}`; name that tree, or leave out `--tree` "
                "and the release resolves it."
            )
    doomed = tree or tree_for_branch(root, branch, tree_dir)
    # ⛔ Before the ref deletion and not beside the tree removal: a refusal has to leave the claim
    # whole. Checked where `release` is entered, so a half-released claim is never this guard's.
    # ⚠️ `here` is the directory to answer about, for a caller acting on behalf of a session
    # rather than for itself; with none stated it is this process's own, which is every other
    # caller on this route.
    if doomed and standing_in(doomed, here):
        raise ClaimError(
            f"refused: this release would remove `{doomed}`, which this process is standing in.\n"
            "§ 10 orders the exit before the removal. Leave the tree and run this again — from "
            "the shared checkout, or from anywhere outside it.\n"
            "--force does not cover this: it breaks another session's claim, and the tree would "
            "still go out from under this one."
        )

    # ⛔ The caller is not the only session that can be in the tree, and the claim guard below
    # does not reach a sibling: `spent` short-circuits it, so a *landed* claim whose tree somebody
    # else is working in fell through both and was removed with `--force`. § 10 keeps a tree
    # another live session occupies, and what it costs that session is not a ref but everything
    # in the tree git does not track.
    if doomed and not force and Path(doomed).exists():
        _refuse_occupied(doomed)
    # ⛔ The same two guards over every attempt tree the release would remove with it (§ 50): an
    # attempt tree is a sibling of the claim tree, never below it, so neither reading of the claim
    # tree reaches a leg still working in one.
    for attempt in attempt_trees(root, doomed) if doomed else []:
        if standing_in(attempt, here):
            raise ClaimError(
                f"refused: this release would remove the attempt tree `{attempt}`, which this "
                "process is standing in.\nLeave it and run this again; --force does not cover "
                "this."
            )
        if not force:
            _refuse_occupied(attempt)

    if not force and remote_url(root, remote):
        standing = status(root, branch, remote, integration, tree_dir)
        # ⛔ The test is **landed or held here**, not *live*. Keying on live left the orphan case
        # open, and the orphan case includes a claim somebody took a minute ago: from any other
        # clone a fresh claim has no commits and no tree, so it reads as an orphaned candidate --
        # and a release keyed on live would delete it in silence. That is the two-sessions-on-one
        # -item failure the claim exists to prevent, reintroduced through the other end.
        spent = standing.liveness is not None and standing.liveness.landed
        # ⛔ Not `doomed`: a `--tree` the caller named says which tree to remove, and on its own
        # it is no evidence that this machine holds the claim -- which is what this guard asks.
        # ⚠️ **Read against the branch it is evidence**, and that arm is what a project whose
        # trees were cut under an older `tree_dir` has: such a tree answers neither reading in
        # `a_work_tree`, so without it the ordinary release of one's own unlanded claim is refused
        # into `--force`, the override § 10 reserves for a claim held somewhere else.
        # ⚠️ And the resolution takes the configured directory for the same reason arm 2 of
        # liveness does.
        held_here = tree_for_branch(root, branch, tree_dir) or (
            tree if tree and tree_holds(root, tree, branch) else None
        )
        if standing.taken and not spent and not held_here:
            raise ClaimError(
                f"refused: the claim on `{branch}` is not spent and is not held in a tree here.\n"
                f"{standing.report()}\n"
                "Breaking a claim that is neither landed nor yours is a person's call: pass "
                "--force to say so."
            )

    done: list[str] = []
    idle = False
    if teardown and doomed and Path(doomed).exists():
        why = tear_down(
            root, doomed, teardown, seconds_left() if seconds_left is not None else None
        )
        if why is not None:
            raise ClaimError(
                f"refused: the teardown of `{doomed}` failed, so the tree and the claim on "
                f"`{branch}` are kept: {why}."
            )
        done.append("teardown ran")
    if resource_up and doomed and Path(doomed).exists():
        up, unanswered = read_resource_up(
            root, doomed, resource_up, seconds_left() if seconds_left is not None else None
        )
        if unanswered is not None:
            raise ClaimError(
                f"refused: whether a resource started from `{doomed}` is still up went unanswered, "
                f"so the tree and the claim on `{branch}` are kept: {unanswered}."
            )
        if up:
            raise ClaimError(
                f"refused: a resource started from `{doomed}` is still up, so the tree and the "
                f"claim on `{branch}` are kept: {up}.\n"
                "Stop it and run this again."
            )
        done.append("no resource up")
        idle = True
    # ⛔ Read again: the first reading is as old as these commands were long, and a session that
    # entered meanwhile is one § 10 keeps the tree for.
    if done and doomed and not force and Path(doomed).exists():
        _refuse_occupied(doomed)
    if left_behind is not None and doomed and Path(doomed).exists():
        cleared = clear_left(root, doomed, left_behind, seconds_left)
        done += cleared
        if not force:
            try:
                _refuse_occupied(doomed)
            except ClaimError as refusal:
                raise ClaimError(
                    f"{refusal}\nAlready done for its stack: {', '.join(cleared)}."
                ) from None

    if remote_url(root, remote):
        if keep_ref:
            done.append("ref kept")
        else:
            proc = git(root, "push", remote, "--delete", branch, check=False)
            done.append("ref deleted" if proc.returncode == 0 else "ref was already gone")

    # ⛔ `doomed`, not a second derivation of the same path: the guard above refused on one answer
    # and a re-read here is allowed to give another, which would remove a tree nothing checked.
    # ⛔ The claim tree's attempt trees go with it (§ 50), and **before** it: their path is derived
    # from the claim tree's, so a stuck attempt tree has to fail the release while the claim tree
    # is still there for a re-run to resolve it from.
    if doomed:
        gone, stuck = remove_attempts(root, doomed)
        if gone:
            done.append(f"{len(gone)} attempt tree(s) removed")
        if stuck:
            raise ClaimError(
                f"{NOT_RELEASED_WHOLE}: an attempt tree of `{branch}` was **not** removed: "
                f"{'; '.join(stuck)}.\nWhat was done beside it: {', '.join(done)}; the tree "
                f"`{doomed}` is kept.\nClear what holds it and run this again."
            )

    left = None
    if doomed and Path(doomed).exists():
        proc = git(root, "worktree", "remove", doomed, "--force", check=False)
        # ⛔ Read back from the disk, never inferred from the exit: the directory is the fact.
        if Path(doomed).exists():
            left = " ".join((proc.stderr.strip() or proc.stdout.strip()).split()) or (
                "git reported success and the directory is still there"
            )
        else:
            done.append(f"tree {doomed} removed")
            if idle and give_back is not None:
                try:
                    given = give_back(doomed)
                except Exception as error:  # noqa: BLE001 -- the removal stands either way
                    given = f"the places it held were not given back ({type(error).__name__})"
                if given:
                    done.append(given)
    git(root, "worktree", "prune", check=False)

    if left is not None:
        # ⛔ The local branch stays with the tree: it is what a later sweep or a re-run reads the
        # tree's landing from, and git may have dropped the registration that would protect it.
        done.append("local branch kept" if _local_branch(root, branch) else "no local branch")
        raise ClaimError(
            f"{NOT_RELEASED_WHOLE}: the tree `{doomed}` of `{branch}` was **not** removed: {left}.\n"
            f"What was done beside it: {', '.join(done)}.\n"
            "Clear what holds the tree (a locked one: `git worktree unlock`) and run this again."
        )

    if _local_branch(root, branch):
        proc = git(root, "branch", "-D", branch, check=False)
        done.append("local branch deleted" if proc.returncode == 0 else "local branch kept")

    return f"released `{branch}`: " + ", ".join(done) + "."


# --------------------------------------------------------------------------------------------
# Attempt trees. § 50's `orchestration.attempts` runs several implementations of one item side by
# side, each in a tree this module cuts from the claim tree's head. ⛔ An attempt tree carries no
# branch: it is checked out detached, so no ref is published for it, nothing reads it as a claim on
# the item, and no branch of a losing attempt can outlive the merge. ⛔ Its place is derived from
# the claim tree's own path -- `<tree>.attempts/<n>` -- so the release that removes the claim tree
# finds every attempt tree beside it with no record to consult.
# --------------------------------------------------------------------------------------------

ATTEMPTS_SUFFIX = ".attempts"


def attempts_dir(tree: str | Path) -> Path:
    """The directory a claim tree's attempt trees are cut into: a sibling, never inside it."""
    return Path(str(tree).rstrip("/\\") + ATTEMPTS_SUFFIX)


def attempt_tree(tree: str | Path, number: int) -> Path:
    """Attempt `number`'s tree, numbered from one."""
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ClaimError(f"an attempt is numbered from one, not {number!r} (§ 50).")
    return attempts_dir(tree) / str(number)


def attempt_trees(root: str | Path, tree: str | Path) -> list[str]:
    """Every registered worktree that is one of `tree`'s attempt trees, in the order git lists."""
    where = os.path.realpath(attempts_dir(tree))
    listed = git(root, "worktree", "list", "--porcelain", "-z").stdout
    found: list[str] = []
    for field_ in listed.split("\0"):
        if field_.startswith("worktree "):
            path = field_[len("worktree "):]
            if os.path.dirname(os.path.realpath(path)) == where:
                found.append(path)
    return found


def dirty_beyond(tree: str | Path, laid: list[str]) -> list[str]:
    """What `tree` holds beyond its head, outside the paths `laid` names."""
    said = git(tree, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    paths: list[str] = []
    entries = said.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if not entry:
            continue
        path = entry[3:]
        if entry[:1] in ("R", "C"):
            index += 1
        if path not in laid:
            paths.append(path)
    return paths


def cut_attempts(root: str | Path, tree: str | Path, count: int,
                 laid: list[str] | None = None) -> list[Path]:
    """Cut `count` attempt trees from `tree`'s head, laying the files `laid` names over each.

    ⛔ Every attempt starts from one base: the claim tree's head, with the files `laid` names --
    the criteria's registered tests, uncommitted where the implementing leg wrote them -- copied
    over it. A claim tree holding anything else beyond its head is refused, since the attempts
    would start from a base that tree has moved past. ⛔ A place already occupied is refused, and a
    cut that fails part-way removes every tree it made before raising.
    """
    if isinstance(count, bool) or not isinstance(count, int) or count < 2:
        raise ClaimError(f"attempts are cut two or more at a time, not {count!r}: one attempt is "
                         "the claim tree itself (§ 50).")
    laid = list(laid or [])
    extra = dirty_beyond(tree, laid)
    if extra:
        raise ClaimError(
            f"refused: `{tree}` holds work beyond its head besides the laid files "
            f"({', '.join(extra[:5])}{', ...' if len(extra) > 5 else ''}), so attempts cut from "
            "its head would not start from the tree as it stands (§ 50)."
        )
    if attempt_trees(root, tree) or attempts_dir(tree).exists():
        raise ClaimError(f"refused: `{attempts_dir(tree)}` already holds attempt trees; remove "
                         "them before cutting again (§ 50).")
    base = git(tree, "rev-parse", "HEAD").stdout.strip()
    made: list[Path] = []
    try:
        for number in range(1, count + 1):
            place = attempt_tree(tree, number)
            git(root, "worktree", "add", "--detach", str(place), base)
            made.append(place)
            for path in laid:
                source = Path(tree) / path
                target = place / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
    except (ClaimError, OSError) as error:
        remove_attempts(root, tree)
        raise ClaimError(f"the attempt trees could not be cut, and none is left: {error}") from error
    return made


def remove_attempts(root: str | Path, tree: str | Path) -> tuple[list[str], list[str]]:
    """Remove every attempt tree of `tree`, read back from the disk: (removed, left with why)."""
    removed: list[str] = []
    left: list[str] = []
    for path in attempt_trees(root, tree):
        proc = git(root, "worktree", "remove", "--force", path, check=False)
        if Path(path).exists():
            said = " ".join((proc.stderr.strip() or proc.stdout.strip()).split())
            left.append(f"{path}: {said or 'git reported success and the directory is still there'}")
        else:
            removed.append(path)
    git(root, "worktree", "prune", check=False)
    holder = attempts_dir(tree)
    if holder.is_dir():
        with contextlib.suppress(OSError):
            holder.rmdir()
        if holder.exists():
            left.append(f"{holder}: the directory still holds what no attempt tree registered")
    return removed, left


def claim_free(
    root: str | Path,
    branch: str,
    remote: str = "origin",
    integration: str | None = None,
    tree_dir: str | Path | None = None,
) -> tuple[bool, str]:
    """§ 5's predicate. One statement of one question: is this ref taken.

    ⛔ Not `assignee_matches_role`, which asks whether the person on the item is the one the role
    acts for -- a different question on a different store, per § 10.

    ⚠️ The verdict rests on `taken` alone, and the directory is still handed down: what it reaches
    is the **report** a person reads under the verdict, which without it loses the tree arm and
    says less about a claim than the same reading taken anywhere else on the route.
    """
    held = status(root, branch, remote, integration, tree_dir)
    return (not held.taken), held.report()


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument; each subcommand sets its own."""

    command: str | None
    branch_prefix: str | None
    item: str | None
    title: str | None
    repo_root: str
    remote: str
    grouping_value: str | None
    grouping: str | None
    skills_root: str
    branch: str | None
    tree: str | None
    integration: str | None
    tree_dir: str | None
    force: bool
    keep_ref: bool
    assign_role: str | None
    take_over: str | None
    earlier_on_default: bool
    rules_split: bool
    grouping_run: str | None
    no_item: bool
    reply: str | None
    resource: str | None
    why: str | None


def _tracker_gate(
    args: "_Arguments", already_ours: list[str]
) -> Callable[[bool], None] | None:
    """The hook `take` runs before it publishes: § 10's tracker reading, or nothing to run.

    A branch carrying no item names nothing on a tracker. ⛔ A take-over the person answered
    still has the reading taken, so the reply can say what was taken over, but it holds nothing.
    `already_ours` receives the assignees of an item read as unstarted and already this claim's.
    """
    item = args.item
    if not item:
        return None

    def gate(landed_change: bool) -> None:
        notes: list[str] = []
        held = tracker_hold(
            item, skills_root=args.skills_root, role=args.assign_role,
            landed_change=landed_change, notes=notes, already_ours=already_ours,
        )
        for note in notes:
            print(f"tracker: {note}.")
        if held is None:
            return
        if args.take_over is None:
            raise ClaimError(f"refused: {held} ({UNDER_WAY})")
        print(f"take-over ({args.take_over}): {held}")

    return gate


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command")

    # ⛔ The derivation on its own, so nothing has to reproduce it to find out what a start would
    # name. A role that needs the name before it has the claim asks for it rather than slugging.
    # ⚠️ `--branch-prefix` rather than `--prefix`, which the sweep over role text reads as a
    # flag carrying a directory -- correctly, for every other command that spells it that way.
    namer = sub.add_parser("name", help="the branch name a claim on this item would be taken on")
    namer.add_argument("--branch-prefix", required=True, help="a function of the item's type (§ 4.1)")
    namer.add_argument("--item", required=True, help="the item's own identifier")
    namer.add_argument("--title", required=True, help="the title the slug derives from (§ 8)")
    namer.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to, whose tracker answers the "
        "item's identifier",
    )

    # ⛔ The derivation on its own, for the reason `name` above is one: § 30's
    # `destination: null` means *the integration branch*, and this surface carries no key naming
    # it — so a role told to commit there had the value derivable by this module and reachable by
    # nothing. Found by review on the change that added that facet. ⚠️ Printed rather than
    # returned, because the role that needs it is a shell step.
    integration = sub.add_parser(
        "integration-branch",
        help="the branch a claim is cut from and an exempt change is committed to (§ 10, § 30)",
    )
    integration.add_argument(
        "--repo-root", required=True, help="the code root, stated and never inherited"
    )
    integration.add_argument("--remote", default="origin")
    integration.add_argument(
        "--branch",
        default=None,
        help="the claim's own branch: where the base it was cut from (its record, else the "
        "remote's default) differs from the derivation now, stop naming both (§ 10)",
    )

    def grouping_flags(node: argparse.ArgumentParser) -> None:
        # ⛔ The value and never the ref: the ref is the reader's composition (§ 4.8), the same
        # one `grouping_ref_exists` confirmed, and a caller composing it would be a second one.
        node.add_argument(
            "--grouping-value",
            default=None,
            help="the value the item carries for § 4.8's grouping; where that grouping states a "
            "`ref_prefix`, the branch it composes is the base (§ 10)",
        )
        node.add_argument(
            "--grouping",
            default=None,
            help="which grouping the value is for, where the project carries several",
        )
        node.add_argument(
            "--skills-root",
            default=".",
            help="the root the configuration is resolved relative to",
        )

    grouping_flags(integration)

    # § 7's route read off the item itself, for every role that acts differently on an item the
    # person writes by hand, and the brief the starting role ends on for one.
    router = sub.add_parser("route", help="whether § 7 routes the item to the person")
    router.add_argument("--item", required=True, help="the item's own identifier")
    router.add_argument("--skills-root", default=".", help="where the configuration resolves")
    briefer = sub.add_parser(
        "brief", help="the person's working brief for a claimed item routed to them (§ 7)"
    )
    briefer.add_argument("--repo-root", required=True, help="the code root, stated")
    briefer.add_argument("--item", required=True, help="the item's own identifier")
    briefer.add_argument("--branch", required=True, help="the branch the claim reported")
    briefer.add_argument("--tree", required=True, help="the tree the claim reported")
    briefer.add_argument("--remote", default="origin")
    briefer.add_argument("--skills-root", default=".", help="where the configuration resolves")
    briefer.add_argument(
        "--reply", default=None,
        help="a reply file to hold to the brief's lines, the tree and the branch, instead of "
        "printing the brief",
    )

    # § 10's record of what a person chose to keep of what a stack leaves, read by the release.
    keeper = sub.add_parser(
        "keep", help="record that the person chose to keep one thing the tree's stack left (§ 10)"
    )
    keeper.add_argument("--repo-root", required=True, help="the code root, stated")
    keeper.add_argument("--tree", required=True, help="the claim's tree")
    keeper.add_argument("--resource", required=True, help="the line `resource_left` prints")
    keeper.add_argument("--why", required=True, help="the person's own words")
    keeper.add_argument("--skills-root", default=".", help="where the configuration resolves")

    # ⛔ Asked by the starting role before it chooses an item, so a start naming nothing stops with
    # no candidate tried; `take` holds the same reading where that step was skipped.
    flight = sub.add_parser(
        "in-flight",
        help="whether this session already holds an unfinished item (§ 10): exit 0 none, 1 held, "
        "3 unread",
    )
    flight.add_argument("--skills-root", default=".", help="where the configuration resolves")
    flight.add_argument("--item", default=None, help="the item the start names, where it names one")
    flight.add_argument("--remote", default="origin")
    flight.add_argument("--tree-dir", default=None, help="`branch_model.tree_dir` (§ 10)")
    flight.add_argument("--grouping-run", default=None,
                        help="the grouping value whose run is asking, whose own claims are let "
                        "through (§ 51)")

    for name, help_text in (
        ("take", "claim the item: publish the ref, then cut the tree"),
        ("release", "give the claim up: the ref, the tree, the local branch"),
        ("status", "who holds it, since when, and whether it is live"),
    ):
        node = sub.add_parser(name, help=help_text)
        node.add_argument("--repo-root", required=True, help="the code root, stated and never inherited")
        node.add_argument("--branch", required=(name == "release"))
        node.add_argument("--remote", default="origin")
        node.add_argument(
            "--integration",
            default=None,
            help="override; derived from the remote's default branch when omitted",
        )
        if name == "status":
            node.add_argument(
                "--skills-root",
                default=".",
                help="the root the configuration is resolved relative to, whose tracker answers "
                "the item's identifier",
            )
        if name in ("take", "status"):
            node.add_argument(
                "--item",
                default=None,
                help="the work item; for `take`, what the claim is resolved on rather than the "
                "ref name, and for `status`, the question asked",
            )
        if name == "take":
            node.add_argument(
                "--no-item",
                action="store_true",
                help="the change has no issue behind it: --branch and --tree are stated, and no "
                "number in either is read as an issue (§ 10)",
            )
            node.add_argument(
                "--branch-prefix", default=None, help="with --item and --title, derives --branch"
            )
            node.add_argument(
                "--title", default=None, help="with --item and --branch-prefix, derives --branch"
            )
            # ⛔ The assignee is written by this command once the claim is taken, never by the
            # session as a step of its own (§ 10). The role is read off the gate's
            # `assignee_matches_role`; this one is read only where the gate names none.
            node.add_argument(
                "--assign-role",
                default=None,
                help="the role whose holder § 27's map writes as the assignee, read only where "
                "`readiness` names no `assignee_matches_role` role, which otherwise wins",
            )
            # ⛔ A person's answer and never a default (§ 10): the tracker held the take, the
            # person said to take the item over, and this says what becomes of the assignee.
            node.add_argument(
                "--take-over",
                choices=TAKE_OVER,
                default=None,
                help="take an item the tracker reads as held, keeping the existing assignee "
                "beside this one or replacing it -- the person's answer, never a default",
            )
            grouping_flags(node)
            # ⛔ The person's answer to § 10's stop, never a default: an earlier value with no
            # branch, and the person said to go on with both on the default.
            node.add_argument(
                "--earlier-on-default",
                action="store_true",
                help="take the claim on the default although an earlier open value of the "
                "grouping has no branch either -- the person's answer, never a default",
            )
            node.add_argument(
                "--rules-split",
                action="store_true",
                help="this item splits a rules file that is over its ceiling, the one start "
                "admitted while it is; refused where none is over (§ 38)",
            )
            node.add_argument(
                "--grouping-run",
                default=None,
                help="the grouping value whose run takes this claim, so the run's other claims "
                "in this session do not stop it; refused where no set is run (§ 51)",
            )
        if name in ("take", "release"):
            # ⛔ Not required for `take` any more, and the refusal moved into `take` itself rather
            # than being dropped: one of `--tree-dir` and `--tree` is needed, which argparse states
            # as neither-required and the carrier states as a refusal naming both forms.
            node.add_argument("--tree", required=False)
        # ⛔ On all three and not on `take` alone. `take` derives the tree from it; the other two
        # read it, because the work-tree test is keyed on the configured directory and a command
        # that is handed none falls back to the weaker nesting reading -- which for a project whose
        # trees are nested resolves no tree at all, taking the liveness arm and the release guard
        # with it. ⚠️ Optional on each: the fallback is § 10's stated answer for a caller with
        # nothing to resolve, not an error.
        node.add_argument(
            "--tree-dir",
            default=None,
            help="`branch_model.tree_dir` (§ 10); for `take`, with --item and --title, derives "
            "--tree; for `release` and `status`, what the work-tree reading is keyed on",
        )
        if name == "release":
            node.add_argument(
                "--skills-root",
                default=".",
                help="the root the configuration is resolved relative to, which is where "
                "`branch_model.teardown`, `resource_up` and what a stack leaves (§ 10) are read "
                "from",
            )
            # ⛔ A person saying it, which is the only thing § 10 permits to break a live claim.
            node.add_argument(
                "--force",
                action="store_true",
                help="break a live claim held elsewhere; refused without it",
            )
            # ⛔ Not a second spelling of --force. This one costs the claim nothing: § 2's
            # `delete_branch` decides who deletes a branch on the host, and under `never`
            # nobody does.
            node.add_argument(
                "--keep-ref",
                action="store_true",
                help="give up the tree and the local branch, leaving the published ref standing",
            )

    args = parser.parse_args(argv, namespace=_Arguments())
    if not args.command:
        parser.print_help()
        return 2

    try:
        # ⛔ One identifier for the item before anything is derived from it, so `name`, `take` and
        # `status` all ask about the ref one form of the item names.
        if args.command in ("name", "take", "status", "in-flight") and args.item:
            args.item = tracker_identifier(args.item, skills_root=args.skills_root)
        # ⛔ The title the name is derived from, the same for `name` and `take`: dropped where the
        # item is not written in the repository's language, so two sessions derive one ref.
        dropped = None
        if args.command in ("name", "take") and args.title is not None:
            args.title, dropped = slug_title(args.title, args.skills_root)
        if args.command in ("take", "in-flight") and args.grouping_run is not None:
            if args.command == "take" and not args.item:
                raise ClaimError("refused: `--grouping-run` marks the claim on an item, and this "
                                 "claim names none (§ 51).")
            require_run(args.skills_root, args.grouping_run)
        if args.command == "in-flight":
            roots, unread_roots = claim_roots(None, args.skills_root)
            answer = in_flight_answer(
                roots, item=args.item, grouping_run=args.grouping_run, remote=args.remote,
                tree_dir=args.tree_dir, unread=unread_roots,
            )
            print(answer.text)
            return FLIGHT_EXITS[answer.kind]
        if args.command == "route":
            found = route_of(args.item or "", skills_root=args.skills_root,
                             timeout=ROUTE_TIMEOUT_SECONDS)
            print(found.line())
            # A caller branches on the exit, never on the wording.
            return ROUTE_EXITS[found.person]
        if args.command == "brief":
            tree = tree_at(args.repo_root, args.tree) if args.tree else ""
            if args.reply:
                # ⛔ The reply the starting role composed, held to what the brief carries: a reply
                # that dropped the tree's path or any line is refused by name before it is sent.
                with open(args.reply, encoding="utf-8") as handle:
                    missing = brief_misses(handle.read(), tree, args.branch or "")
                print("\n".join(f"missing: {what}" for what in missing) or "holds")
                return 1 if missing else 0
            said = brief(args.repo_root, args.item or "", args.branch or "", tree,
                         remote=args.remote, skills_root=args.skills_root)
            print(said)
            return 1 if brief_misses(said, tree, args.branch or "") else 0
        if args.command == "keep":
            stated, _ = stated_before_removal(args.skills_root, args.repo_root)
            print(keep_resource(args.repo_root, args.tree or "", args.resource or "",
                                args.why or "", stated.left))
            return 0
        if args.command == "name":
            # All three are required by `name`'s parser, so none is ever absent here.
            print(branch_for(args.branch_prefix or "", args.item or "", args.title or ""))
            if dropped:
                print(dropped, file=sys.stderr)
        elif args.command == "integration-branch":
            derived, note = change_base(
                args.repo_root, args.remote, branch=args.branch,
                grouping_value=args.grouping_value, grouping=args.grouping,
                skills_root=args.skills_root,
            )
            if note:
                print(note, file=sys.stderr)
            print(derived)
        elif args.command == "take":
            # ⛔ Before `take` and never inside it: a claim is refused here with nothing read of the
            # item and nothing written, and a caller of `take` builds the claims it is asked for.
            # A branch named by hand is read by the shape the holder's records are kept under, so a
            # claim counted as an item once it is taken is counted as one here.
            import holder  # noqa: PLC0415 -- the one reading of what names a held item

            if args.no_item:
                _require_no_item(args.item, args.branch, args.tree)
            wanted = args.item or ("" if args.no_item else holder.item_of(args.branch or ""))
            if wanted:
                roots, unread_roots = claim_roots(args.repo_root, args.skills_root)
                answer = in_flight_answer(
                    roots, item=wanted, grouping_run=args.grouping_run, remote=args.remote,
                    tree_dir=args.tree_dir, unread=unread_roots,
                )
                if answer.kind == ITEM_HELD:
                    raise ClaimError(answer.text)
                if answer.kind == HELD_UNREAD or answer.without_item:
                    print(answer.text)
            already_ours: list[str] = []
            print(
                take(
                    args.repo_root,
                    args.branch,
                    args.tree,
                    args.remote,
                    args.integration,
                    item=args.item,
                    prefix=args.branch_prefix,
                    title=args.title,
                    tree_dir=args.tree_dir,
                    grouping_value=args.grouping_value,
                    grouping=args.grouping,
                    skills_root=args.skills_root,
                    earlier_on_default=args.earlier_on_default,
                    rules_split=args.rules_split,
                    grouping_run=args.grouping_run,
                    no_item=args.no_item,
                    before_publish=_tracker_gate(args, already_ours),
                    _settle=SETTLE_SECONDS,
                )
            )
            # ⛔ Said by the carrier that dropped it, so a role reports why the name is the number
            # alone rather than inferring it from a bare `<prefix>/<item>`.
            if dropped:
                print(dropped)
            # ⛔ After the claim and outside it: whatever this answers, the claim stands and the
            # exit is the claim's. A branch carrying no item names nothing on a tracker to assign.
            if args.item:
                print(
                    already_ours_line(args.item, already_ours) if already_ours
                    else assign_claimed(
                        args.item, skills_root=args.skills_root, role=args.assign_role,
                        take_over=args.take_over,
                    )
                )
                # ⛔ The same command and the same standing: a claim that was refused or given
                # back raised above, so this line is reached only over a claim that is taken.
                print(advance_claimed(args.item, skills_root=args.skills_root))
            else:
                print(f"{ASSIGNEE_LINE} not written: the claim names no item to assign.")
                print(f"{STATUS_LINE} not moved: the claim names no item to advance.")
        elif args.command == "release":
            kept = version_branch(args.skills_root, args.branch or "")
            if kept:
                raise ClaimError(
                    f"refused: `{args.branch}` is a version's branch, composed by the grouping's "
                    f"`ref_prefix` {kept!r}, and no role deletes one: a later item of that version "
                    "would be cut from the default (§ 34)."
                )
            stated, unread = stated_before_removal(args.skills_root, args.repo_root)
            # ⛔ Read before the release: the ref and the tree are what answer it, and both are
            # gone after.
            landed = landed_before_release(
                args.repo_root, args.branch or "", args.remote, args.integration, args.tree_dir
            )
            no_item = recorded_no_item(args.repo_root, args.branch or "")
            # `--branch` is required by `release`'s parser, and `--tree` is one of its arguments.
            try:
                said = release(
                    args.repo_root,
                    args.branch or "",
                    args.tree,
                    args.remote,
                    args.integration,
                    force=args.force,
                    keep_ref=args.keep_ref,
                    tree_dir=args.tree_dir,
                    teardown=stated.teardown,
                    resource_up=stated.resource_up,
                    left_behind=stated.left,
                    give_back=place_giver(args.skills_root),
                )
            except ClaimError as stopped:
                # ⛔ A release that stopped after the ref went has given the claim up, and its
                # re-run reads no claim to call unlanded -- so the step back is asked for here
                # or nowhere. A refusal moved nothing and asks for nothing.
                if str(stopped).startswith(NOT_RELEASED_WHOLE):
                    given_up(args.repo_root, args.branch or "", landed)
                if str(stopped).startswith(NOT_RELEASED_WHOLE) and not args.keep_ref:
                    line = released_status_line(
                        args.branch or "", landed, keep_ref=False, skills_root=args.skills_root,
                        no_item=no_item,
                    )
                    raise ClaimError(f"{stopped}\n{line}") from stopped
                raise
            print(said + (f" {unread}." if unread else ""))
            # ⛔ A kept ref included: the tree is gone, and an entry left would read as a landing.
            given_up(args.repo_root, args.branch or "", landed)
            print(
                released_status_line(
                    args.branch or "", landed, keep_ref=args.keep_ref,
                    skills_root=args.skills_root, no_item=no_item,
                )
            )
        else:
            if args.item and args.branch:
                print(
                    "state one question: `--item` asks what holds the work item, `--branch` "
                    "asks about one name.",
                    file=sys.stderr,
                )
                return 2
            if args.item:
                print(
                    status_for_item(
                        args.repo_root, args.item, args.remote, args.integration, args.tree_dir
                    ).report()
                )
            elif args.branch:
                print(
                    status(
                        args.repo_root, args.branch, args.remote, args.integration, args.tree_dir
                    ).report()
                )
            else:
                print("`status` needs `--item` or `--branch`.", file=sys.stderr)
                return 2
    except ClaimError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
