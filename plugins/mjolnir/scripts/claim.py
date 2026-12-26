#!/usr/bin/env python3
"""The claim on a work item: taking one, releasing it, and reading who holds it.

The rule is stated once, in `config/schema.md` § 10 -> *The claim on a work item*, and this
module performs it. ⛔ Nothing here restates the rule: the reasons the carrier is the published
ref and not anything on the work item live on the surface, and a paraphrase of them in a
docstring would be a second authority that is allowed to disagree.

What this module is for is the part a document cannot hold: that the test-and-set is real. A
claim that is *described* as atomic and implemented as read-then-write reads identically in
review, and the failure only shows up as two sessions on one item. So `--self-test` builds two
clones of one bare repository and has them race, and plants the lease away to prove the race is
what the lease is holding.

⚠️ No network. The self-test's "host" is a bare repository on disk, which is the whole of what
the claim needs to arbitrate -- a ref namespace with one writer at a time. What a bare repository
cannot supply is the *record* of who pushed and when, which is exactly the half § 10 requires be
named as unestablished rather than guessed, so the absence is a fixture rather than a gap.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import io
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
from typing import TYPE_CHECKING, Callable, NoReturn, Protocol

import throttle

if TYPE_CHECKING:
    # Read for the types only: every subcommand but `take` with an item runs without any of them.
    import config
    import holder
    import port

# ⛔ The claim is a test-and-set in **two** arms, because the two orders fail differently and
# neither arm catches both. Measured, and the first draft of this file shipped only the second:
#
#   1. The ref already existed when this session connected. Git then sends nothing at all --
#      a push of the same sha to an existing ref is `Everything up-to-date`, exit 0, and the
#      lease is never consulted because no update is attempted. Two sessions claiming one item
#      push the *same* integration tip, so this is the common case rather than the exotic one.
#      What separates it from a successful claim is only whether the ref was **created**, which
#      `--porcelain` reports per ref and the human output does not.
#   2. The ref appeared between this session's ref advertisement and its write. Git sends the
#      create, and the lease below is what the receiving end refuses it with.
#
# ⚠️ A probe that pushes a *different* sha to an existing ref exercises arm 2 only and passes,
# which reads as proof of a mechanism that is not holding arm 1 at all.
CREATED = "*"

# An empty expected value means "the named ref must not already exist" -- `git push --help`, and
# the code host honours it. ⚠️ The empty string after the colon is the whole mechanism;
# `--force-with-lease=<ref>` without it is a different and much weaker option.
LEASE = "--force-with-lease={ref}:"

REFS_PREFIX = "refs/heads/"

# The variable in a local branch's configuration section that names the branch its claim was cut
# from, where that is not the remote's default (§ 10 -> *The claim on a work item*).
BASE_KEY = "mjolnir-base"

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

# An item identifier this module can recover from a branch name on its own: a run of digits that
# is the whole of the last segment or is followed by a hyphen. ⛔ Deliberately narrow. A tracker
# whose identifiers carry their own hyphens cannot be parsed out of a slugged branch name without
# guessing where the identifier ends, and a guess here turns the by-item guard on for the wrong
# item -- so those projects state `--item` and the parse declines.
NUMERIC_ITEM = re.compile(r"^(\d+)(?:-|$)")

# An identifier a tracker qualifies with its project key, `<KEY>-<number>`, and the number in it.
KEYED_ITEM = re.compile(r"^[A-Za-z][A-Za-z0-9_]*-([1-9]\d*)$")


class ClaimError(RuntimeError):
    """A refusal, or a failure to read the store the claim lives in."""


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


def item_in_branch(branch: str) -> str | None:
    """The item a branch name carries, where this module can read it without guessing."""
    match = NUMERIC_ITEM.match(branch.rsplit("/", 1)[-1])
    return match.group(1) if match else None


def ref_is_for_item(branch: str, item: str) -> bool:
    """Whether this branch name is a claim on this item.

    The last segment and not the whole name: a project may nest its prefixes, and the part that
    names the item is the leaf. ⚠️ This is a **candidate** test and never an answer -- a ref it
    matches may have landed, and reading the match itself as *taken* is the defect it exists to
    feed, not to commit.

    ⛔ **An identifier carrying a project key also matches a leaf led by its number alone**: a
    claim taken before the tracker's identifier named the branch carries the number only, and a
    later start resolves the item to its key. Matched apart, the earlier claim reads as free and
    two sessions hold one item. A tracker's key is one project's (§ 3), so the number alone names
    no other item there.
    """
    tail = branch.rsplit("/", 1)[-1]
    item = str(item)
    keyed = KEYED_ITEM.match(item)
    forms = [item, str(keyed.group(1))] if keyed else [item]
    return any(tail == form or tail.startswith(form + "-") for form in forms)


# --------------------------------------------------------------------------------------------
# Running git. Every call names its root: the working directory resets between calls, and a
# claim resolved against the wrong root is a claim on somebody else's branch namespace.
# --------------------------------------------------------------------------------------------


def git(
    root: str | Path, *args: str, check: bool = True, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """⚠️ `timeout` is **None** for every role calling this, and that is the wanted default.

    A role is a turn somebody is waiting through, so a git call that hangs is a call they can see
    hanging and interrupt. A **hook** is not: it runs inside a budget the harness kills the whole
    of, so a reader that reaches the network from one states its own bound and passes it here
    rather than having one applied to every caller.
    """
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise ClaimError(
            f"git {' '.join(args)} failed in {root}: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc


def remote_url(root: str | Path, remote: str) -> str | None:
    """The remote's URL, or None where the project has none.

    § 10's derived absent case: a code root with no remote cannot publish a ref, so the claim is
    local-only there. That is read here rather than configured.
    """
    proc = git(root, "remote", "get-url", remote, check=False)
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def integration_branch(
    root: str | Path, remote: str, stated: str | None = None, timeout: float | None = None
) -> str:
    """The branch a claim is cut from, derived rather than named.

    ⛔ **This surface carries no key for it, and this module does not invent one.** § 10 speaks of
    "the integration branch" throughout and no facet states which it is -- so a command taking it
    as a required argument would push a value with no home on the surface into every role that
    calls it, which is the defect the sweep exists for one layer down. It is derived from what git
    already records, with an explicit value accepted as an override.

    ⚠️ Where it cannot be derived the role is told so by name. A guess here is a claim cut from
    the wrong base, which reads as a successful start.
    """
    if stated:
        return stated

    # What the remote advertised as its default when this clone was made.
    proc = git(root, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD", check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        name = proc.stdout.strip()
        return name[len(remote) + 1 :] if name.startswith(remote + "/") else name

    # The clone may predate the remote having a default, so ask the remote itself.
    proc = git(root, "ls-remote", "--symref", remote, "HEAD", check=False, timeout=timeout)
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            if line.startswith("ref:"):
                ref = line[len("ref:") :].split()[0].strip()
                if ref.startswith(REFS_PREFIX):
                    return ref[len(REFS_PREFIX) :]

    # No remote at all: the claim is local-only and this checkout's own branch is the base.
    if not remote_url(root, remote):
        proc = git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False)
        if proc.returncode == 0 and proc.stdout.strip() not in ("", "HEAD"):
            return proc.stdout.strip()

    raise ClaimError(
        "the integration branch could not be derived from the remote's default or this "
        "checkout's own branch; state it explicitly rather than having one guessed."
    )


def grouping_ref(skills_root: str | Path, value: str, grouping: str | None = None) -> str | None:
    """The branch an item's grouping value names, through the reader's one composition.

    ⛔ Read through `config.Config.grouping_ref` rather than composed here: § 5's
    `grouping_ref_exists` confirms the same ref exists, and a claim cut from a second composition
    is one cut from a branch the gate never looked at. `None` is a grouping stating no
    `ref_prefix`, or a project with no configuration at all — § 10's default arm either way.
    """
    try:
        import config  # noqa: PLC0415 -- every other subcommand runs without a configuration
    except Exception as error:  # noqa: BLE001 -- any failure is the answer here
        raise ClaimError(
            f"refused: the configuration reader could not be loaded ({error}), so whether the "
            f"grouping value {value!r} names a branch is unknown."
        ) from None
    loaded, stop = config.read_or_why(str(skills_root))
    if stop:
        raise ClaimError(
            "refused: this project's configuration did not resolve, so whether the grouping "
            f"value {value!r} names a branch is unknown. {config.REFUSAL_PREFACE} {stop}"
        )
    if loaded is None:
        return None
    try:
        return loaded.grouping_ref(value, grouping)
    except config.ConfigError as error:
        raise ClaimError(f"refused: {error}") from None


def claim_base(
    root: str | Path,
    remote: str,
    stated: str | None = None,
    *,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
    timeout: float | None = None,
) -> tuple[str, str]:
    """`(the branch a claim is cut from, the revision that names its tip here)`.

    § 10's rule in one place: an explicit value overrides; a grouping value whose grouping states
    a `ref_prefix` names the branch the item's work lands on; otherwise the remote's default, as
    `integration_branch` derives it. The finishing role's pull-request base is the first half, so
    a change is opened against the branch it was cut from.

    ⛔ **The grouping's branch is read at the remote's tip, never at a local branch of that name**,
    which may be weeks behind or absent: the ref is fetched and the remote-tracking ref is the
    revision. A fetch that fails is a refusal naming the ref and not a fall back to the default —
    that fall back is the claim cut from the wrong base, which reads as a successful start.
    """
    branch, tip, _ = _claim_base(
        root, remote, stated, grouping_value=grouping_value, grouping=grouping,
        skills_root=skills_root, timeout=timeout,
    )
    return branch, tip


def _claim_base(
    root: str | Path,
    remote: str,
    stated: str | None = None,
    *,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
    timeout: float | None = None,
) -> tuple[str, str, bool]:
    """`claim_base`, and whether the base is the one the grouping value composed."""
    if stated:
        return stated, stated, False
    composed = grouping_ref(skills_root, grouping_value, grouping) if grouping_value else None
    if not composed:
        name = integration_branch(root, remote, timeout=timeout)
        return name, name, False
    # ⛔ § 4.8's `ref_absent: default`: only a remote that answered and holds no branch at the
    # composed ref sends the claim to the default. One that could not be read still refuses.
    if absent_takes_default(skills_root, grouping):
        held, unread = _ref_on_remote(root, remote, composed, timeout)
        if unread:
            raise ClaimError(
                f"refused: the grouping value {grouping_value!r} names `{composed}`, and whether "
                f"`{remote}` holds it could not be read ({unread}). No claim is cut from the "
                "remote's default in its place (§ 10)."
            )
        if not held:
            name = integration_branch(root, remote, timeout=timeout)
            return name, name, False
    tracking, unread = _remote_tip(root, remote, composed, timeout)
    if unread:
        raise ClaimError(
            f"refused: the grouping value {grouping_value!r} names `{composed}`, which could not "
            f"be read from `{remote}` ({unread}). No claim is cut from the remote's default in "
            "its place (§ 10)."
        )
    return composed, tracking, True


def absent_takes_default(skills_root: str | Path, grouping: str | None = None) -> bool:
    """Whether § 4.8's `ref_absent` sends a value with no branch to the default, read off the
    reader's own value so no second spelling of it lives here."""
    import config  # noqa: PLC0415 -- `grouping_ref` has already loaded it without a stop

    loaded, stop = config.read_or_why(str(skills_root))
    if stop or loaded is None:
        return False
    try:
        return loaded.grouping_ref_absent(grouping) == config.REF_ABSENT_DEFAULT
    except config.ConfigError as error:
        raise ClaimError(f"refused: {error}") from None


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


def absent_note(
    root: str | Path,
    remote: str,
    *,
    grouping_value: str | None,
    grouping: str | None,
    skills_root: str | Path,
    base: str,
) -> str | None:
    """The line saying a composed branch was absent and the default was taken, or None.

    ⛔ § 10: every claim that takes the default in place of a composed branch says so, naming the
    ref it looked for, so a misspelt prefix shows on the first claim rather than never. With no
    remote, what was read is this repository's own branches, and the line says that.
    """
    composed = grouping_ref(skills_root, grouping_value, grouping) if grouping_value else None
    if not composed or composed == base:
        return None
    if not remote_url(root, remote):
        return (
            f"`{composed}` is absent in this repository, which has no remote, so the base is this "
            f"checkout's branch `{base}` (`ref_absent: default`, § 10)."
        )
    return (
        f"`{composed}` is absent on `{remote}`, so the base is the remote's default `{base}` "
        "(`ref_absent: default`, § 10)."
    )


def _ref_on_remote(
    root: str | Path, remote: str, name: str, timeout: float | None = None
) -> tuple[bool, str | None]:
    """`(whether the remote holds the branch, why that could not be read)`.

    The one reader of the remote's heads, `remote_ref_sha`, answers it: a ref it lists is held, an
    answer listing none is absent, and a refusal to answer is unread. With no remote, the local
    branch is the only one there is.
    """
    if not remote_url(root, remote):
        return _local_branch(root, name), None
    try:
        return remote_ref_sha(root, remote, name, timeout=timeout) is not None, None
    except ClaimError as error:
        return False, str(error)


def _remote_tip(
    root: str | Path, remote: str, name: str, timeout: float | None = None
) -> tuple[str, str | None]:
    """`(the revision naming `name`'s tip on the remote, why it could not be read)`.

    Fetched onto its remote-tracking ref, never read off a local branch of that name. With no
    remote the branch on this machine is the only one there is, so it is the revision.
    """
    if not remote_url(root, remote):
        return name, None
    tracking = f"refs/remotes/{remote}/{name}"
    fetched = git(
        root, "fetch", "--quiet", remote, f"+{REFS_PREFIX}{name}:{tracking}",
        check=False, timeout=timeout,
    )
    if fetched.returncode != 0:
        return tracking, fetched.stderr.strip() or "no output"
    return tracking, None


def record_base(root: str | Path, branch: str, base: str) -> None:
    """Write beside the local branch the branch its claim was cut from (§ 10).

    ⛔ Written only where the base is not the remote's default, so a project whose groupings state
    no `ref_prefix` records nothing and reads exactly as it did. It lives in the branch's own
    configuration section, so deleting the branch deletes it too and no record outlives its claim.
    """
    git(root, "config", f"branch.{branch}.{BASE_KEY}", base)


def recorded_base(root: str | Path, branch: str, timeout: float | None = None) -> str | None:
    """The branch a claim was recorded as cut from, or None where nothing was recorded."""
    if not branch or branch == "HEAD":
        return None
    proc = git(root, "config", "--get", f"branch.{branch}.{BASE_KEY}", check=False,
               timeout=timeout)
    return proc.stdout.strip() or None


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


def base_branch(
    root: str | Path, remote: str, branch: str, timeout: float | None = None
) -> tuple[str, bool]:
    """`(the name of the branch a tree's work is measured against, whether a claim recorded it)`.

    ⛔ **The one derivation of a tree's base, whichever reading asks** (§ 10): the landed reading,
    the behind report and the load report each take it here, so a tree cut from a grouping's
    branch is measured against that branch everywhere or nowhere. Where nothing is recorded it is
    the remote's default, exactly as before the record existed. A recorded name is returned as
    recorded and never checked here: whether the remote answers for it is each reading's own
    question, and one it cannot answer is that reading's *unestablished*, never the default.
    """
    recorded = recorded_base(root, branch, timeout=timeout)
    if recorded:
        return recorded, True
    return integration_branch(root, remote, timeout=timeout), False


def change_in(
    root: str | Path, remote: str, timeout: float | None = None, *, onto: str | None = None,
    onto_base: str | None = None,
) -> tuple[str, str, list[str], str | None]:
    try:
        named = git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False, timeout=timeout)
        branch = onto or (named.stdout.strip() if named.returncode == 0 else "")
        if not branch or branch == "HEAD":
            return "", "", [], "the branch this tree is on could not be read"
        base = onto_base or base_branch(root, remote, branch, timeout=timeout)[0]
        listed: set[str] = set()
        reads: tuple[tuple[str, ...], ...] = (
            ("diff", "--name-only", "--no-renames", "-z", f"{remote}/{base}...HEAD"),
            ("diff", "--name-only", "--no-renames", "-z", "HEAD"),
            ("ls-files", "--others", "--exclude-standard", "--full-name", "-z", ":/"),
        )
        for args in reads:
            read = git(root, *args, check=False, timeout=timeout)
            if read.returncode != 0:
                return "", "", [], (
                    f"`git {args[0]} {args[1]}` against `{remote}/{base}` did not answer, so "
                    "the paths the change touches could not be read")
            listed.update(path for path in read.stdout.split("\0") if path)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", [], f"{type(error).__name__} while reading the change in this tree"
    return branch, base, sorted(listed), None


def change_base(
    root: str | Path,
    remote: str,
    *,
    branch: str | None = None,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
) -> tuple[str, str | None]:
    """`(the branch a change is opened against, the note naming an earlier value unbranched)`.

    ⛔ **The one derivation of a change's base** (§ 10), which `integration-branch` prints and the
    finishing role's `open_change.py` opens the change against, so the two cannot disagree. With a
    `branch` named, a base the claim recorded that the derivation no longer answers is refused
    rather than either one picked: which of the two the change is opened against is the person's
    call.
    """
    derived = claim_base(
        root, remote, grouping_value=grouping_value, grouping=grouping, skills_root=skills_root,
    )[0]
    note = absent_note(
        root, remote, grouping_value=grouping_value, grouping=grouping,
        skills_root=skills_root, base=derived,
    )
    if branch:
        # ⛔ § 10: the change is opened against the branch the claim was cut from. A branch
        # created since moves the derivation, and the base is the person's call.
        cut_from, recorded = base_branch(root, remote, branch)
        if cut_from != derived:
            # ⛔ The record lives in the checkout that took the claim, so with none here the
            # cause is not knowable: a branch created since, or another checkout.
            why = (
                f"`{branch}` records `{cut_from}` as the branch it was cut from"
                if recorded else
                f"`{branch}` records no base in this checkout, so it reads as cut from the "
                f"default `{cut_from}`: either `{derived}` was created since the claim, or the "
                "claim was taken in another checkout"
            )
            raise ClaimError(
                f"refused: {why}, and the derivation now answers `{derived}`. Which one the "
                "change is opened against is the person's call; nothing is opened on either "
                "(§ 10)."
            )
    return derived, note or None


def _push_created_ref(porcelain: str, branch: str) -> bool:
    """Whether the push *created* the ref, read off `--porcelain`'s per-ref flag.

    The human output says `[new branch]` for a creation and `Everything up-to-date` for arm 1 of
    the comment above, but it says them in prose that varies; `--porcelain` puts the flag in the
    first tab-separated field, which is a grammar rather than a sentence.
    """
    target = REFS_PREFIX + branch
    for line in porcelain.splitlines():
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        if fields[1].endswith(":" + target) or fields[1] == target:
            return fields[0].strip() == CREATED
    return False


def remote_ref_sha(
    root: str | Path, remote: str, branch: str, timeout: float | None = None
) -> str | None:
    """The sha the published claim points at, or None where the ref does not exist."""
    proc = git(root, "ls-remote", "--heads", remote, branch, check=False, timeout=timeout)
    if proc.returncode != 0:
        raise ClaimError(f"could not read `{remote}`: {proc.stderr.strip()}")
    for line in proc.stdout.splitlines():
        sha, _, ref = line.partition("\t")
        if ref.strip() == REFS_PREFIX + branch:
            return sha.strip()
    return None


def all_refs(root: str | Path, remote: str) -> list[tuple[str, str]]:
    """Every branch in the namespace the claim lives in, as `(branch, sha)`.

    The host's namespace where there is one, and this machine's where there is not -- the same
    split `status` makes, for the same reason: with no remote the local branch is the whole of
    the claim.
    """
    if remote_url(root, remote):
        proc = git(root, "ls-remote", "--heads", remote, check=False)
        if proc.returncode != 0:
            raise ClaimError(f"could not read `{remote}`: {proc.stderr.strip()}")
        found = []
        for line in proc.stdout.splitlines():
            sha, _, ref = line.partition("\t")
            ref = ref.strip()
            if ref.startswith(REFS_PREFIX):
                found.append((ref[len(REFS_PREFIX) :], sha.strip()))
        return found
    proc = git(root, "for-each-ref", "--format=%(objectname) %(refname:short)", REFS_PREFIX)
    found = []
    for line in proc.stdout.splitlines():
        sha, _, name = line.partition(" ")
        if name.strip():
            found.append((name.strip(), sha.strip()))
    return found


def refs_for_item(root: str | Path, remote: str, item: str) -> list[tuple[str, str]]:
    """Every published ref whose name claims this item, newest-sorted by nothing.

    ⛔ **A list of candidates, never a verdict.** What the caller does with it is apply the
    landed/live/orphaned reading to each, because the item's number appearing in a ref name is
    exactly as true after the work lands as before it -- and a filter that stopped here would
    read a landed item as taken for as long as the ref survives the merge.
    """
    return sorted((b, sha) for b, sha in all_refs(root, remote) if ref_is_for_item(b, item))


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


def _entries(value: object) -> list[object]:
    """`value` where it is a JSON array, else none."""
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _fields(value: object) -> dict[str, object]:
    """`value` where it is a JSON object, else an empty one."""
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _string(value: object) -> str | None:
    """`value` where it is a JSON string, else None."""
    return value if isinstance(value, str) else None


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


def host_slug(url: str) -> str | None:
    """`OWNER/NAME` where the remote is the code host, else None.

    Both URL forms, because a project's remote may be either and the claim is read from whichever
    one the person cloned with.
    """
    match = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return match.group(1) if match else None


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


def tree_root(tree_dir: str | Path | None, main_tree: str | None) -> str | None:
    """`tree_dir` as a place, anchored on the **main checkout** and not on the caller's tree.

    ⛔ **The anchor is the rule and getting it wrong is silent.** § 10's `tree_dir`
    is where trees are cut relative to the checkout, and the role that cuts them
    runs in that checkout. The carriers that read them do not: the sweep runs on
    the event that opens a session, and that session is routinely standing *in*
    one of the trees, where a relative value resolves to the tree itself.
    ⚠️ **Measured by running the shipped sweep on this repository**: joined to the
    tree rather than to the checkout, `../mjolnir-wt` resolved to a directory one
    level too deep that does not exist, so every real tree read as *outside* and
    the sweep became the no-op it exists to end.

    ⚠️ **An absolute value is taken as written**, which § 10 names as the shape a
    project may not copy: one directory for every project that states it.
    """
    if tree_dir is None:
        return None
    stated = str(tree_dir)
    if os.path.isabs(stated) or main_tree is None:
        return stated
    return os.path.normpath(os.path.join(main_tree, stated))


def a_work_tree(path: str, main_tree: str, tree_dir: str | Path | None = None) -> bool:
    """Is this registered worktree one a role could be working an item in?

    ⛔ **A tree the harness cut for a helper is not a work tree**, and § 10's
    session reading does not separate them: that reading tells a helper *process*
    holding a directory from a session working in it, and this is a helper
    *tree*, registered in the repository by whatever spawned it.

    ⚠️ **The configured directory is the test, because naming is not available.**
    § 10 refuses a list of process names for the process case -- a helper belongs
    to whichever harness ships it, so naming one puts a project's value in shared
    code -- and a directory name is the same value under a different spelling.
    What is structural instead: the main checkout is a work tree under
    `in_place`, where the branch is held in the checkout itself; under `worktree`
    it is a tree **one level under `tree_dir` and no deeper**, that being where
    the leaf § 10 derives sits.

    ⛔ **The depth is half the test rather than tidiness.** A harness cuts its
    helpers' trees directly under the managed root that `tree_dir` sits one level
    below -- measured as the three per-agent trees of one review, cut there and
    left behind by it -- so *one level under* separates the two populations where
    *at or below* does not. ⚠️ A worktree registered at any other depth under the
    directory is held out by the same comparison, which is what the rule does
    rather than a placement anything here has measured a harness choosing.

    ⚠️ **Where no directory is handed over the nesting reading is the fallback**,
    and § 10 states it as such: weaker in both directions -- blind to a project
    whose trees are nested, and admitting a worktree somebody cut by hand beside
    the checkout -- and kept so a caller with nothing to resolve gets the older
    answer rather than an empty one. ⛔ No role on this route is such a caller.
    """
    here, main = os.path.realpath(path), os.path.realpath(main_tree)
    if here == main:
        return True
    configured = tree_root(tree_dir, main)
    if configured is not None:
        # ⚠️ Realpaths on both sides, which is the one thing this comparison cannot
        # skip: a tree directory reached through a symlinked parent -- the ordinary
        # shape of a temporary directory on one of the two platforms measured --
        # compares unequal as text and equal as a place.
        return os.path.dirname(here) == os.path.realpath(configured)
    return not here.startswith(main + os.sep)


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


def merged_with_commit(
    root: str | Path, branch: str, seconds: float, remote: str = "origin", revision: str = "HEAD"
) -> tuple[bool | None, str]:
    """Whether the host records a merged pull request of `branch` carrying `revision`'s commit.

    ⛔ The commit and not the name: a branch name reused after an earlier merge is a new claim,
    and a merge recorded for the old one says nothing about it. The commit may be the merged head
    or any commit of the merged request, so a tree behind a head updated on the host still reads
    as landed. ⚠️ Bounded by `seconds`; a read cut short, refused or unparsable is unread. No code
    host to ask — no remote, one this module does not read, or no client — is no reading and no
    failure either, and answers with an empty reason.
    """
    try:
        url = remote_url(root, remote)
        slug = host_slug(url) if url else None
        if not slug or not shutil.which("gh"):
            return None, ""
        head = git(root, "rev-parse", revision, check=False, timeout=seconds).stdout.strip()
        done = subprocess.run(
            ["gh", "pr", "list", "--repo", slug, "--head", branch, "--state", "merged",
             "--json", "number,headRefOid,commits"],
            capture_output=True, text=True, timeout=seconds, check=False)
    except Exception as error:  # noqa: BLE001 -- a host read that fails is unread, never landed
        return None, f"the host's record of {branch} could not be read ({type(error).__name__})"
    if done.returncode != 0 or not head:
        return None, f"the host's record of {branch} could not be read"
    try:
        requests: object = json.loads(done.stdout or "[]")
    except json.JSONDecodeError:
        return None, f"the host's record of {branch} did not parse"
    for request in (_fields(r) for r in _entries(requests)):
        carried = {_string(request.get("headRefOid"))}
        carried |= {_string(_fields(c).get("oid")) for c in _entries(request.get("commits"))}
        if head in carried:
            return True, ""
    return False, ""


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
        # ⚠️ Measured on the consumer that needed it: under § 2's `delete_branch: host` the host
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
            # verdict rested on could not be established, and the project whose host deletes its
            # refs went back to pruning nothing. Measured on this change, one fix defeating the
            # other.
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

NOTHING_HELD, ITEM_HELD, HELD_UNREAD = "none", "held", "unread"

# A caller branches on the exit, never on the wording.
FLIGHT_EXITS = {NOTHING_HELD: 0, ITEM_HELD: 1, HELD_UNREAD: 3}


@dataclass(frozen=True)
class InFlightAnswer:
    kind: str
    text: str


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
    held: list[tuple[holder.Stood, str, str]] = []
    for root in roots:
        found = holder.in_flight(asker, root)
        missing += [line for line in found.unread if line not in missing]
        for stood in found.held:
            if grouping_run and recorded_run(root, stood.branch) == grouping_run:
                continue
            ended, why = claim_ended(root, stood, remote, tree_dir)
            if not ended:
                held.append((stood, found.previous.get(stood.tree, ""), why))
    if not held:
        if missing:
            return InFlightAnswer(HELD_UNREAD, (
                f"{FLIGHT_LINE} unread: {'; '.join(missing)}. Whether this session already holds "
                f"an unfinished item is unknown ({FLIGHT_CITATION})."))
        return InFlightAnswer(NOTHING_HELD, (
            f"{FLIGHT_LINE} none: this session holds no unfinished item."))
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
    lines.append(_resume_line(own or held[0][0]))
    if own is None:
        lines.append("To start another item, land or release the one held first, hand its claim "
                     "over with its branch and tree kept (`holder.py hand-over`), or start the "
                     "other in another session.")
    return InFlightAnswer(ITEM_HELD, "\n".join(lines))


def require_run(skills_root: str | Path, value: str) -> None:
    """Refuse `--grouping-run` where the project runs no grouping's items as a set (§ 51)."""
    import config as reader  # noqa: PLC0415 -- every other subcommand runs without it
    import milestone  # noqa: PLC0415 -- the one reading of whether a set is run

    loaded, stop = reader.read_or_why(str(skills_root))
    why = stop or "no configuration is stated here"
    if loaded is not None:
        try:
            answer = milestone.decide(loaded)
        except (milestone.MilestoneError, reader.ConfigError) as error:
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


def _local_branch(root: str | Path, branch: str) -> bool:
    """Whether this machine already has the branch, ref name and all."""
    return git(
        root, "rev-parse", "--verify", "--quiet", REFS_PREFIX + branch, check=False
    ).returncode == 0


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

    The underscore arguments exist for `--self-test` and for nothing else: they are how the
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
    item = str(item) if item else item_in_branch(branch)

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
                        rules_split=rules_split, grouping_run=grouping_run,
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
    return "\n".join([f"{said} {note}" if note else said, holding_line, *split_lines])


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
        raise ClaimError(
            f"{tree} is there, and git's metadata directory for it could not be read"
            if Path(tree).exists() else f"nothing is at {tree}"
        )
    return (f"holder: this session ({holder.short(asker)}) is recorded as holding the claim; only "
            f"it enters the tree and writes the item's stores ({holder.CITATION}).")


# The identity § 3's `assign` writes where no map answers: the one the tracker authenticates as,
# in the spelling every adapter translates for itself.
AUTHENTICATED = "@me"

# How every assignee line opens, so a role reading the output finds it without parsing prose.
ASSIGNEE_LINE = "assignee:"


def _load_tracker_port(configuration: config.Config) -> port.Port:
    """The tracker port over a configuration already read. A seam the self-test replaces."""
    import port  # noqa: PLC0415 -- only `take` with an item needs the tracker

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
    import port  # noqa: PLC0415 -- only a route read needs the tracker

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
        import port  # noqa: PLC0415 -- see `_load_tracker_port`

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
    branch: str, landed: bool | None, *, keep_ref: bool, skills_root: str | Path = "."
) -> str:
    """The status line a release prints: the step back where one is owed, or why none was asked.

    ⛔ **Only an unlanded claim that was given up asks for anything.** A landed claim's item is
    moved by the merge's own route, a kept ref is a claim still standing, and a landing nobody
    could read is no ground for a move.
    """
    item = item_in_branch(branch)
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


def main_checkout(root: str | Path) -> str:
    """The repository's main checkout, whichever of its trees `root` is.

    git lists it first, which is the documented order of `worktree list`.
    """
    for line in git(root, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):]
    raise ClaimError(f"the main checkout of {root} could not be read")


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
        import enforce  # noqa: PLC0415 -- the lease store's one implementation

        return enforce.tree_giver(skills_root)(tree)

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


# --------------------------------------------------------------------------------------------
# --self-test
# --------------------------------------------------------------------------------------------


class Suite:
    def __init__(self) -> None:
        self.failures = 0

    def ok(self, label: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}")
        if not condition:
            self.failures += 1
            if detail:
                print(f"          {detail}")


def _hold_throttled_reads(suite: Suite) -> None:
    """A host read refused for a rate limit stays unestablished and names the limit and its wait."""
    print("\nhost reads refused for a rate limit:")
    module = sys.modules[__name__]
    held = (remote_url, host_slug)
    held_which: object = shutil.which
    held_run: object = subprocess.run

    def a_remote(_root: str | Path, _remote: str) -> str:
        return "a-remote"

    def a_slug(_url: str) -> str:
        return "an-owner/a-name"

    def a_client(_name: str) -> str:
        return "a-client"
    for label, limit in (
        ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
        ("the secondary limit's line under a 429",
         "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
    ):
        def refused(command: list[str], **_keywords: object) -> "subprocess.CompletedProcess[str]":
            return subprocess.CompletedProcess(command, 1, "", limit)

        setattr(module, "remote_url", a_remote)
        setattr(module, "host_slug", a_slug)
        setattr(shutil, "which", a_client)
        setattr(subprocess, "run", refused)
        try:
            holder = host_record(".", "origin", "feature/x")
        finally:
            setattr(module, "remote_url", held[0])
            setattr(module, "host_slug", held[1])
            setattr(shutil, "which", held_which)
            setattr(subprocess, "run", held_run)
        said = "; ".join(holder.unestablished)
        suite.ok(f"{label}: the ref's record stays unestablished, naming the limit and its wait",
                 holder.actor is None and "rate limit" in said and "60 s" in said, said)
        liveness = host_unread(subprocess.CompletedProcess(["gh"], 1, "", limit),
                               "what the host records about this branch's pull requests")
        suite.ok(f"{label}: the pull request read names the limit too",
                 "rate limit" in liveness and "60 s" in liveness, liveness)
    plain = host_unread(subprocess.CompletedProcess(["gh"], 1, "", "gh: Not Found (HTTP 404)"),
                        "the host's record of the ref could not be read")
    suite.ok("and a failure that is no rate limit reads as it did",
             plain == "the host's record of the ref could not be read", plain)


def _hold_stack_left(suite: Suite) -> None:  # noqa: PLR0915 -- one world, one case per rule
    """§ 10 -> What a stopped stack leaves: each case, and what keeps the tree whole."""
    print("\nwhat a stopped stack leaves is removed, or named with why it stays:")
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        # The store stands for the machine: one directory per tree, one file per thing left in it.
        store = Path(tmp) / "store"
        store.mkdir()
        tree, other = str(Path(tmp) / "own"), str(Path(tmp) / "other")
        listing = f"ls '{store}'/$(basename \"$MJOLNIR_TREE\") 2>/dev/null || true"
        remove = f"rm '{store}'/$(basename \"$MJOLNIR_TREE\")/\"$MJOLNIR_RESOURCE\""

        def leave(where: str, *names: str) -> None:
            held = store / os.path.basename(where)
            shutil.rmtree(held, ignore_errors=True)
            held.mkdir()
            for name in names:
                (held / name).write_text("data")

        def there(where: str) -> list[str]:
            return sorted(path.name for path in (store / os.path.basename(where)).iterdir())

        def released(stated: StackLeft | None, *, force: bool = False,
                     seconds_left: Callable[[], float] | None = None) -> str:
            """What the release of a fresh claim said, or its refusal."""
            if not Path(tree).exists():
                take(one, "feature/l", tree)
            try:
                return release(one, "feature/l", tree, left_behind=stated, force=force,
                               seconds_left=seconds_left)
            except ClaimError as refusal:
                return str(refusal)

        def whole() -> bool:
            return (Path(tree).exists() and _local_branch(one, "feature/l")
                    and remote_ref_sha(one, "origin", "feature/l") is not None)

        take(one, "feature/o", other)
        leave(tree, "data volume", "image")
        leave(other, "data-other")
        said = released(None)
        suite.ok("a project stating no listing has its release say what it always said",
                 "stack" not in said and there(tree) == ["data volume", "image"]
                 and not Path(tree).exists(), said)
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ what this tree's stack alone left is removed, each named, a blank inside a "
                 "name kept as printed",
                 there(tree) == [] and "removed `data volume`" in said
                 and "removed `image`" in said and not Path(tree).exists(), said)
        suite.ok("⛔ and another tree's data is not touched", there(other) == ["data-other"])
        said = released(StackLeft(listing, remove))
        suite.ok("a stack that left nothing is said to have", "nothing left by its stack" in said,
                 said)

        leave(tree, "image")
        said = released(StackLeft(listing))
        suite.ok("⛔ with no removal stated it is named with that reason, and left",
                 there(tree) == ["image"] and "left `image`" in said
                 and "resource_remove" in said and not Path(tree).exists(), said)

        leave(tree, "cache-shared", "image")
        said = released(StackLeft(listing, remove, (("^cache-", "every tree reads it"),)))
        suite.ok("⛔ what the project keeps stays and its reason is said, the rest is removed",
                 there(tree) == ["cache-shared"] and "every tree reads it" in said
                 and "removed `image`" in said, said)

        leave(tree, "image", "shared")
        leave(other, "shared")
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ a line another tree lists too is kept, and that tree is named",
                 there(tree) == ["shared"] and there(other) == ["shared"]
                 and "kept `shared`" in said and os.path.basename(other) in said, said)
        leave(one, "image")
        leave(tree, "image")
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ and so is one the main checkout lists", there(tree) == ["image"]
                 and there(one) == ["image"] and "kept `image`" in said, said)
        shutil.rmtree(store / os.path.basename(one))
        # A listing for the whole machine: it answers alike for every tree it is asked about.
        said = released(StackLeft("echo image", f"touch '{tmp}/ran'"))
        suite.ok("⛔ a listing that ignores the tree removes nothing",
                 not (Path(tmp) / "ran").exists() and "kept `image`" in said, said)
        only_own = f"case \"$MJOLNIR_TREE\" in */own) {listing};; *) echo away >&2; exit 3;; esac"
        said = released(StackLeft(only_own, remove))
        suite.ok("⛔ a tree whose listing goes unanswered keeps the line, and the reason is said",
                 there(tree) == ["image"] and "could not be read" in said and "exited 3" in said,
                 said)

        for what, stated, expected in (
            ("⛔ an unanswered listing", StackLeft("echo away >&2; exit 1", remove), "unanswered"),
            ("⛔ a removal that left it there", StackLeft(listing, "true"), "still there"),
            ("⛔ a removal that failed", StackLeft(listing, "echo in use; exit 1"), "in use"),
        ):
            said = released(stated)
            suite.ok(f"{what} keeps the tree and the claim whole, and says why",
                     whole() and expected in said and there(tree) == ["image"], said)
            said = released(stated, force=True)
            suite.ok("⛔ which --force does not skip", whole() and expected in said, said)
        said = released(StackLeft(listing, remove), seconds_left=lambda: 0.2)
        suite.ok("⛔ and so does a run with no time left to ask", whole() and "was not asked" in said,
                 said)
        ticks = iter([30.0])
        said = released(StackLeft(listing, remove), seconds_left=lambda: next(ticks, 0.2))
        suite.ok("⛔ and one whose time runs out before the other trees are asked",
                 whole() and "every other tree" in said and there(tree) == ["image"], said)
        said = released(StackLeft(listing, f"{remove}; echo gone already; exit 1"))
        suite.ok("⛔ a removal that exits nonzero over something gone has removed it",
                 there(tree) == [] and "removed `image`" in said and not Path(tree).exists(), said)

        print("\nwhat a person chose to keep:")
        both = StackLeft(listing, remove)
        take(one, "feature/l", tree)
        leave(tree, "data", "image")

        def refused(resource: str, why: str, stated: StackLeft | None, where: str = tree) -> str:
            return _message(lambda: keep_resource(one, where, resource, why, stated)) or ""

        for what, answer, expected in (
            ("a blank reason", refused("data", " ", both), "--why"),
            ("a project stating no listing", refused("data", "w", None), "resource_left"),
            ("a blank line", refused(" ", "w", both), "--resource"),
            ("the main checkout", refused("data", "w", both, one), "not a linked tree"),
        ):
            suite.ok(f"⛔ {what} is refused", expected in answer, answer)
        keep_resource(one, tree, "data", "I still read the figures in it", both)
        said = released(both)
        suite.ok("⛔ is left by the release and named with the person's words",
                 there(tree) == ["data"] and "I still read the figures in it" in said
                 and "removed `image`" in said, said)
        take(one, "feature/l", tree)
        where = kept_path(tree)
        assert where is not None
        suite.ok("and the record goes with the tree, so a later claim keeps nothing by it",
                 not where.exists())
        for shape in ("{ not json", "[]", "{}", '{"kept": {"data": "w"}}', '{"kept": ["data"]}'):
            where.write_text(shape)
            said = released(both)
            suite.ok(f"⛔ a record that cannot be read keeps the tree: `{shape}`",
                     whole() and "could not be read" in said and there(tree) == ["data"], said)
        where.unlink()
        leave(tree, "image")
        told = keep_resource(one, tree, "data", "it is still running", both)
        suite.ok("⛔ a choice made while the listing prints nothing of it is recorded, and said",
                 "does not print it now" in told and "data" in kept_by_person(tree), told)
        leave(tree, "data", "image")
        said = released(both)
        suite.ok("⛔ and is held once the stack is down and the listing prints it",
                 there(tree) == ["data"] and "it is still running" in said, said)
        take(one, "feature/l", tree)
        leave(tree, "image")
        keep_resource(one, tree, "imgae", "misspelt", both)
        said = released(both)
        suite.ok("⛔ one the listing never prints leaves everything, since it may be any of them",
                 there(tree) == ["image"] and "could not be told" in said, said)

        print("\na release that stops after a removal says what it removed:")
        take(one, "feature/l", tree)
        leave(tree, "a-volume", "b-image")
        ticks = iter([30.0, 30.0, 30.0, 30.0])
        said = released(both, seconds_left=lambda: next(ticks, 0.2))
        suite.ok("⛔ one out of time between two removals names the one that ran",
                 whole() and there(tree) == ["b-image"]
                 and "the removal of `a-volume` ran" in said and "ran out" in said, said)
        leave(tree, "image")
        real, this_module = _refuse_occupied, sys.modules[__name__]

        def entered(where_: str) -> None:
            """Somebody enters the tree while the removal runs."""
            if not there(tree):
                raise ClaimError("refused: occupied")
            real(where_)

        setattr(this_module, "_refuse_occupied", entered)
        try:
            said = released(both)
        finally:
            setattr(this_module, "_refuse_occupied", real)
        suite.ok("⛔ and so does one refused because somebody entered meanwhile",
                 whole() and "occupied" in said and "removed `image`" in said, said)


def _hold_attempts(suite: Suite) -> None:
    """§ 50's attempt trees: cut detached from the claim tree's head, and gone with its release."""
    print("\nattempt trees:")
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "7-x")
        take(one, "feature/7-x", tree)
        (Path(tree) / "test_x.py").write_text("assert True\n")
        made = cut_attempts(one, tree, 2, ["test_x.py"])
        suite.ok("attempts are cut beside the claim tree, numbered from one",
                 [str(p) for p in made] == [str(attempt_tree(tree, n)) for n in (1, 2)]
                 and all(p.is_dir() for p in made), repr(made))
        suite.ok("each starts at the claim tree's head",
                 all(git(p, "rev-parse", "HEAD").stdout == git(tree, "rev-parse", "HEAD").stdout
                     for p in made))
        suite.ok("⛔ and carries no branch, so nothing reads it as a claim",
                 all(git(p, "symbolic-ref", "-q", "HEAD", check=False).returncode != 0
                     for p in made))
        suite.ok("the laid files are copied over each",
                 all((p / "test_x.py").read_text() == "assert True\n" for p in made))
        suite.ok("the claim knows every attempt tree",
                 len(attempt_trees(one, tree)) == 2, repr(attempt_trees(one, tree)))
        suite.ok("⛔ a second cut over standing attempts is refused",
                 _raises(lambda: cut_attempts(one, tree, 2, ["test_x.py"])))
        suite.ok("⛔ one attempt is not cut: it is the claim tree itself",
                 _raises(lambda: cut_attempts(one, tree, 1)))
        out = release(one, "feature/7-x", tree)
        suite.ok("⛔ the release removes every attempt tree with the claim tree",
                 not attempts_dir(tree).exists() and attempt_trees(one, tree) == []
                 and "2 attempt tree(s) removed" in out, out)

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "8-y")
        take(one, "feature/8-y", tree)
        (Path(tree) / "work.txt").write_text("half done\n")
        suite.ok("⛔ a claim tree holding work beyond its head and the laid files is refused",
                 _raises(lambda: cut_attempts(one, tree, 2, [])))
        suite.ok("and the refusal leaves no attempt tree behind",
                 not attempts_dir(tree).exists() and attempt_trees(one, tree) == [])

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "9-z")
        take(one, "feature/9-z", tree)
        made = cut_attempts(one, tree, 2, [])
        suite.ok("⛔ a release asked from inside an attempt tree is refused, and removes nothing",
                 _raises(lambda: release(one, "feature/9-z", tree, here=str(made[0])))
                 and all(p.exists() for p in made) and Path(tree).exists())
        git(one, "worktree", "lock", str(made[0]))
        suite.ok("⛔ an attempt tree that will not go fails the release before the claim tree goes",
                 _raises(lambda: release(one, "feature/9-z", tree)) and Path(tree).exists()
                 and made[0].exists())
        git(one, "worktree", "unlock", str(made[0]))
        again = release(one, "feature/9-z")
        suite.ok("so a re-run naming no tree still finds every attempt tree and removes it",
                 attempt_trees(one, tree) == [] and not attempts_dir(tree).exists()
                 and not Path(tree).exists(), again)


def _instant(stamp: str) -> datetime:
    """A fixture's own timestamp as an instant, which the suite writes and so can always read."""
    read = moment(stamp)
    if read is None:
        raise ClaimError(f"the fixture's timestamp {stamp!r} did not parse")
    return read


class _Named(Protocol):
    """What `_bare_world` reads off its argument: a directory's name."""

    @property
    def name(self) -> str: ...


def _bare_world(stack: _Named) -> tuple[str, str, str]:
    """A bare repository standing in for the host, and two clones standing in for two sessions.

    Two *clones* rather than two sessions in one clone, deliberately: the race the claim exists to
    lose safely is between machines, and two sessions in one clone would be arbitrated by the
    local branch namespace -- the half that was never in doubt.
    """
    root = Path(stack.name)
    origin = root / "origin.git"
    # ⚠️ The integration branch is named explicitly rather than inherited. A bare repository's
    # HEAD follows whatever this machine's default branch name is, and where that differs from
    # the name the seed pushes, HEAD points at a ref nothing created -- so every clone checks
    # out nothing, has no local integration branch, and the suite dies resolving it instead of
    # testing anything. Measured: green on a machine configured one way, a crash on a runner
    # configured the other.
    subprocess.run(
        ["git", "init", "--quiet", "--bare", "--initial-branch=main", str(origin)], check=True
    )

    seed = root / "seed"
    # ⚠️ This clone is of a repository with no commits yet, which git warns about on stderr --
    # and `--quiet` does not cover a warning. The fixture is built this way on purpose, so the
    # warning carries no information, and this world is built once per section of the suite: the
    # copies pile up above the report and only make a reader hunt for a failure that is not
    # there. Captured rather than discarded: a clone that genuinely fails must still say why.
    seeded = subprocess.run(
        ["git", "clone", "--quiet", str(origin), str(seed)], capture_output=True, text=True
    )
    if seeded.returncode != 0:
        raise ClaimError(f"the fixture's seed clone failed: {seeded.stderr.strip()}")
    for key, value in (("user.email", "seed"), ("user.name", "Seed")):
        git(seed, "config", key, value)
    (seed / "README.md").write_text("seed\n")
    git(seed, "add", "README.md")
    git(seed, "commit", "--quiet", "-m", "seed")
    git(seed, "branch", "-M", "main")
    git(seed, "push", "--quiet", "origin", "main")

    one = root / "session-one"
    two = root / "session-two"
    for path in (one, two):
        subprocess.run(["git", "clone", "--quiet", str(origin), str(path)], check=True)
    return str(origin), str(one), str(two)


def _free_item(number: str) -> dict[str, object]:
    """An item § 10's tracker reading finds nothing against: open, and assigned to nobody."""
    return {"number": number, "state": "open", "assignees": []}


def _fake_tracker(operations: dict[str, object]) -> Callable[[config.Config], port.Port]:
    """A tracker port over the configuration handed in, answered by `operations` and no host."""
    import port  # noqa: PLC0415 -- see `_load_tracker_port`

    def load(configuration: config.Config) -> port.Port:
        return port.Port(configuration, port.port_spec(), adapter=port.Adapter(operations))

    return load


# The people block every shipped example states, swapped for a map in the assignee fixtures.
_ABSENT_PEOPLE = re.compile(r"^people:\n(?:(?:  .*|)\n)*?(?=\S)", re.MULTILINE)


def _assignee_project(root: Path, people: str | None) -> str:
    """A project at `root` stating the shipped GitHub Issues example, its people block swapped."""
    example = (
        Path(__file__).resolve().parent.parent / "config" / "examples" / "github-issues.yaml"
    ).read_text()
    if people is not None:
        found = _ABSENT_PEOPLE.search(example)
        if found is None:
            raise ClaimError("the fixture's example no longer states a people block to swap")
        example = example[: found.start()] + people + example[found.end():]
    stated = root / ".claude" / "mjolnir.yaml"
    stated.parent.mkdir(parents=True, exist_ok=True)
    stated.write_text(example)
    return str(root)


def _hold_assignee(suite: Suite) -> None:
    """The assignee write `take` performs beside the claim: its four arms, and the claim standing."""
    import port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = sys.modules[__name__]
    written: list[tuple[str, str]] = []

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        written.append((str(number), who))
        return {"number": number, "assignees": [who]}

    def refuses(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        raise port.HostUnavailable(f"the host turned away assigning {who} to {number}")

    def assigned(root: str, tracker: dict[str, object], role: str | None = None) -> str:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return assign_claimed("12", skills_root=root, role=role)
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    with tempfile.TemporaryDirectory() as tmp:
        mapped = Path(tmp) / "mapped"
        (mapped).mkdir()
        (mapped / "people.yaml").write_text("developer: the-developer\n")
        map_root = _assignee_project(
            mapped, "people:\n  carrier: file\n  source: people.yaml\n  key: handle\n\n"
        )
        plain_root = _assignee_project(Path(tmp) / "plain", None)

        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ the assignee written is the map's answer for the role",
                 written == [("12", "the-developer")], repr(written))
        suite.ok("and the output says it came from the map, naming the role and the pointer",
                 said.startswith(ASSIGNEE_LINE) and "written" in said and "'developer'" in said
                 and "people.yaml" in said, said)

        # ⛔ No role stated: the one the gate compares against is the one written. The gate is
        # the example's own with the check appended, so a reader refusing the pair would say so.
        gated = Path(map_root) / ".claude" / "mjolnir.yaml"
        ungated = gated.read_text()
        closed = '  - { check: no_open_blockers, stop: "An issue this one depends on has not landed yet." }\n'
        if closed not in ungated:
            raise ClaimError("the fixture's example no longer ends its gate on no_open_blockers")
        gated.write_text(ungated.replace(
            closed,
            closed + '  - { check: assignee_matches_role, role: developer, stop: "Not yours." }\n',
            1,
        ))
        written.clear()
        said = assigned(map_root, {"assign": assigns})
        suite.ok("⛔ with no role stated, the gate's `assignee_matches_role` role is the one written",
                 written == [("12", "the-developer")], repr(written) + " " + said)

        # The planted violation the gate exists against: a stated role the gate does not compare.
        (mapped / "people.yaml").write_text("developer: the-developer\nreviewer: the-reviewer\n")
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="reviewer")
        suite.ok("⛔ a stated role the gate does not compare against loses to the gate's",
                 written == [("12", "the-developer")], repr(written) + " " + said)
        suite.ok("and the output names the stated role it did not use",
                 "'reviewer' was not used" in said, said)

        gated.write_text(ungated.replace(
            closed,
            closed
            + '  - { check: assignee_matches_role, role: developer, stop: "Not yours." }\n'
            + '  - { check: assignee_matches_role, role: reviewer, stop: "Not theirs." }\n',
            1,
        ))
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ a gate naming several roles chooses none, writing the authenticated identity",
                 written == [("12", AUTHENTICATED)] and "several roles" in said, said)
        (mapped / "people.yaml").write_text("developer: the-developer\n")
        gated.write_text(ungated)
        written.clear()
        said = assigned(map_root, {"assign": assigns})
        suite.ok("and with neither, the authenticated identity is written and the output says why",
                 written == [("12", AUTHENTICATED)] and "no role was named" in said, said)

        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="reviewer")
        suite.ok("⛔ a map naming no such role falls back to the authenticated identity",
                 written == [("12", AUTHENTICATED)], repr(written))
        suite.ok("and the output names the stop it fell back from",
                 "authenticates as" in said and "'reviewer'" in said, said)

        written.clear()
        said = assigned(plain_root, {"assign": assigns})
        suite.ok("⛔ a project carrying no map writes the identity the tracker authenticates as",
                 written == [("12", AUTHENTICATED)], repr(written))
        suite.ok("and the output says no map is carried",
                 "written" in said and "people.carrier: none" in said, said)

        (mapped / "people.yaml").unlink()
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ a map pointer that does not resolve falls back too, and says so",
                 written == [("12", AUTHENTICATED)] and "stopped" in said, said)

        written.clear()
        said = assigned(plain_root, {})
        suite.ok("⛔ `assign` unavailable is reported as not written, never as written",
                 not written and "not written" in said and "unavailable" in said
                 and "claim stands" in said, said)

        said = assigned(plain_root, {"assign": refuses})
        suite.ok("⛔ a write the host turns away is reported failed, with the host's words",
                 "not written" in said and "failed" in said and "turned away" in said
                 and "claim stands" in said, said)

        # The planted violation: a write that raises past the port's own outcomes. The line has to
        # come back anyway, or a crash after the claim reads as a refusal of it.
        def explodes(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
            raise RuntimeError("an adapter fault")

        said = assigned(plain_root, {"assign": explodes})
        suite.ok("and a write that raises is reported, never raised past the claim",
                 "not written" in said and "an adapter fault" in said, said)

        # ⛔ The claim through the command: a failed write leaves it standing and the exit the
        # claim's.
        with tempfile.TemporaryDirectory() as world:
            class _Stack:
                name = world

            origin, one, _ = _bare_world(_Stack())
            _assignee_project(Path(one), None)
            trees = str(Path(world) / "trees")
            out, err = io.StringIO(), io.StringIO()
            kept = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"assign": refuses, "read_item": _free_item}))
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main([
                        "take", "--repo-root", one, "--branch-prefix", "feature", "--item", "12",
                        "--title", "x", "--tree-dir", trees, "--skills-root", one,
                    ])
            finally:
                setattr(this_module, "_load_tracker_port", kept)
            published = git(origin, "rev-parse", "--verify", "--quiet",
                            f"{REFS_PREFIX}feature/12-x", check=False).stdout.strip()
            suite.ok("⛔ a failed assignee write leaves the claim taken and the exit zero",
                     code == 0 and bool(published) and (Path(trees) / "12-x").is_dir()
                     and "claimed `feature/12-x`" in out.getvalue(), out.getvalue() + err.getvalue())
            suite.ok("and the command's output carries the failure in words",
                     "not written" in out.getvalue() and "claim stands" in out.getvalue(),
                     out.getvalue())


def _hold_tracker_reading(suite: Suite) -> None:
    """§ 10's tracker reading before a take: each arm planted, and a take-over carried out."""
    import port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = sys.modules[__name__]
    item: dict[str, object] = {}
    assigned: list[tuple[str, str, bool]] = []

    def reads(number: str) -> dict[str, object]:
        return {"number": number, **item}

    def identity() -> dict[str, object]:
        return {"login": "me"}

    def assigns(number: str, who: str = AUTHENTICATED, replace: bool = False) -> dict[str, object]:
        assigned.append((str(number), who, replace))
        held = [] if replace else list(_listed(item.get("assignees")))
        return {"number": number, "assignees": [*held, {"login": "me"}]}

    def raises(number: str) -> dict[str, object]:
        raise port.HostUnavailable("the host did not answer")

    ours: list[str] = []

    def held(root: str, tracker: dict[str, object], **stands: object) -> str | None:
        item.clear()
        item.update(stands)
        ours.clear()
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return tracker_hold("12", skills_root=root, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    whole: dict[str, object] = {"read_item": reads, "read_identity": identity}
    with tempfile.TemporaryDirectory() as tmp:
        board = _status_project(Path(tmp) / "board", "github-projects.yaml")

        said = held(board, whole, status="Todo", assignees=[])
        suite.ok("an item in its first status with nobody assigned is not held", said is None,
                 repr(said))

        said = held(board, whole, status="In Progress", assignees=[])
        suite.ok("⛔ an item in `in_flight` with no ref claiming it is held, the status named",
                 said is not None and HELD_ON_TRACKER in said and "`in_flight`" in said
                 and "`In Progress`" in said, repr(said))
        said = held(board, whole, status="Merged", assignees=[])
        suite.ok("⛔ so is one further on than `in_flight`", said is not None
                 and "`code_landed`" in said, repr(said))

        said = held(board, whole, status="Todo", assignees=[{"login": "somebody"}])
        suite.ok("⛔ an item assigned to somebody else is held, and the assignee is named",
                 said is not None and "`somebody`" in said and "not to this claim's identity" in said,
                 repr(said))

        said = held(board, whole, status="Todo", assignees=[{"login": "me"}])
        suite.ok("⛔ an item in `initial` assigned to this claim's own identity alone is not held, "
                 "and reads as already ours",
                 said is None and ours == ["me"], repr((said, ours)))

        said = held(board, whole, status="In Progress", assignees=[{"login": "me"}])
        suite.ok("⛔ an item past `initial` assigned to this claim's own identity with no ref is "
                 "held as a possible orphan, never read as free",
                 said is not None and "possible orphan" in said and "`me`" in said and not ours,
                 repr((said, ours)))
        said = held(board, whole, status="Merged", assignees=[{"login": "me"}])
        suite.ok("⛔ so is one further on, the status and the possible orphan both named",
                 said is not None and "`code_landed`" in said and "possible orphan" in said
                 and not ours, repr((said, ours)))

        said = held(board, whole, status="Todo", assignees=[{"login": "me"}, {"login": "somebody"}])
        suite.ok("⛔ an item in `initial` with a co-assignee besides this claim's identity is held",
                 said is not None and "`somebody`" in said and not ours, repr((said, ours)))

        said = held(board, whole, status="a column nothing maps", assignees=[{"login": "me"}])
        suite.ok("⛔ an item assigned to this claim's identity whose status is unread is held",
                 said is not None and "status is unread" in said and "possible orphan" in said
                 and not ours, repr((said, ours)))

        said = held(board, {"read_item": reads}, status="Todo", assignees=[{"login": "me"}])
        suite.ok("⛔ where whose identity it is cannot be read, the assignee still holds the take",
                 said is not None and "unestablished" in said and "read_identity" in said, repr(said))

        said = held(board, {}, status="Todo", assignees=[])
        suite.ok("⛔ `read_item` unavailable holds the take, the reading named unread",
                 said is not None and "unread" in said and "read_item" in said, repr(said))
        said = held(board, {"read_item": raises, "read_identity": identity})
        suite.ok("⛔ a read the host did not answer holds the take, never reads as free",
                 said is not None and "unread" in said and "did not answer" in said, repr(said))
        said = held(board, whole, status="Todo")
        suite.ok("⛔ an answer carrying no assignee field reads the assignees unread",
                 said is not None and "assignees are unread" in said, repr(said))
        said = held(board, whole, status="a column nothing maps", assignees=[])
        suite.ok("⛔ a status word nothing maps reads the status unread",
                 said is not None and "status is unread" in said, repr(said))

        # ⛔ A landed change places an item past `in_flight` legitimately -- a second change under
        # it -- so only `in_flight` itself holds then.
        item.clear()
        item.update(status="Merged", assignees=[])
        kept_loader = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(whole))
        try:
            second = tracker_hold("12", skills_root=board, landed_change=True)
            item.update(status="In Progress")
            flying = tracker_hold("12", skills_root=board, landed_change=True)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ an item past `in_flight` with a landed change under it is not held",
                 second is None, repr(second))
        suite.ok("but one in `in_flight` is held even with a landed change under it",
                 flying is not None and "`in_flight`" in flying, repr(flying))

        # ⛔ A project mapping no status to a role is told so, rather than held or left silent.
        def no_ladder() -> list[str]:
            return []

        def unmapped_loader(configuration: config.Config) -> port.Port:
            # A port over a project mapping no status to a role: its ladder is empty.
            tracker = _fake_tracker(whole)(configuration)
            setattr(tracker, "roles", no_ladder)
            return tracker

        notes: list[str] = []
        item.clear()
        item.update(status="Todo", assignees=[])
        setattr(this_module, "_load_tracker_port", unmapped_loader)
        try:
            quiet = tracker_hold("12", skills_root=board, notes=notes)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ a project mapping no status to a role is told the status was not read",
                 any("no status here maps a role" in note for note in notes), repr((quiet, notes)))

        # ⛔ With no status to read, nothing says the item is unstarted, so an item assigned to
        # this claim's own identity is still held as a possible orphan.
        item.update(assignees=[{"login": "me"}])
        ours.clear()
        setattr(this_module, "_load_tracker_port", unmapped_loader)
        try:
            unladdered = tracker_hold("12", skills_root=board, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ and an item assigned to this claim's identity there is held, its status unread",
                 unladdered is not None and "possible orphan" in unladdered and not ours,
                 repr((unladdered, ours)))

        # ⛔ `ready` is short of `in_flight` but past `initial`, so an item standing in it and
        # assigned to this claim's identity is gated and may be under way: still held.
        def in_ready(number: object) -> tuple[str | None, str | None, str | None]:
            return "ready", "Ready", None

        def ready_loader(configuration: config.Config) -> port.Port:
            # A port over a project whose item stands in a status mapped to `ready`.
            tracker = _fake_tracker(whole)(configuration)
            setattr(tracker, "role_held", in_ready)
            return tracker

        item.update(status="Ready", assignees=[{"login": "me"}])
        ours.clear()
        setattr(this_module, "_load_tracker_port", ready_loader)
        try:
            gated = tracker_hold("12", skills_root=board, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ an item in `ready` assigned to this claim's identity alone is held, never read "
                 "as unstarted", gated is not None and "possible orphan" in gated and not ours,
                 repr((gated, ours)))

        # ⛔ A map's handle matches an assignee by an account id as well as a login, the shape a
        # tracker addressing people by id gives one.
        import config  # noqa: PLC0415 -- see `_load_tracker_port`

        board_config, _stop = config.read_or_why(board)
        kept_identity = _identity_to_assign

        def by_handle(configuration: config.Config, stated: str | None) -> tuple[str, str]:
            return "acc-1", "the map's answer"

        by_map: dict[str, object] | None = None
        if board_config is not None:
            setattr(this_module, "_identity_to_assign", by_handle)
            try:
                by_map, _unknown = claiming_identity(
                    board_config, _fake_tracker(whole)(board_config), None
                )
            finally:
                setattr(this_module, "_identity_to_assign", kept_identity)
        suite.ok("⛔ a map's handle is this claim's own identity on a tracker that matches by id",
                 by_map is not None and same_person({"id": "acc-1", "name": "Me"}, by_map),
                 repr(by_map))

    # ⛔ A live ref of the very name this start derives is the push's to refuse, with the true
    # answer; the tracker reading is not taken over it.
    with tempfile.TemporaryDirectory() as world:
        class _Sibling:
            name = world

        origin, one, _ = _bare_world(_Sibling())
        git(one, "push", "-q", "origin", f"HEAD:{REFS_PREFIX}feature/12-x")
        asked: list[bool] = []
        try:
            take(one, prefix="feature", item="12", title="x", tree=str(Path(world) / "t"),
                 before_publish=asked.append)
            refused = ""
        except ClaimError as error:
            refused = str(error)
        suite.ok("⛔ a live ref of this start's own name is refused by the push, not read as held "
                 "on the tracker", not asked and "is taken" in refused and HELD_ON_TRACKER not in refused,
                 repr((asked, refused)))

        # ⛔ Through the command: a hold is a refusal that leaves nothing behind, and a take-over is
        # the person's answer carried into the assignee write.
        with tempfile.TemporaryDirectory() as world:
            class _Stack:
                name = world

            origin, one, _ = _bare_world(_Stack())
            _status_project(Path(one), "github-projects.yaml")
            trees = str(Path(world) / "trees")
            tracker = {**whole, "assign": assigns}

            def took(number: str, *extra: str) -> tuple[int, str]:
                out, err = io.StringIO(), io.StringIO()
                kept = _load_tracker_port
                setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
                try:
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = main([
                            "take", "--repo-root", one, "--branch-prefix", "feature",
                            "--item", number, "--title", "x", "--tree-dir", trees,
                            "--skills-root", one, *extra,
                        ])
                finally:
                    setattr(this_module, "_load_tracker_port", kept)
                return int(str(code)), out.getvalue() + err.getvalue()

            def published(number: str) -> str:
                return git(origin, "rev-parse", "--verify", "--quiet",
                           f"{REFS_PREFIX}feature/{number}-x", check=False).stdout.strip()

            item.clear()
            item.update(status="Todo", assignees=[{"login": "somebody"}])
            code, said = took("12")
            suite.ok("⛔ a take the tracker holds is refused before any ref or tree exists",
                     code != 0 and HELD_ON_TRACKER in said and not published("12")
                     and not (Path(trees) / "12-x").exists() and not assigned, said)

            code, said = took("12", "--take-over", "replace")
            suite.ok("⛔ the person's take-over claims it, and replace is what the write asks for",
                     code == 0 and bool(published("12")) and assigned == [("12", AUTHENTICATED, True)]
                     and "asked to replace" in said and "now reads `me`" in said, said)

            assigned.clear()
            item.update(status="Todo", assignees=[{"login": "somebody"}])
            code, said = took("13", "--take-over", "keep")
            suite.ok("and keep writes beside the existing assignee, the line naming both",
                     code == 0 and assigned == [("13", AUTHENTICATED, False)]
                     and "asked to keep" in said and "`somebody`, `me`" in said, said)

            assigned.clear()
            item.update(status="Todo", assignees=[{"login": "me"}])
            code, said = took("14")
            suite.ok("⛔ an unstarted item already ours is claimed with no take-over, the tree cut",
                     code == 0 and bool(published("14")) and (Path(trees) / "14-x").is_dir()
                     and HELD_ON_TRACKER not in said, said)
            suite.ok("and the assignee line says it already read as ours, nothing rewritten",
                     not assigned and "already read as ours" in said and "`me`" in said
                     and "Nothing was written" in said, said)

            item.update(status="In Progress", assignees=[{"login": "me"}])
            code, said = took("15")
            suite.ok("⛔ but one already in flight and ours is refused, nothing left behind",
                     code != 0 and "possible orphan" in said and not published("15")
                     and not assigned, said)


def _listed(value: object) -> list[object]:
    """A list, or the empty one: the fixtures' own reading of an assignee field."""
    return list(value) if isinstance(value, list) else []


def _race(
    one: str, two: str, tmp: str, names: tuple[str, str], *, winner_rule: bool = True,
    retakes: int = RETAKE_ATTEMPTS,
) -> list[str]:
    """Two takes on one item under two names, held together after their last look and after the
    push, so each post-check reads both refs -- the order the measured race took. What each take
    said, in order."""
    import threading  # noqa: PLC0415 -- the suite's alone

    checked, pushed = threading.Barrier(2, timeout=60), threading.Barrier(2, timeout=60)
    said = ["", ""]

    def checked_both(_landed: bool) -> None:
        checked.wait()

    def pushed_both() -> None:
        pushed.wait()

    def run(index: int, root: str, branch: str) -> None:
        try:
            said[index] = take(
                root, branch, str(Path(tmp) / f"race{index}"),
                before_publish=checked_both, _after_publish=pushed_both, _last_look=False,
                _winner_rule=winner_rule, _retakes=retakes,
            )
        except (ClaimError, threading.BrokenBarrierError) as exc:
            said[index] = str(exc) if str(exc).startswith("refused") else f"refused: {exc}"

    threads = [
        threading.Thread(target=run, args=(0, one, names[0])),
        threading.Thread(target=run, args=(1, two, names[1])),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return said


def _hold_session_holder(suite: Suite) -> None:
    """Issue 816: two sessions in one checkout, the loser told the claim is another session's."""
    print("\ntwo sessions in one checkout, and the session holding a claim:")
    a, b = "session-a-816", "session-b-816"
    branch = "feature/81-shared"
    with tempfile.TemporaryDirectory() as tmp:
        _hold_session_holder_in(suite, tmp, a, b, branch)


def _hold_session_holder_in(suite: Suite, tmp: str, a: str, b: str, branch: str) -> None:
    import holder  # noqa: PLC0415 -- the suite's
    import entering  # noqa: PLC0415 -- the suite's

    stack = tempfile.TemporaryDirectory(dir=tmp)
    _, one, _ = _bare_world(stack)
    tree = str(Path(tmp) / "81-shared")
    said_a = take(one, branch, tree, session=a)
    suite.ok("the winner's take records it as the holder and says so",
             "holder: this session" in said_a and holder.verdict(one, "81", a).kind
             == holder.HOLDS, said_a)
    # One second apart, from the same checkout: the shape the item measured.
    said_b = ""
    try:
        take(one, branch, str(Path(tmp) / "81-shared-b"), session=b)
    except ClaimError as exc:
        said_b = str(exc)
    suite.ok("⛔ the loser's refusal names the claim as another session's",
             "taken by another session" in said_b and "not this session's claim" in said_b,
             said_b)
    previous = os.environ.get(holder.SESSION_ENV)
    os.environ[holder.SESSION_ENV] = b
    try:
        after = status(one, branch).report()
    finally:
        if previous is None:
            os.environ.pop(holder.SESSION_ENV, None)
        else:
            os.environ[holder.SESSION_ENV] = previous
    suite.ok("⛔ and the loser's status that follows names another session as the holder",
             f"another session ({holder.short(a)})" in after, after)
    provisional = Status(True, "0" * 40, Holder(), Liveness(
        False, "young", provisional=True), False).report()
    suite.ok("⛔ a provisional reading says another session mid-start, never this one's",
             "another session mid-start, never this session's claim" in provisional
             and "second provisional or taken reading means the item is taken" in provisional,
             provisional)

    # Bullet 6: the holder works in its tree through `cd` alone, so no process stands in it
    # -- this suite's own process included, its cwd being elsewhere.
    sha = remote_ref_sha(one, "origin", branch) or ""
    holder.refresh(a, one)
    unleased = read_liveness(one, "origin", branch, "main", sha, lease_arm=False)
    suite.ok("with the lease arm planted away a holder outside its tree reads not live "
             "(so the lease is what sees it)", not unleased.live, unleased.reason)
    leased = read_liveness(one, "origin", branch, "main", sha)
    suite.ok("⛔ with it, the holder whose lease is fresh reads live",
             leased.live and "refreshed its lease" in leased.reason, leased.reason)
    refused_again = ""
    try:
        take(one, branch, str(Path(tmp) / "81-shared-c"), session=b)
    except ClaimError as exc:
        refused_again = str(exc)
    suite.ok("⛔ and a second take on it is refused, reading the holder live off its lease rather "
             "than as an orphan to ask about",
             refused_again.startswith("refused") and "refreshed its lease" in refused_again
             and "orphaned-candidate" not in refused_again, refused_again)

    # Bullet 2: two bare starts one second apart, each walking the same ordered candidates.
    # ⛔ The loser moves on only where the refusal itself says the claim is another session's;
    # a refusal leaving that open is read the way the measured session read it -- as possibly its
    # own, the item kept -- so the check reddens with the wording gone.
    def start(session: str, candidates: list[str]) -> tuple[str, str]:
        for item in candidates:
            leaf = f"{item}-cand"
            try:
                take(one, f"feature/{leaf}", str(Path(tmp) / f"{leaf}-{session}"),
                     session=session)
                return item, str(Path(tmp) / f"{leaf}-{session}")
            except ClaimError as exc:
                if "taken by another session" in str(exc):
                    continue
                return item, ""
        return "", ""

    won = start(a, ["91", "92"])
    lost = start(b, ["91", "92"])
    suite.ok("⛔ the losing start ends on its next candidate, not the winner's item",
             won[0] == "91" and lost[0] == "92", f"{won} / {lost}")
    payload: dict[str, object] = {"tool_name": "EnterWorktree", "session_id": b,
                                  "tool_input": {"path": won[1]}, "cwd": one,
                                  "transcript_path": ""}
    entry = entering.holder_answer(payload)
    suite.ok("⛔ and its entry into the winner's tree is refused",
             '"deny"' in json.dumps(entry) and "another session" in json.dumps(entry),
             json.dumps(entry))
    refused_text = (Path(__file__).resolve().parent.parent / "skills" / "start" / "references"
                    / "claim-refused.md").read_text(encoding="utf-8")
    suite.ok("⛔ the start's procedure has no step overruling a refusal by comparing times",
             "No step compares a ref's or a tree's times with this session's calls"
             in " ".join(refused_text.split()), "claim-refused.md")


def _hold_in_flight(suite: Suite) -> None:
    """Issue 895: a start in a session holding an unfinished item is declined, through `main`."""
    print("\nan item in flight in the session, and the start it stops:")
    this_module = sys.modules[__name__]

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        return {"number": number, "assignees": [who]}

    def at_once(_seconds: float) -> None:
        return None

    kept_port, kept_sleep = _load_tracker_port, _sleep
    setattr(this_module, "_load_tracker_port",
            _fake_tracker({"assign": assigns, "read_item": _free_item}))
    setattr(this_module, "_sleep", at_once)
    try:
        for hold in (_hold_second_item, _hold_relative_tree, _hold_unrecorded_holder,
                     _hold_failed_cut, _hold_handed_over, _hold_ended_items, _hold_grouping_run,
                     _hold_unread_flight):
            with tempfile.TemporaryDirectory() as tmp:
                hold(suite, tmp)
    finally:
        setattr(this_module, "_load_tracker_port", kept_port)
        setattr(this_module, "_sleep", kept_sleep)
    _hold_in_flight_text(suite)


class _Starts:
    """One clone of a bare host, and the claim command run in it as a named session."""

    def __init__(self, tmp: str, *, runs_sets: bool = False) -> None:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        self._stack = stack
        self.origin, self.one, self.two = _bare_world(stack)
        _status_project(Path(self.one), "github-issues.yaml")
        if runs_sets:
            stated = Path(self.one) / ".claude" / "mjolnir.yaml"
            whole = stated.read_text()
            if whole.count("\n  milestone: none\n") != 1:
                raise ClaimError("the fixture's example no longer states `milestone: none`")
            stated.write_text(whole.replace("\n  milestone: none\n", "\n  milestone: workflow\n"))
        self.trees = Path(tmp) / "trees"
        for clone in (self.one, self.two):
            git(clone, "config", "user.email", "t@t")
            git(clone, "config", "user.name", "T")

    def run(self, session: str, *argv: str) -> tuple[int, str]:
        import holder  # noqa: PLC0415 -- the suite's

        before = os.environ.pop(holder.SESSION_ENV, None)
        if session:
            os.environ[holder.SESSION_ENV] = session
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = main([*argv, "--skills-root", self.one])
        finally:
            os.environ.pop(holder.SESSION_ENV, None)
            if before is not None:
                os.environ[holder.SESSION_ENV] = before
        return int(str(code)), out.getvalue()

    def take(self, session: str, item: str, *extra: str) -> tuple[int, str]:
        return self.run(session, "take", "--repo-root", self.one, "--branch-prefix", "feature",
                        "--item", item, "--title", "x", "--tree-dir", str(self.trees), *extra)

    def left(self, item: str) -> list[str]:
        """What of a claim on `item` exists: the ref on the host, the branch here, the tree."""
        ref = f"{REFS_PREFIX}feature/{item}-x"
        return [what for what, there in (
            ("ref", git(self.origin, "rev-parse", "--verify", "--quiet", ref, check=False)
             .returncode == 0),
            ("branch", _local_branch(self.one, f"feature/{item}-x")),
            ("tree", self.tree(item).exists())) if there]

    def tree(self, item: str) -> Path:
        return self.trees / f"{item}-x"

    def work(self, item: str) -> None:
        """A commit of the item's own, published on its claim."""
        (self.tree(item) / f"{item}.txt").write_text("work\n")
        git(self.tree(item), "add", f"{item}.txt")
        git(self.tree(item), "commit", "--quiet", "-m", f"item {item}")
        git(self.tree(item), "push", "--quiet", "origin", f"feature/{item}-x")

    def work_again(self, item: str) -> None:
        """A second commit on the claim, over whatever its ref was moved to."""
        (self.tree(item) / f"{item}.txt").write_text("again\n")
        git(self.tree(item), "commit", "--quiet", "-am", f"item {item} again")
        git(self.tree(item), "push", "--quiet", "--force", "origin", f"feature/{item}-x")

    def squash(self, item: str, *, moved_on: bool) -> None:
        """The item squash-merged on the host, from another clone; then its file changed again."""
        git(self.two, "fetch", "--quiet", "origin")
        git(self.two, "merge", "--quiet", "--squash", f"origin/feature/{item}-x")
        git(self.two, "commit", "--quiet", "-m", f"item {item} landed")
        if moved_on:
            (Path(self.two) / f"{item}.txt").write_text("later\n")
            git(self.two, "commit", "--quiet", "-am", "later")
        git(self.two, "push", "--quiet", "origin", "HEAD:main")


def _hold_second_item(suite: Suite, tmp: str) -> None:
    this_module = sys.modules[__name__]
    world = _Starts(tmp)
    a, b = "session-a-895", "session-b-895"

    # ⛔ The plant: with the reading taken away, the second claim is taken beside the first.
    reading = in_flight_answer

    def nothing_held(*_args: object, **_named: object) -> InFlightAnswer:
        return InFlightAnswer(NOTHING_HELD, "")

    setattr(this_module, "in_flight_answer", nothing_held)
    try:
        first, second = world.take("session-p-895", "1"), world.take("session-p-895", "2")
    finally:
        setattr(this_module, "in_flight_answer", reading)
    suite.ok("with the reading planted away one session claims two items (so the reading is what "
             "stops it)", first[0] == second[0] == 0 and len(world.left("2")) == 3, second[1])

    code, said = world.run(a, "in-flight")
    suite.ok("a session holding nothing is told so, and exits 0",
             code == 0 and said.startswith(f"{FLIGHT_LINE} none"), said)
    code, said = world.take(a, "7")
    suite.ok("and its first item is taken, with nothing said of an item in flight",
             code == 0 and "claimed `feature/7-x`" in said and FLIGHT_LINE not in said, said)

    code, said = world.take(a, "8")
    suite.ok("⛔ a second item is declined with no ref, branch or tree left",
             code == 1 and said.startswith("refused") and world.left("8") == [],
             f"{world.left('8')} {said}")
    tree = str(world.tree("7").resolve())
    suite.ok("⛔ the refusal names the held item, its branch and its tree, and how to resume it",
             "holds item 7" in said and "`feature/7-x`" in said and tree in said
             and f"To resume item 7, enter its tree {tree}" in said, said)
    bare_code, bare = world.run(a, "in-flight")
    suite.ok("⛔ a start naming nothing is declined with the same answer before any item is chosen",
             bare_code == 1 and bare == said, bare)
    others = [world.take(a, item) for item in ("9", "10")]
    suite.ok("⛔ and no later candidate is taken either",
             [one[0] for one in others] == [1, 1] and world.left("9") == world.left("10") == [],
             repr(others))
    code, named = world.run(a, "take", "--repo-root", world.one, "--branch", "feature/8-x",
                            "--tree", str(world.tree("8")))
    suite.ok("⛔ nor by a branch named by hand", code == 1 and world.left("8") == [], named)
    keyed = world.trees / "by-key"
    code, named = world.run(a, "take", "--repo-root", world.one, "--branch", "feature/KEY-9-y",
                            "--tree", str(keyed))
    suite.ok("⛔ nor by one named by hand for a keyed item",
             code == 1 and not keyed.exists() and not _local_branch(world.one, "feature/KEY-9-y"),
             named)
    own = in_flight_answer([world.one], item="-".join(("KEY", "7")), session=a)
    suite.ok("⛔ a keyed item whose claim carries its number alone is still read as the one held",
             "already this session's own claim" in own.text, own.text)

    code, said = world.take(a, "7")
    suite.ok("⛔ naming the held item points at resuming it, and never calls it another session's",
             code == 1 and "already this session's own claim" in said
             and f"To resume item 7, enter its tree {tree}" in said
             and "another session" not in said, said)

    code, said = world.take(b, "8")
    suite.ok("⛔ another session in the same clone takes the other item",
             code == 0 and len(world.left("8")) == 3, said)
    code, said = world.take(b, "7")
    suite.ok("while the held item is still refused to it, as the session's holding it",
             code == 1 and "this session already holds item 8" in said, said)


@contextlib.contextmanager
def _standing_outside(tmp: str) -> Iterator[None]:
    outside = Path(tmp) / "outside"
    outside.mkdir(exist_ok=True)
    before = os.getcwd()
    os.chdir(outside)
    try:
        yield
    finally:
        os.chdir(before)


def _hold_relative_tree(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415

    this_module = sys.modules[__name__]
    world = _Starts(tmp)
    world.trees = (Path(world.one) / "trees").resolve()
    a, b, c, d = (f"session-{name}-937" for name in "abcd")

    def derived(session: str, item: str) -> tuple[int, str]:
        return world.run(session, "take", "--repo-root", world.one, "--branch-prefix", "feature",
                         "--item", item, "--title", "x", "--tree-dir", "trees")

    def held_by(item: str) -> object:
        at = holder.record_path(world.tree(item))
        return (holder.read_record(at) or {}).get("session") if at else None

    resolver = tree_at

    def as_handed(_root: str | Path, tree: str | Path) -> str:
        return str(tree)

    setattr(this_module, "tree_at", as_handed)
    try:
        with _standing_outside(tmp):
            code, said = derived(a, "7")
    finally:
        setattr(this_module, "tree_at", resolver)
    suite.ok("with the resolver planted away the holder is not found (so the resolver is what "
             "records it)", code == 1 and "nothing is at trees/7-x" in said, said)
    suite.ok("⛔ and that reads as no claim, with the reason found and nothing left behind",
             "claimed `" not in said and "not a linked tree" not in said
             and world.left("7") == [], f"{world.left('7')} {said}")

    with _standing_outside(tmp):
        code, said = derived(a, "7")
        suite.ok("⛔ from outside the code root a relative --tree-dir is cut under the root, and "
                 "the line names it whole",
                 code == 0 and len(world.left("7")) == 3 and f"tree at {world.tree('7')}." in said,
                 said)
        suite.ok("⛔ and its holder is the session that took it", held_by("7") == a, said)
        answer = holder.guard_answer({
            "session_id": b, "cwd": str(Path.cwd()), "tool_name": "Edit",
            "tool_input": {"file_path": str(world.tree("7") / "README.md")},
        })
        suite.ok("⛔ another session's edit in that tree is refused", _denies(answer), repr(answer))
        try:
            holder.require(world.one, "7", "the ledger", b)
            refused = ""
        except holder.HolderError as stopped:
            refused = str(stopped)
        suite.ok("⛔ and so is its write to the item's stores", holder.short(a) in refused, refused)
        code, said = world.run(a, "in-flight")
        suite.ok("⛔ the taking session reads as holding the item",
                 code == 1 and "holds item 7" in said, said)
        code, said = derived(a, "8")
        suite.ok("⛔ and its second start is declined with nothing left",
                 code == 1 and world.left("8") == [], said)
        code, said = world.run(c, "take", "--repo-root", world.one, "--branch", "feature/9-x",
                               "--tree", str(Path("trees") / "9-x"))
        suite.ok("⛔ a relative --tree is recorded the same way",
                 code == 0 and held_by("9") == c and f"tree at {world.tree('9')}." in said, said)
        code, said = derived("", "11")
        suite.ok("⛔ a session with no readable identity still takes the claim, and is told no "
                 "holder is recorded",
                 code == 0 and "none recorded" in said and holder.SESSION_ENV in said
                 and f"tree at {world.tree('11')}." in said, said)

    before = os.getcwd()
    os.chdir(world.one)
    try:
        code, said = derived(d, "10")
    finally:
        os.chdir(before)
    suite.ok("a claim taken from the code root is recorded, its line in the same form",
             code == 0 and held_by("10") == d and f"tree at {world.tree('10')}." in said, said)


def _denies(answer: Mapping[str, object]) -> bool:
    return '"permissionDecision": "deny"' in json.dumps(answer)


def _hold_unrecorded_holder(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415

    world = _Starts(tmp)
    a = "session-u-937"
    recorder = holder.record

    def unwritable(_tree: str | Path, _asker: str) -> Path | None:
        raise PermissionError("the record's directory is read-only")

    def unreadable(_tree: str | Path, _asker: str) -> Path | None:
        return None

    def with_record(
        answer: Callable[[str | Path, str], Path | None], item: str
    ) -> tuple[int, str]:
        setattr(holder, "record", answer)
        try:
            return world.take(a, item)
        finally:
            setattr(holder, "record", recorder)

    code, said = with_record(unwritable, "7")
    suite.ok("⛔ a holder that could not be written refuses the claim, naming the cause",
             code == 1 and said.startswith("refused") and "could not be written" in said
             and "read-only" in said and "claimed `" not in said, said)
    suite.ok("⛔ with the ref, the tree and the branch given back, and nothing written on the item",
             world.left("7") == [] and "is given back" in said
             and ASSIGNEE_LINE not in said and STATUS_LINE not in said,
             f"{world.left('7')} {said}")
    code, said = with_record(unreadable, "7")
    suite.ok("⛔ a tree that is there is not called missing, nor said to be no linked tree",
             code == 1 and "metadata directory for it could not be read" in said
             and "nothing is at" not in said and "not a linked tree" not in said, said)
    code, said = world.take(a, "7")
    suite.ok("⛔ and once the cause is gone the same session takes the same item",
             code == 0 and len(world.left("7")) == 3, said)

    a = "session-v-937"
    git(world.origin, "config", "receive.denyDeletes", "true")
    code, said = with_record(unwritable, "8")
    suite.ok("⛔ a ref the host keeps is named as still there, never said to be given back",
             code == 1 and "still there: the ref `feature/8-x` on origin" in said
             and "is given back" not in said and world.left("8") == ["ref"],
             f"{world.left('8')} {said}")
    git(world.origin, "config", "receive.denyDeletes", "false")
    told = re.search(r"clear it with `git -C (\S+) (push origin --delete \S+)`", said)
    if told:
        clone: str = told.group(1)
        clear: str = told.group(2)
        git(clone, *clear.split(), check=False)
    suite.ok("⛔ and the command the refusal names clears it", world.left("8") == [], said)

    def gone_first(_tree: str | Path, _asker: str) -> Path | None:
        git(world.origin, "update-ref", "-d", f"{REFS_PREFIX}feature/9-x")
        raise PermissionError("the record's directory is read-only")

    code, said = with_record(gone_first, "9")
    suite.ok("⛔ a ref already gone when the delete ran is read back, and not said to be there",
             code == 1 and "still there" not in said and "is given back" in said, said)

    lock = Path(world.one) / ".git" / "config.lock"

    def locked() -> None:
        lock.write_text("")

    try:
        take(world.one, "feature/10-x", str(world.tree("10")), item="10", session=a,
             grouping_run="v1", _after_publish=locked)
        said = ""
    except ClaimError as stopped:
        said = str(stopped)
    finally:
        lock.unlink(missing_ok=True)
    suite.ok("⛔ a record beside the branch that could not be written gives the claim back too",
             "the claim could not be recorded" in said and world.left("10") == [],
             f"{world.left('10')} {said}")


def _hold_failed_cut(suite: Suite, tmp: str) -> None:
    world = _Starts(tmp)
    hook = Path(world.one) / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 3\n")
    hook.chmod(0o755)
    code, said = world.take("session-w-937", "7")
    suite.ok("⛔ a cut failed by a checkout hook gives back the tree it had made, with the ref and "
             "the branch", code == 1 and "no tree could be cut" in said and world.left("7") == [],
             f"{world.left('7')} {said}")
    hook.unlink()

    git(world.one, "remote", "remove", "origin")
    tree = world.tree("8")
    real_git = git
    won: list[bool] = []

    def beaten(
        root: str | Path, *args: str, check: bool = True, timeout: float | None = None
    ) -> subprocess.CompletedProcess[str]:
        if not won and args[:2] == ("branch", "feature/8-x"):
            won.append(True)
            take(world.one, "feature/8-x", str(tree), session="session-x-937")
            (tree / "work.txt").write_text("not committed\n")
        return real_git(root, *args, check=check, timeout=timeout)

    this_module = sys.modules[__name__]
    setattr(this_module, "git", beaten)
    try:
        take(world.one, "feature/8-x", str(tree), session="session-y-937")
        said = ""
    except ClaimError as stopped:
        said = str(stopped)
    finally:
        setattr(this_module, "git", real_git)
    suite.ok("⛔ a start beaten to the branch leaves the winner's tree, its work and its branch",
             won == [True] and "no tree could be cut" in said
             and (tree / "work.txt").exists() and _local_branch(world.one, "feature/8-x"), said)


def _hold_handed_over(suite: Suite, tmp: str) -> None:
    """A claim given up keeps its ref, branch and tree, and no longer stops its session's start."""
    import holder  # noqa: PLC0415 -- the suite's

    world = _Starts(tmp)
    a, b = "session-a-907", "session-b-907"
    world.take(a, "7")
    world.work("7")

    def tips() -> list[str]:
        ref = f"{REFS_PREFIX}feature/7-x"
        return [git(where, "rev-parse", ref).stdout.strip() for where in (world.origin, world.one)]

    before = tips()
    holder.hand_over(world.one, "7", a)
    suite.ok("⛔ a claim handed over leaves the ref, the branch and the tree, at the same commits",
             world.left("7") == ["ref", "branch", "tree"] and tips() == before,
             repr(world.left("7")))
    code, said = world.run(a, "in-flight")
    suite.ok("and is in flight no longer for the session that gave it up", code == 0, said)
    code, said = world.take(a, "8")
    suite.ok("⛔ which takes another item", code == 0 and len(world.left("8")) == 3, said)
    taken = holder.verdict_for_tree(world.tree("7"), b)
    kinds = [holder.verdict_for_tree(world.tree("8"), one, take_over=False).kind for one in (a, b)]
    suite.ok("⛔ while the next session takes the first over, the second staying where it is",
             taken.kind == holder.TAKEN_OVER and kinds == [holder.HOLDS, holder.OTHER],
             repr((taken, kinds)))


def _hold_ended_items(suite: Suite, tmp: str) -> None:
    this_module = sys.modules[__name__]
    world = _Starts(tmp)
    a = "session-a-895"

    def released(item: str) -> tuple[int, str]:
        return world.run(a, "release", "--repo-root", world.one, "--branch", f"feature/{item}-x",
                         "--tree", str(world.tree(item)), "--tree-dir", str(world.trees))

    world.take(a, "20")
    gone = released("20")
    code, said = world.take(a, "7")
    suite.ok("⛔ once an item is released the session starts the next",
             gone[0] == 0 and code == 0, gone[1] + said)

    world.work("7")
    code, said = world.take(a, "8")
    suite.ok("an item with work of its own, not landed, still stops the next",
             code == 1 and world.left("8") == [], said)
    suite.ok("⛔ and where no host says whether it merged, the refusal says that went unread",
             "unread: no code host answered" in said, said)
    world.squash("7", moved_on=False)
    code, said = world.take(a, "8")
    suite.ok("⛔ an item squash-merged with its tree still standing does not",
             code == 0 and world.tree("7").is_dir(), said)
    code, said = world.take(a, "7")
    suite.ok("⛔ naming a landed item whose tree stands, beside one in flight, is declined for the "
             "one in flight", code == 1 and "holds item 8" in said, said)
    # With no host, a landing is read by content alone and is lost once the base moves on, so the
    # landed item is released before it does.
    released("7")

    world.work("8")
    world.squash("8", moved_on=True)
    code, said = world.take(a, "9")
    suite.ok("with the base moved on and no host to ask, the landing is unread and the item held "
             "(so the merged commit is what answers next)", code == 1 and "unread:" in said, said)
    asked: list[tuple[str, str]] = []
    reading = merged_with_commit

    def merged(root: str | Path, branch: str, _seconds: float, _remote: str = "origin",
               revision: str = "HEAD") -> tuple[bool | None, str]:
        asked.append((branch, git(root, "rev-parse", revision).stdout.strip()))
        return True, ""

    setattr(this_module, "merged_with_commit", merged)
    try:
        code, said = world.take(a, "9")
    finally:
        setattr(this_module, "merged_with_commit", reading)
    tip = git(world.tree("8"), "rev-parse", "HEAD").stdout.strip()
    suite.ok("⛔ a merged pull request carrying the tree's commit ends it",
             code == 0 and asked == [("feature/8-x", tip)], f"{asked} {said}")

    world.work("9")
    world.squash("9", moved_on=True)
    git(world.two, "push", "--quiet", "origin", "--delete", "feature/9-x")
    # Item 8's ref stands and its landing is unread here, so it is released before the next.
    world.run(a, "release", "--repo-root", world.one, "--branch", "feature/8-x", "--tree",
              str(world.tree("8")), "--tree-dir", str(world.trees), "--force")
    code, said = world.take(a, "10")
    suite.ok("⛔ an item whose ref the host deleted on the merge does not stop the next",
             code == 0 and world.tree("9").is_dir(), said)
    released("10")
    # The clone's base brought to the host's, so the next tree differs from it in its work alone.
    git(world.one, "fetch", "--quiet", "origin")
    git(world.one, "merge", "--quiet", "--ff-only", "origin/main")
    world.take(a, "11")
    world.work("11")
    world.squash("11", moved_on=False)
    code, said = world.take(a, "11")
    suite.ok("⛔ the session's own landed claim, its ref standing, is said to be its own and to "
             "need a release", code == 1 and "this session's own" in said and "Release it" in said
             and "taken by another session" not in said, said)
    git(world.two, "push", "--quiet", "origin", "HEAD:refs/heads/feature/11-y")
    code, said = world.run(a, "take", "--repo-root", world.one, "--branch-prefix", "feature",
                           "--item", "11", "--title", "y", "--tree-dir", str(world.trees))
    suite.ok("⛔ but another clone's claim on that item, under another name, is never called its own",
             code == 1 and "this session's own" not in said, said)
    git(world.two, "push", "--quiet", "--force", "origin", "HEAD:refs/heads/feature/11-x")
    suite.ok("⛔ nor is the same name published again from the base",
             not _own_standing_claim(world.one, "origin", "feature/11-x", a))
    git(world.two, "push", "--quiet", "origin", "--delete", "feature/11-y")
    world.work_again("11")

    record_base(world.one, "feature/11-x", "release/gone")

    def unmerged(*_args: object, **_named: object) -> tuple[bool | None, str]:
        return False, ""

    setattr(this_module, "merged_with_commit", unmerged)
    try:
        code, said = world.run(a, "in-flight")
    finally:
        setattr(this_module, "merged_with_commit", reading)
    suite.ok("⛔ a base that could not be read is said, though the host answers that nothing merged",
             code == 1 and "unread: the base it was cut from, `release/gone`" in said, said)

    git(world.one, "remote", "set-url", "origin", str(Path(tmp) / "nowhere.git"))
    code, said = world.run(a, "in-flight")
    suite.ok("⛔ with the remote unreadable a held item stays held, and the refusal says so",
             code == 1 and "whether its work landed could not be read" in said, said)


def _hold_grouping_run(suite: Suite, tmp: str) -> None:
    alone = Path(tmp) / "alone"
    alone.mkdir()
    single = _Starts(str(alone))
    code, said = single.take("session-a-895", "7", "--grouping-run", "4")
    suite.ok("⛔ a grouping's run is refused where the project runs no set, nothing left behind",
             code == 1 and "no set is run here" in said and single.left("7") == [], said)

    world = _Starts(tmp, runs_sets=True)
    a, c = "session-a-895", "session-c-895"
    taken = [world.take(a, item, "--grouping-run", "4") for item in ("7", "8", "9")]
    suite.ok("⛔ a grouping's run claims every item of its batch in one session",
             [one[0] for one in taken] == [0, 0, 0]
             and all(len(world.left(item)) == 3 for item in ("7", "8", "9")), repr(taken))
    suite.ok("and each claim carries the run's mark",
             [recorded_run(world.one, f"feature/{item}-x") for item in ("7", "8", "9")]
             == ["4"] * 3)
    suite.ok("the run's own start asks before it chooses, and is let through",
             world.run(a, "in-flight", "--grouping-run", "4")[0] == 0)
    code, said = world.take(a, "10")
    suite.ok("⛔ an item outside the run is declined", code == 1 and world.left("10") == [], said)
    code, said = world.take(a, "10", "--grouping-run", "5")
    suite.ok("⛔ and so is another run's", code == 1 and world.left("10") == [], said)

    world.take(c, "30")
    code, said = world.take(c, "31", "--grouping-run", "4")
    suite.ok("⛔ a run beside an unrelated unfinished item is declined, naming that item",
             code == 1 and "holds item 30" in said and world.left("31") == [], said)
    world.run(c, "release", "--repo-root", world.one, "--branch", "feature/30-x", "--tree",
              str(world.tree("30")), "--tree-dir", str(world.trees))
    world.run(a, "release", "--repo-root", world.one, "--branch", "feature/9-x", "--tree",
              str(world.tree("9")), "--tree-dir", str(world.trees))
    suite.ok("the mark is gone with its branch", recorded_run(world.one, "feature/9-x") is None)


def _hold_unread_flight(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415 -- the suite's

    world = _Starts(tmp)
    a, b = "session-a-895", "session-b-895"
    code, said = world.take("", "7")
    suite.ok("⛔ with no readable identity the start goes on and says what it holds is unread",
             code == 0 and f"{FLIGHT_LINE} unread" in said and f"{FLIGHT_LINE} none" not in said
             and holder.SESSION_ENV in said, said)
    code, said = world.run("", "in-flight")
    suite.ok("⛔ and the reading asked alone exits 3, never as nothing in flight",
             code == 3 and f"{FLIGHT_LINE} none" not in said, said)

    world.take(a, "8")
    record = holder.record_path(world.tree("8"))
    if record is None:
        suite.ok("the fixture's holder record is where it is read", False)
        return
    record.write_text("{", encoding="utf-8")
    code, said = world.take(a, "9")
    suite.ok("⛔ a damaged record of this session's own item declines, saying it was not read",
             code == 1 and "holds item 8" in said and "could not be read" in said
             and world.left("9") == [], said)
    code, said = world.run(b, "in-flight")
    suite.ok("⛔ for a session it may not belong to, it is unread and names the tree",
             code == 3 and "8-x" in said and f"{FLIGHT_LINE} none" not in said, said)
    code, said = world.take(b, "9")
    suite.ok("⛔ and that session's start goes on, saying so",
             code == 0 and f"{FLIGHT_LINE} unread" in said and "8-x" in said, said)

    plain = Path(tmp) / "plain"
    plain.mkdir()
    suite.ok("a root no repository is at is left out, with nothing said",
             claim_roots(plain, world.one)[1] == "")
    head = Path(world.two) / ".git" / "HEAD"
    head.write_text("garbage\n")
    roots, unread = claim_roots(world.two, world.one)
    suite.ok("⛔ a root git refuses to read is unread, so none is never said beside it",
             world.two in unread
             and in_flight_answer(roots, session="session-z-895", unread=unread).kind
             == HELD_UNREAD, f"{roots} {unread}")


def _hold_in_flight_text(suite: Suite) -> None:
    """The starting role asks before it chooses, and the surface states the rule it cites."""
    plugin = Path(__file__).resolve().parent.parent
    start = plugin / "skills" / "start"

    def asks_first(text: str) -> bool:
        opening, found, _ = text.partition("\n## 2.")
        return bool(found) and "claim.py\" in-flight" in opening

    def stops(text: str) -> bool:
        return "try no other candidate" in " ".join(text.split())

    body = (start / "SKILL.md").read_text(encoding="utf-8")
    suite.ok("a role text asking only after it chose an item is caught",
             not asks_first("# x\n## 2. Which item\npython3 \"claim.py\" in-flight\n"))
    suite.ok("⛔ the starting role asks what is in flight before it chooses an item",
             asks_first(body))
    refused = (start / "references" / "claim-refused.md").read_text(encoding="utf-8")
    flight = (start / "references" / "in-flight.md").read_text(encoding="utf-8")
    suite.ok("a reference naming no such stop is caught", not stops("take the next candidate"))
    suite.ok("⛔ and neither of its references lets the next candidate be tried",
             stops(flight) and stops(refused))
    surface = (plugin / "config" / "schema" / "13-s10-branch-model.md").read_text(encoding="utf-8")
    suite.ok("the surface carries the section every refusal cites",
             f"### {FLIGHT_CITATION.split('→ ')[1]}, and the start it stops" in surface)


def _hold_concurrent_takes(suite: Suite) -> None:
    """Issue 772: two takes racing on one item under two names leave exactly one claim standing."""
    print("\ntwo takes racing on one item under two names:")
    pages, balance = "feature/70-a-version-pages", "feature/70-a-version-balance"

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        raced = _race(one, two, tmp, (pages, balance))
        standing = [b for b, _ in refs_for_item(one, "origin", "70")]
        suite.ok("both post-checks reading both refs leave exactly one ref standing",
                 len(standing) == 1, f"{standing} / {raced}")
        suite.ok("and it is the winner both sides compute, the first name",
                 standing == [balance], f"{standing}")
        suite.ok("its session cut its tree, and the loser cut none",
                 (Path(tmp) / "race1").is_dir() and not (Path(tmp) / "race0").exists())
        suite.ok("the loser's refusal names the winner's ref",
                 raced[0].startswith("refused") and balance in raced[0], raced[0])

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        # Plant: the winner rule away and no re-take, which is the post-check the item measured.
        raced = _race(one, two, tmp, (pages, balance), winner_rule=False, retakes=0)
        suite.ok(
            "without the winner rule both give their refs back and the item is left unclaimed "
            "(so the rule is what holds it)",
            refs_for_item(one, "origin", "70") == [] and all(s.startswith("refused") for s in raced),
            f"{raced}",
        )

    # The interleaved order: the earlier session takes the item whole while the later one is
    # reading the tracker, after its first read. The later one's last look sees it.
    early, late = "feature/70-z-earlier", "feature/70-b-later"
    for last_look in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)

            def first(_landed: bool, one: str = one, tmp: str = tmp) -> None:
                take(one, early, str(Path(tmp) / "early"))

            said = ""
            try:
                said = take(two, late, str(Path(tmp) / "late"), before_publish=first,
                            _last_look=last_look)
            except ClaimError as exc:
                said = str(exc)
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if last_look:
                suite.ok("a sibling that took the item while this start read the tracker is seen "
                         "by the last look, and only its ref stands",
                         standing == [early] and early in said, f"{standing} / {said}")
            else:
                suite.ok("without the last look both refs stand (so the look is what holds it)",
                         len(standing) == 2, f"{standing}")

    # The settle: this session's post-check saw only its own ref, and a sibling whose last look
    # came before this push pushes while it waits. Read again, both see both and one yields.
    sibling_name = "feature/70-a-sibling"
    for settle in (1.0, 0.0):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            sibling: list[str] = []

            def sibling_pushes(
                two: str = two, tmp: str = tmp, sibling: list[str] = sibling
            ) -> None:
                try:
                    sibling.append(take(two, sibling_name, str(Path(tmp) / "sibling"),
                                        _item_precheck=False))
                except ClaimError as exc:
                    sibling.append(str(exc))

            def waits(_seconds: float, push: Callable[[], None] = sibling_pushes) -> None:
                push()

            said = ""
            try:
                said = take(one, early, str(Path(tmp) / "early"), _settle=settle, _wait=waits)
            except ClaimError as exc:
                said = str(exc)
            if not settle:
                sibling_pushes()
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if settle:
                suite.ok("a sibling pushing while this start settles leaves exactly one ref",
                         len(standing) == 1, f"{standing} / {said} / {sibling}")
            else:
                suite.ok("without the settle the same sibling leaves two (so the settle is what "
                         "holds it)", len(standing) == 2, f"{standing}")

    # A winner that is gone by the time the loser reads again: the loser takes the item again
    # rather than reporting it taken. Plant: the winner's ref deleted once the loser has given its
    # own back, and the re-take removed.
    first_name, second_name = "feature/70-a-first", "feature/70-b-second"
    for retakes in (RETAKE_ATTEMPTS, 0):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            take(one, first_name, str(Path(tmp) / "first"), _item_postcheck=False)

            def vanishes(one: str = one) -> None:
                git(one, "push", "--quiet", "origin", "--delete", first_name, check=False)

            said = ""
            try:
                said = take(two, second_name, str(Path(tmp) / "second"), _item_precheck=False,
                            _after_give_back=vanishes, _retakes=retakes)
            except ClaimError as exc:
                said = str(exc)
            standing = [b for b, _ in refs_for_item(two, "origin", "70")]
            if retakes:
                suite.ok("a loser whose winner vanished takes the item again and holds it",
                         said.startswith("claimed") and standing == [second_name],
                         f"{standing} / {said}")
            else:
                suite.ok(
                    "without the re-take it refuses, the item is left unclaimed (so the re-take "
                    "is what holds it), and the refusal says no ref claims it rather than naming "
                    "the gone one as the holder",
                    said.startswith("refused") and standing == [] and "claimed by no ref" in said
                    and f"claimed under `{first_name}`" not in said,
                    f"{standing} / {said}",
                )

    # Three racers: a session that beats the one sibling it saw still waits the settle, so a third
    # whose push follows is seen too. Each take's wait pushes the next racer; the innermost reads
    # all three. Plant: the middle racer takes no settle, and two refs stand.
    third, middle, outer = "feature/70-a-third", "feature/70-c-middle", "feature/70-d-outer"
    for middle_settles in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            told: list[str] = []

            def third_pushes(_s: float, two: str = two, tmp: str = tmp,
                             told: list[str] = told) -> None:
                try:
                    told.append(take(two, third, str(Path(tmp) / "third"),
                                     _item_precheck=False, _settle=1.0, _wait=lambda _x: None))
                except ClaimError as exc:
                    told.append(str(exc))

            def middle_pushes(_s: float, two: str = two, tmp: str = tmp, told: list[str] = told,
                              settles: bool = middle_settles,
                              push: Callable[[float], None] = third_pushes) -> None:
                try:
                    told.append(take(two, middle, str(Path(tmp) / "middle"),
                                     _item_precheck=False, _settle=1.0 if settles else 0.0,
                                     _wait=push))
                except ClaimError as exc:
                    told.append(str(exc))
                if not settles:
                    push(0.0)

            try:
                told.append(take(one, outer, str(Path(tmp) / "outer"), _settle=1.0,
                                 _wait=middle_pushes))
            except ClaimError as exc:
                told.append(str(exc))
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if middle_settles:
                suite.ok("three racers that each wait the settle leave exactly one ref, the first "
                         "by name", standing == [third], f"{standing} / {told}")
            else:
                suite.ok("with the middle racer cutting at once two refs stand (so the wait before "
                         "every read is what holds it)", len(standing) == 2, f"{standing}")

    # A give-back the host refuses: the loser says both refs stand rather than that it gave its
    # own back.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        take(one, first_name, str(Path(tmp) / "first"), _item_postcheck=False)
        hook = Path(origin) / "hooks" / "pre-receive"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(
            "#!/bin/sh\nwhile read old new ref; do\n"
            "  [ \"$new\" = 0000000000000000000000000000000000000000 ] && exit 1\n"
            "done\nexit 0\n"
        )
        hook.chmod(0o755)
        said = ""
        try:
            said = take(two, second_name, str(Path(tmp) / "second"), _item_precheck=False)
        except ClaimError as exc:
            said = str(exc)
        standing = [b for b, _ in refs_for_item(two, "origin", "70")]
        suite.ok(
            "a give-back the host refuses is reported as both refs standing, never as given back",
            len(standing) == 2 and "could not give" in said and "given back." not in said,
            f"{standing} / {said}",
        )

    # No remote: the claim is the local branch, which exists only once its tree is cut, so a
    # contending branch is a finished claim and the name order keeps no second one beside it.
    with tempfile.TemporaryDirectory() as tmp:
        solo = Path(tmp) / "solo"
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", str(solo)], check=True)
        subprocess.run(["git", "-C", str(solo), "-c", "user.name=solo", "-c", "user.email=solo",
                        "commit", "--quiet", "--allow-empty", "-m", "start"], check=True)
        cut_first = "feature/70-b-cut-first"

        def sibling_cuts(solo: Path = solo, tmp: str = tmp) -> None:
            take(str(solo), cut_first, str(Path(tmp) / "b"))

        said = ""
        try:
            said = take(str(solo), "feature/70-a-later", str(Path(tmp) / "a"),
                        _after_publish=sibling_cuts)
        except ClaimError as exc:
            said = str(exc)
        branches = git(solo, "for-each-ref", "--format=%(refname:short)",
                       "refs/heads/feature/").stdout.split()
        suite.ok("with no remote a sibling's finished claim refuses the take whatever the names "
                 "say, and one branch stands",
                 branches == [cut_first] and said.startswith("refused"), f"{branches} / {said}")

    suite.ok("the winner is the first ref by name, whatever order it is handed in",
             claim_winner(["feature/70-b", "feature/70-a"]) == "feature/70-a")

    print("\nthe slug where the item is not written in the repository's language:")
    this_module = sys.modules[__name__]
    with tempfile.TemporaryDirectory() as tmp:
        alike = Path(tmp) / "alike"
        _status_project(alike, "github-issues.yaml")
        apart = Path(tmp) / "apart"
        _status_project(apart, "github-issues.yaml")
        stated = apart / ".claude" / "mjolnir.yaml"
        text = stated.read_text()
        if "  work_item: en\n  repo: en\n" not in text:
            raise ClaimError("the fixture's example no longer states both languages as `en`")
        stated.write_text(text.replace("  work_item: en\n", "  work_item: ru\n", 1))
        title = "Баланс на странице версии"
        suite.ok("items in the repository's language keep the title for the slug",
                 slug_title(title, alike) == (title, None))

        def cli(argv: list[str]) -> tuple[int, str, str]:
            kept = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"read_item": _free_item}))
            out, err = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main(argv)
            finally:
                setattr(this_module, "_load_tracker_port", kept)
            return code, out.getvalue(), err.getvalue()

        named = cli(["name", "--branch-prefix", "feature", "--item", "70", "--title", title,
                     "--skills-root", str(apart)])
        suite.ok(
            "`name` on items in another language gives the number alone, so two sessions "
            "translating the title two ways derive one ref, and says the title was dropped",
            named[0] == 0 and named[1] == "feature/70\n" and SLUG_LINE in named[2],
            repr(named),
        )
        kept_name = cli(["name", "--branch-prefix", "feature", "--item", "70", "--title", title,
                         "--skills-root", str(alike)])
        suite.ok("while in the repository's language the title is slugged as before",
                 kept_name[0] == 0 and kept_name[1] != "feature/70\n" and not kept_name[2],
                 repr(kept_name))
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        waited: list[float] = []
        slept = _sleep
        setattr(this_module, "_sleep", waited.append)
        try:
            took = cli(["take", "--repo-root", one, "--branch-prefix", "feature", "--item", "70",
                        "--title", title, "--tree-dir", str(Path(tmp) / "trees"),
                        "--skills-root", str(apart)])
        finally:
            setattr(this_module, "_sleep", slept)
        suite.ok("the command's take waits the shipped settle once before its post-check reads",
                 waited == [SETTLE_SECONDS] and SETTLE_SECONDS > 0, repr(waited))
        suite.ok(
            "`take` claims under the number alone, cuts the tree at the number, and prints the "
            "`slug:` line naming both languages",
            took[0] == 0 and "claimed `feature/70`" in took[1]
            and (Path(tmp) / "trees" / "70").is_dir()
            and f"{SLUG_LINE} none" in took[1] and "'ru'" in took[1],
            repr(took),
        )


def _status_project(root: Path, example: str, reversal: str | None = None) -> str:
    """A project at `root` stating a shipped example, one reverse edge appended where one is given."""
    text = (
        Path(__file__).resolve().parent.parent / "config" / "examples" / example
    ).read_text()
    if reversal is not None:
        ruled = "reversals:\n"
        if text.count(ruled) != 1:
            raise ClaimError(f"the fixture's example {example} no longer rules a reverse edge")
        text = text.replace(ruled, ruled + f"  - {reversal}\n", 1)
    # The example's tree commands are placeholders no shell can run; a release through the
    # command runs them, so each is answered by one that succeeds and prints nothing.
    text = re.sub(
        r'^(  (?:resource_up|resource_left|resource_remove|teardown): )"<[^"\n]*>"$',
        r'\1"true"', text, flags=re.MULTILINE,
    )
    stated = root / ".claude" / "mjolnir.yaml"
    stated.parent.mkdir(parents=True, exist_ok=True)
    stated.write_text(text)
    return str(root)


def _hold_person_route(suite: Suite) -> None:
    """§ 7's route to the person, read off the item, and the brief the starting role ends on."""
    print("\nan item routed to the person:")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        _status_project(root, "github-issues.yaml")
        stated = root / ".claude" / "mjolnir.yaml"
        stated.write_text(stated.read_text().replace(
            "carrier_routes: []",
            'carrier_routes:\n  - label: "by-hand"\n    kind: person', 1,
        ))

        def words(*held: str) -> WordsReader:
            return lambda _item: list(held)

        def unread(_item: str) -> list[str]:
            raise ClaimError("the tracker could not be reached")

        mine = route_of("5", skills_root=root, read=words("by-hand", "other"))
        suite.ok("an item carrying the person's label is the person's",
                 mine.person is True and "the person's" in mine.line(), mine.line())
        theirs = route_of("5", skills_root=root, read=words("other"))
        suite.ok("an item carrying no routed label is not",
                 theirs.person is False, theirs.line())
        # ⛔ Unread is neither answer: a reader that read it as *not the person's* would put the
        # claim to a person as an orphan, and one that read it as *the person's* would hand
        # nothing back on a goal that is a session's.
        lost = route_of("5", skills_root=root, read=unread)
        suite.ok("⛔ a route that went unread is neither, and says why",
                 lost.person is None and "could not be reached" in lost.line(), lost.line())

        def slow(_item: str) -> list[str]:
            time.sleep(5)
            return ["by-hand"]

        late = route_of("5", skills_root=root, read=slow, timeout=0.2)
        suite.ok("⛔ a tracker slower than the bound is unread, never waited out",
                 late.person is None and "did not answer" in late.line(), late.line())
        nameless = route_of(None, skills_root=root, read=words("by-hand"))
        suite.ok("⛔ a branch naming no item readably is unread where a person route is stated",
                 nameless.person is None, nameless.line())

        # ⛔ A project stating no route to the person reads nothing off the tracker at all.
        plain = Path(tmp) / "plain"
        _status_project(plain, "github-issues.yaml")
        asked: list[str] = []

        def counted(item: str) -> list[str]:
            asked.append(item)
            return ["by-hand"]

        ordinary = route_of("5", skills_root=plain, read=counted)
        suite.ok("⛔ a project stating no route to the person is answered with no tracker read",
                 ordinary.person is False and not asked, f"{ordinary.line()} asked={asked}")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "5-x")
        take(one, "feature/5-x", tree)
        project = Path(tmp) / "project"
        _status_project(project, "github-issues.yaml")
        said = brief(one, "5", "feature/5-x", tree, skills_root=project)
        suite.ok("the brief carries every line § 7 names, the tree and the branch",
                 not brief_misses(said, tree, "feature/5-x"), said)
        # ⛔ The planted violation: a brief with the tree's path taken out reddens the check.
        planted = said.replace(f"`{tree}`", "`the tree`")
        suite.ok("⛔ a brief missing the tree's path is refused by name",
                 "the tree's path" in brief_misses(planted, tree, "feature/5-x"),
                 str(brief_misses(planted, tree, "feature/5-x")))
        suite.ok("the brief names the first push with its remote branch",
                 "push --set-upstream origin feature/5-x" in said, said)
        # ⛔ The reply the starting role composes is held by the same command: one quoting the
        # brief holds, and one that dropped the tree's path is refused by name.
        reply = Path(tmp) / "reply.md"
        reply.write_text(f"Item 5 was claimed.\n\n{said}\n")
        with contextlib.redirect_stdout(io.StringIO()):
            whole = main(["brief", "--repo-root", one, "--item", "5", "--branch", "feature/5-x",
                          "--tree", tree, "--reply", str(reply)])
        reply.write_text(f"Item 5 was claimed.\n\n{planted}\n")
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            cut = main(["brief", "--repo-root", one, "--item", "5", "--branch", "feature/5-x",
                        "--tree", tree, "--reply", str(reply)])
        suite.ok("⛔ a reply missing the tree's path is refused, and one quoting the brief holds",
                 whole == 0 and cut == 1 and "the tree's path" in printed.getvalue(),
                 printed.getvalue())

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        relative = str(Path("trees") / "5-x")
        take(one, "feature/5-x", relative)
        whole_path = str((Path(one) / relative).resolve())
        project = Path(tmp) / "project"
        _status_project(project, "github-issues.yaml")

        def outside(tree: str, *extra: str) -> tuple[int, str]:
            with _standing_outside(tmp), contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(["brief", "--repo-root", one, "--item", "5", "--branch",
                             "feature/5-x", "--tree", tree, "--skills-root", str(project), *extra])
            return int(str(code)), out.getvalue()

        wanted = "none, which is wanted"
        code, said = outside(relative)
        suite.ok("a brief from outside the code root says none where no upstream is set, and names "
                 "the tree whole",
                 code == 0 and wanted in said and f"tree: `{whole_path}`" in said, said)
        reply = Path(tmp) / "reply.md"
        reply.write_text(said)
        code, held = outside(relative, "--reply", str(reply))
        suite.ok("and a reply quoting it holds by the same relative path", code == 0, held)
        git(whole_path, "branch", "--set-upstream-to=origin/main")
        code, said = outside(relative)
        suite.ok("⛔ an upstream that is the base is warned of from outside the code root",
                 code == 0 and wanted not in said
                 and f"clear it with `git -C {whole_path} branch --unset-upstream`" in said, said)
        git(whole_path, "config", "branch.feature/5-x.merge", "refs/heads/never-fetched")
        _, said = outside(relative)
        suite.ok("⛔ an upstream git cannot resolve is unread, naming it, and never none",
                 "upstream: unread: `refs/heads/never-fetched`" in said and wanted not in said,
                 said)
        _, said = outside(str(Path("trees") / "6-x"))
        suite.ok("⛔ a tree that is not there leaves the upstream unread, and never none",
                 "upstream: unread:" in said and wanted not in said, said)


def _hold_identifier(suite: Suite) -> None:
    """One item, one name: every command derives from what the tracker's `item_number` answers."""
    import config  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = sys.modules[__name__]
    # A tracker whose identifier is a key, as § 3 states one may be: the number alone is
    # qualified, the key is kept, and anything else is refused. ⛔ Composed, never a literal key.
    project = "PRJ"

    def numbers(item: object) -> str:
        text = str(item).strip()
        if text.isdecimal() and not text.startswith("0"):
            return f"{project}-{text}"
        if re.fullmatch(rf"{project}-[1-9]\d*", text):
            return text
        raise config.ConfigError("tracker.operations.item_number", f"was handed {item!r}")

    def reads(number: str) -> dict[str, object]:
        # The example's first status, so the tracker reading holds nothing and the ref decides.
        return {"number": number, "status": "Todo", "assignees": []}

    keyed: dict[str, object] = {"item_number": numbers, "read_item": reads}
    unnumbered: dict[str, object] = {"read_item": reads}

    def ran(tracker: dict[str, object], argv: list[str]) -> tuple[int, str, str]:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(argv)
        finally:
            setattr(this_module, "_load_tracker_port", kept)
        return code, out.getvalue(), err.getvalue()

    with tempfile.TemporaryDirectory() as world:
        class _Stack:
            name = world

        _origin, one, two = _bare_world(_Stack())
        _status_project(Path(one), "github-projects.yaml")
        _status_project(Path(two), "github-projects.yaml")

        def named(tracker: dict[str, object], item: str) -> tuple[int, str, str]:
            return ran(tracker, ["name", "--branch-prefix", "feature", "--item", item,
                                 "--title", "x", "--skills-root", one])

        bare, keyed_name = named(keyed, "7"), named(keyed, f"{project}-7")
        suite.ok("⛔ a number and its key name one branch, the tracker's own identifier",
                 bare[0] == 0 and bare[1] == keyed_name[1] == f"feature/{project}-7-x\n",
                 repr((bare, keyed_name)))
        refused = named(keyed, "07")
        suite.ok("⛔ an item the tracker does not read is refused, naming what it said",
                 refused[0] == 1 and "does not read '07' as an item" in refused[2]
                 and not refused[1], repr(refused))
        plain = named(unnumbered, "7")
        suite.ok("and a tracker with no `item_number` leaves the item as given",
                 plain[0] == 0 and plain[1] == "feature/7-x\n", repr(plain))

        take = ["take", "--branch-prefix", "feature", "--title", "x"]
        first = ran(keyed, [*take, "--item", "7", "--repo-root", one,
                            "--tree-dir", str(Path(world) / "trees-one"), "--skills-root", one])
        second = ran(keyed, [*take, "--item", f"{project}-7", "--repo-root", two,
                             "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("⛔ a claim taken by number refuses a second taken by key, the race this closes",
                 first[0] == 0 and f"claimed `feature/{project}-7-x`" in first[1]
                 and second[0] == 1, repr((first, second)))
        asked = ran(keyed, ["status", "--repo-root", two, "--item", "7",
                            "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("and `status` asked by number reads that claim as taken",
                 asked[0] == 0 and f"feature/{project}-7-x" in asked[1]
                 and "free" not in asked[1].split("\n", 1)[0], repr(asked))

        # ⛔ A claim published by number before the tracker's identifier named branches: a
        # tracker with no `item_number` takes it under the bare name, and a start that resolves
        # the item to its key still finds it.
        earlier = ran(unnumbered, [*take, "--item", "9", "--repo-root", one,
                                   "--tree-dir", str(Path(world) / "trees-one"),
                                   "--skills-root", one])
        later = ran(keyed, [*take, "--item", "9", "--repo-root", two,
                            "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("⛔ a claim named by the bare number refuses a later start resolved to the key",
                 earlier[0] == 0 and "claimed `feature/9-x`" in earlier[1] and later[0] == 1
                 and "feature/9-x" in later[2], repr((earlier, later)))
        suite.ok("and a key matches only a leaf led by its own number",
                 ref_is_for_item("feature/9-x", f"{project}-9")
                 and not ref_is_for_item("feature/19-x", f"{project}-9")
                 and not ref_is_for_item("feature/9-x", f"{project}-19")
                 and not ref_is_for_item(f"feature/{project}-9-x", "9"), "")


def _planted_slug(_url: str) -> str | None:
    return "owner/repo"


def _planted_record(_root: str | Path, _remote: str, _branch: str) -> Holder:
    return Holder(since="2026-12-01T00:00:00Z")


def _hold_status(suite: Suite) -> None:
    """The item's status beside the claim: advanced where it is taken, stepped back only as ruled."""
    import port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = sys.modules[__name__]
    held: dict[str, object] = {}
    moved: list[tuple[str, object]] = []

    def reads(number: str) -> dict[str, object]:
        return {"number": number, "status": held.get(str(number)), "assignees": []}

    def moves(number: str, status: object = None) -> dict[str, object]:
        moved.append((str(number), status))
        held[str(number)] = status
        return {"number": number, "status": status}

    def refuses(number: str, status: object = None) -> dict[str, object]:
        raise port.HostUnavailable(f"the host turned away moving {number}")

    def explodes(number: str, status: object = None) -> dict[str, object]:
        raise RuntimeError("an adapter fault")

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        return {"number": number, "assignees": [who]}

    def under(tracker: dict[str, object], call: Callable[[], object]) -> object:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return call()
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    def advanced(root: str, tracker: dict[str, object], stands_in: object) -> str:
        moved.clear()
        held["12"] = stands_in
        return str(under(tracker, functools.partial(advance_claimed, "12", skills_root=root)))

    def stepped(root: str, tracker: dict[str, object], stands_in: object) -> str:
        moved.clear()
        held["12"] = stands_in
        return str(under(tracker, functools.partial(step_back_released, "12", skills_root=root)))

    def ran(tracker: dict[str, object], argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = under(tracker, functools.partial(main, argv))
        return int(str(code)), out.getvalue(), err.getvalue()

    whole: dict[str, object] = {"read_item": reads, "set_state": moves}
    edge = "{ trigger: claim_released, to_role: initial, writer: procedure }"
    with tempfile.TemporaryDirectory() as tmp:
        board = _status_project(Path(tmp) / "board", "github-projects.yaml")
        ruled = _status_project(Path(tmp) / "ruled", "github-projects.yaml", edge)
        handed = _status_project(
            Path(tmp) / "handed", "github-projects.yaml",
            "{ trigger: claim_released, to_role: initial, writer: orderer }",
        )
        two_state = _status_project(Path(tmp) / "plain", "github-issues.yaml")
        never = _status_project(Path(tmp) / "never", "jira.yaml")

        said = advanced(board, whole, "Todo")
        suite.ok("⛔ a taken claim advances the item to the status mapped to `in_flight`",
                 moved == [("12", "In Progress")], repr(moved) + " " + said)
        suite.ok("and the line says which status the item is in",
                 said.startswith(STATUS_LINE) and "advanced to" in said and "`in_flight`" in said
                 and "`In Progress`" in said, said)

        # ⛔ The planted violation § 32 names: an item already past `in_flight` -- a second change
        # under an item whose first one landed. Writing `in_flight` over it is a step backwards.
        said = advanced(board, whole, "Merged")
        suite.ok("⛔ an item past `in_flight` is not written back to it by a claim",
                 not moved and "not moved" in said and "`code_landed`" in said
                 and "step backwards" in said and "claim stands" in said, repr(moved) + " " + said)
        said = advanced(board, whole, "In Progress")
        suite.ok("an item already in `in_flight` is left there, and the line names the status",
                 not moved and "already stands" in said and "`In Progress`" in said, said)
        said = advanced(board, {"set_state": moves}, "Todo")
        suite.ok("⛔ an item whose status cannot be read is not advanced",
                 not moved and "could not be read" in said and "read_item" in said, said)
        said = advanced(board, whole, "a column nothing maps")
        suite.ok("⛔ nor is one answering a status word no status here maps",
                 not moved and "could not be read" in said and "no status here maps" in said, said)

        # § 4.2's workflow per item type, on the shipped example stating one for a Task: its
        # in-flight status is the person's, so the claim puts the move to them.
        kinds: dict[str, str] = {"12": "Task"}

        def typed_reads(number: str) -> dict[str, object]:
            return {**reads(number), **({"type": kinds[number]} if number in kinds else {})}

        typed: dict[str, object] = {"read_item": typed_reads, "set_state": moves}
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ a type whose in-flight status the person writes is put to them, not moved",
                 not moved and f"not moved: {ASK_PERSON}" in said and "`orderer`" in said
                 and "--approval" in said, repr(moved) + " " + said)
        kinds.clear()
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ and under a workflow per type an item whose type is unread is not moved",
                 not moved and "could not be read" in said, said)

        said = advanced(two_state, whole, "open")
        suite.ok("⛔ a project mapping no `in_flight` role moves nothing and says so",
                 not moved and "not moved" in said and "No status here maps the `in_flight`" in said
                 and "claim stands" in said and "in the `initial` status (`open`)" in said, said)

        # A Bug, which this example's workflow per type leaves on `statuses`.
        kinds["12"] = "Bug"
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ a status the procedure may not write is reported for its writer, never written",
                 not moved and "not moved" in said and "writer: never" in said
                 and "claim stands" in said and ASK_PERSON not in said,
                 said)

        said = advanced(board, {"read_item": reads}, "Todo")
        suite.ok("⛔ `set_state` unavailable is reported as not moved, naming the operation's fallback",
                 "not moved" in said and "the move is reported for whoever does make it" in said
                 and "claim stands" in said, said)

        said = advanced(board, {"read_item": reads, "set_state": refuses}, "Todo")
        suite.ok("⛔ a move the host turns away is reported with the host's words",
                 "not moved" in said and "turned away" in said and "claim stands" in said, said)

        said = advanced(board, {"read_item": reads, "set_state": explodes}, "Todo")
        suite.ok("and a move that raises is reported, never raised past the claim",
                 "not moved" in said and "an adapter fault" in said, said)

        said = stepped(ruled, whole, "In Progress")
        suite.ok("⛔ a ruled `claim_released` edge steps the item back to the role it names",
                 moved == [("12", "Todo")] and "stepped back to" in said and "`Todo`" in said,
                 repr(moved) + " " + said)

        # ⛔ The planted violations: an item somebody moved while it was claimed. The edge is ruled,
        # and the item is not where a claim puts one, so the release overwrites nothing.
        for stands_in, role in (("Done", "terminal"), ("Merged", "code_landed"), ("Todo", "initial")):
            said = stepped(ruled, whole, stands_in)
            suite.ok(f"⛔ an item standing in `{role}` at release is not stepped anywhere",
                     not moved and "not moved" in said and f"`{role}`" in said
                     and "no step back is asked for" in said, repr(moved) + " " + said)
        said = stepped(ruled, {"set_state": moves}, "In Progress")
        suite.ok("⛔ an item whose status cannot be read at release is not stepped back",
                 not moved and "could not be read" in said, said)

        said = stepped(board, whole, "In Progress")
        suite.ok("⛔ a project ruling no such edge has the ask refused and moves nothing",
                 not moved and "not moved" in said and "claim_released" in said
                 and "reversals" in said, said)

        said = stepped(handed, whole, "In Progress")
        suite.ok("⛔ an edge another writer holds is reported for that writer, never written",
                 not moved and "not moved" in said and "orderer" in said, said)

        held["12"] = "In Progress"
        for landed, keep, wants, label in (
            (True, False, "landed", "a landed claim asks for no step back"),
            (None, False, "went unread", "an unread landing asks for no step back"),
            (False, True, "still stands", "a kept ref asks for no step back"),
        ):
            moved.clear()
            said = str(under(
                whole,
                functools.partial(
                    released_status_line, "feature/12-x", landed, keep_ref=keep,
                    skills_root=ruled,
                ),
            ))
            suite.ok(f"⛔ {label}", not moved and "not moved" in said and wants in said, said)
        said = str(under(
            whole,
            functools.partial(
                released_status_line, "no-item-here", False, keep_ref=False, skills_root=ruled
            ),
        ))
        suite.ok("and a branch naming no item has nothing to step back",
                 not moved and "names no item" in said, said)

    # ⛔ Through the command, against a host: the claim, the refusal and the release.
    with tempfile.TemporaryDirectory() as world:
        class _Stack:
            name = world

        origin, one, two = _bare_world(_Stack())
        _status_project(Path(one), "github-projects.yaml", edge)
        _status_project(Path(two), "github-projects.yaml", edge)
        trees = str(Path(world) / "trees")
        tracker: dict[str, object] = {**whole, "assign": assigns}
        take = ["take", "--branch-prefix", "feature", "--item", "12", "--title", "x"]
        release = ["release", "--repo-root", one, "--branch", "feature/12-x",
                   "--tree-dir", trees, "--skills-root", one]

        moved.clear()
        held["12"] = "Todo"
        code, out, err = ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees,
                                       "--skills-root", one])
        suite.ok("⛔ the command that takes the claim advances the item in the same run",
                 code == 0 and moved == [("12", "In Progress")] and "claimed `feature/12-x`" in out
                 and f"{STATUS_LINE} item 12 advanced to" in out, out + err)
        lines = [line.split(":", 1)[0] for line in out.strip().splitlines()]
        suite.ok("and the status line follows the assignee line",
                 lines[-2:] == ["assignee", "status"], repr(lines))

        moved.clear()
        code, out, err = ran(tracker, [*take, "--repo-root", two,
                                       "--tree-dir", str(Path(world) / "other"),
                                       "--skills-root", two])
        suite.ok("⛔ a refused claim moves nothing",
                 code == 1 and not moved and STATUS_LINE not in out, out + err)

        # The planted violation: a claim given back after the ref was created -- the tree's place
        # is taken, so the cut fails and `take` releases what it published.
        blocked = Path(world) / "blocked" / "13-y"
        blocked.mkdir(parents=True)
        (blocked / "in-the-way").write_text("x\n")
        moved.clear()
        held["13"] = "Todo"
        code, out, err = ran(tracker, ["take", "--branch-prefix", "feature", "--item", "13",
                                       "--title", "y", "--repo-root", one,
                                       "--tree-dir", str(Path(world) / "blocked"),
                                       "--skills-root", one])
        gone = git(origin, "rev-parse", "--verify", "--quiet",
                   f"{REFS_PREFIX}feature/13-y", check=False).stdout.strip()
        suite.ok("⛔ a claim given back moves nothing",
                 code == 1 and not moved and not gone and held["13"] == "Todo"
                 and STATUS_LINE not in out, out + err)

        import holder  # noqa: PLC0415 -- the suite's

        holder.record(Path(trees) / "12-x", "session-a")
        stood = [one.state for one in holder.standing("session-a", [one])]
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("⛔ an unlanded release leaves its session standing on nothing",
                 stood == [holder.HELD] and holder.standing("session-a", [one]) == [], repr(stood))
        suite.ok("⛔ releasing an unlanded claim steps the item back where the project rules it",
                 code == 0 and moved == [("12", "Todo")] and "released `feature/12-x`" in out
                 and f"{STATUS_LINE} item 12 stepped back to" in out, out + err)

        # What the release leaves the session standing on, by what became of the work.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        holder.record(Path(trees) / "12-x", "session-a")
        code, out, err = ran(tracker, [*release, "--keep-ref"])
        suite.ok("⛔ an unlanded release that keeps its ref leaves its session on nothing too",
                 code == 0 and holder.standing("session-a", [one]) == [], out + err)
        git(one, "push", "-q", "origin", "--delete", "feature/12-x")
        git(one, "fetch", "-q", "--prune", "origin")
        moved.clear()
        held["12"] = "Todo"
        code, out, err = ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees,
                                       "--skills-root", one])
        suite.ok("and once that ref is gone the item is taken again", code == 0, out + err)
        worked = Path(trees) / "12-x"
        holder.record(worked, "session-a")
        (worked / "work.txt").write_text("done\n")
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(str(worked), "config", key, value)
        git(str(worked), "add", "work.txt")
        git(str(worked), "commit", "-q", "-m", "the work")
        git(str(worked), "push", "-q", "origin", "HEAD:refs/heads/feature/12-x")
        # Squashed by the other clone: a branch at the base's own tip reads as a fresh claim.
        git(two, "fetch", "-q", "origin", "feature/12-x")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "-q", "-m", "squashed")
        git(two, "push", "-q", "origin", "HEAD:refs/heads/main")
        # The host's record of the merge, read through a planted client, while the base in this
        # clone does not carry the work and the releasing session's own lease is fresh.
        client = Path(world) / "client"
        client.mkdir()
        request: dict[str, object] = {"number": 9, "state": "MERGED",
                                      "mergedAt": "2026-12-02T00:00:00Z"}
        requests: list[object] = [request]
        merged_request = json.dumps(requests)
        (client / "gh").write_text(f"#!/bin/sh\ncat <<'E'\n{merged_request}\nE\n")
        (client / "gh").chmod(0o755)
        this_module = sys.modules[__name__]
        slug_of: object = getattr(this_module, "host_slug")
        record_of: object = getattr(this_module, "host_record")
        path_before = os.environ.get("PATH", "")
        setattr(this_module, "host_slug", _planted_slug)
        setattr(this_module, "host_record", _planted_record)
        os.environ["PATH"] = f"{client}{os.pathsep}{path_before}"
        try:
            occupied = status(one, "feature/12-x", tree_dir=trees).liveness
            read_landed = landed_before_release(one, "feature/12-x", tree_dir=trees)
        finally:
            os.environ["PATH"] = path_before
            setattr(this_module, "host_slug", slug_of)
            setattr(this_module, "host_record", record_of)
        suite.ok("⛔ a session releasing its own landed claim reads the landing past its own lease",
                 read_landed is True and occupied is not None and occupied.live
                 and not occupied.landed, f"{read_landed!r} {occupied!r}")
        git(one, "fetch", "-q", "origin")
        git(one, "merge", "-q", "--ff-only", "origin/main")
        code, out, err = ran(tracker, release)
        kept_at = [(one_stood.item, one_stood.state)
                   for one_stood in holder.standing("session-a", [one])]
        suite.ok("⛔ a landed release leaves its session standing on the landed item",
                 code == 0 and kept_at == [("12", holder.LANDED)], repr(kept_at) + out + err)
        held["12"] = "Todo"

        # ⛔ A release that stops after the ref went has given the claim up, and its re-run reads
        # no claim to call unlanded: the step back is asked for on the stopped run, once. The tree
        # is locked, which is what git refuses a removal over.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        git(one, "worktree", "lock", str(Path(trees) / "12-x"))
        moved.clear()
        code, out, err = ran(tracker, release)
        ref_left = git(origin, "rev-parse", "--verify", "--quiet",
                       f"{REFS_PREFIX}feature/12-x", check=False).stdout.strip()
        suite.ok("⛔ a release that stops after the ref went still asks for the step back",
                 code == 1 and not ref_left and moved == [("12", "Todo")]
                 and NOT_RELEASED_WHOLE in err and f"{STATUS_LINE} item 12 stepped back to" in err,
                 out + err)
        git(one, "worktree", "unlock", str(Path(trees) / "12-x"))
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("and its re-run finishes the release and asks for nothing a second time",
                 code == 0 and not moved and "went unread" in out, out + err)

        # ⛔ A refusal left the claim whole, so it asks for nothing: the release is made from a
        # clone that does not hold the claim, which § 10 refuses without the override.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        moved.clear()
        code, out, err = ran(tracker, ["release", "--repo-root", two, "--branch", "feature/12-x",
                                       "--tree-dir", str(Path(world) / "other"),
                                       "--skills-root", two])
        suite.ok("⛔ a refused release moves nothing",
                 code == 1 and not moved and STATUS_LINE not in out + err
                 and held["12"] == "In Progress", out + err)

        # The same release in a project ruling no edge: the item stays, and the line says so.
        _status_project(Path(one), "github-projects.yaml")
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("⛔ and an unlanded release moves nothing where the project rules no edge",
                 code == 0 and not moved and "not moved" in out and "claim_released" in out
                 and held["12"] == "In Progress", out + err)


def self_test() -> int:
    # ⛔ The suite's takes carry no session unless a check names one: a run from inside a session
    # would otherwise record that session as every scratch tree's holder, and the lease arm would
    # read checks about other arms as live (§ 10 → The session holding a claim).
    import holder  # noqa: PLC0415 -- the suite's

    inherited = os.environ.pop(holder.SESSION_ENV, None)
    try:
        return _self_test()
    finally:
        if inherited is not None:
            os.environ[holder.SESSION_ENV] = inherited


def _refusal_texts() -> list[str]:
    import ast  # noqa: PLC0415 -- the suite's

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    bodies = [one for one in ast.walk(tree)
              if isinstance(one, ast.FunctionDef) and one.name in ("take", "gate")]
    known = {"TAKEN": TAKEN, "HELD": HELD, "CUT": CUT, "NAMED": NAMED, "EARLIER": EARLIER,
             "OVER_CEILING": OVER_CEILING, "UNDER_WAY": UNDER_WAY}
    found: list[str] = []
    for one in (each for body in bodies for each in ast.walk(body)):
        if not (isinstance(one, ast.Raise) and isinstance(one.exc, ast.Call)):
            continue
        said = ""
        for part in ast.walk(one.exc):
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                said += part.value
            elif isinstance(part, ast.Name) and part.id in known:
                said += f" {known[part.id]} "
        found.append(said)
    return found


def _self_test() -> int:
    suite = Suite()
    import run_log  # noqa: PLC0415 -- the reader every refusal's reason goes through

    raised_here = _refusal_texts()
    unnamed = [one[:80] for one in raised_here if run_log._reason(one) == run_log.UNNAMED
               or run_log._reason(one).startswith("§")]
    suite.ok("every refusal of a take names the rule it is made by, for the run log",
             len(raised_here) > 10 and any(UNDER_WAY in one for one in raised_here)
             and unnamed == [], repr(unnamed))
    suite.ok("and one that cites nothing is what this would redden on",
             run_log._reason("refused: the claim is taken") == run_log.UNNAMED)
    print("Each check is shown a violation it must redden on, then the rule is held.\n")

    # ---- Phase one: the plants. Nothing is believed until it has been shown it can fail. ----
    print("planted violations:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/x", str(Path(tmp) / "t1"))
        # Plant, arm 1: the created-ref check removed, lease left in place. Both sessions push
        # the same integration tip, so the second push is `Everything up-to-date` -- exit 0, no
        # update attempted, the lease never consulted. Two sessions, one item, and a green push.
        raced = True
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"), _require_created=False)
        except ClaimError:
            raced = False
        suite.ok(
            "with the lease alone the second session is NOT refused (so arm 1 is what holds it)",
            raced,
            "the second push was refused by something else, so arm 1's attribution is wrong",
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(one, "config", key, value)
        for name in ("edited", "deleted", "moved"):
            (Path(one) / name).write_text(f"{name}, long enough to be read as a rename\n" * 5)
        git(one, "add", "edited", "deleted", "moved")
        git(one, "commit", "--quiet", "-m", "base")
        git(one, "push", "--quiet", "origin", "HEAD:refs/heads/main")
        git(one, "fetch", "--quiet", "origin")
        git(one, "checkout", "--quiet", "--no-track", "-b", "feature/9-x")
        suite.ok("a tree that changed nothing lists no path, and says so as an answer",
                 change_in(one, "origin") == ("feature/9-x", "main", [], None),
                 repr(change_in(one, "origin")))
        (Path(one) / "committed").write_text("committed\n")
        git(one, "add", "committed")
        git(one, "commit", "--quiet", "-m", "one path")
        (Path(one) / "staged").write_text("staged\n")
        git(one, "add", "staged")
        git(one, "mv", "moved", "moved-to")
        (Path(one) / "edited").write_text("edited\n")
        (Path(one) / "deleted").unlink()
        (Path(one) / "untracked").write_text("untracked\n")
        read_whole = change_in(one, "origin")
        suite.ok("a committed, a staged, an edited, an untracked, a deleted and a renamed path are "
                 "all in the change, the renamed one under both names",
                 read_whole == ("feature/9-x", "main", ["committed", "deleted", "edited", "moved",
                                                   "moved-to", "staged", "untracked"], None),
                 repr(read_whole))
        git(one, "checkout", "--quiet", "--detach")
        named_onto = change_in(one, "origin", onto="feature/9-x")
        suite.ok("a tree on no branch reads the same change under the branch it is told",
                 change_in(one, "origin")[3] is not None and named_onto == read_whole,
                 repr(named_onto))
        git(one, "checkout", "--quiet", "feature/9-x")
        git(one, "update-ref", "-d", "refs/remotes/origin/main")
        never_fetched = change_in(one, "origin")
        suite.ok("a base that was never fetched answers why not, and never an empty change",
                 never_fetched[2] == [] and never_fetched[3] is not None, repr(never_fetched))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        take(one, "feature/w", str(Path(tmp) / "t1"))
        # Plant, arm 2: the window where the ref appears after the advertisement and before the
        # write. True simultaneity is not reproducible here, so the arm is exercised directly --
        # an update to a ref the lease was told must not exist. This is the shape a live probe
        # against the host measured, and on its own it says nothing about arm 1.
        # A sha the ref does not already point at, so the push is a real update and git does not
        # short-circuit into arm 1 -- which is the mistake that made the first live probe of this
        # mechanism read as conclusive.
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        (Path(two) / "other.txt").write_text("other\n")
        git(two, "add", "other.txt")
        git(two, "commit", "--quiet", "-m", "other")
        moved = git(two, "rev-parse", "HEAD").stdout.strip()
        with_lease = git(
            two,
            "push",
            "--porcelain",
            "origin",
            f"{moved}:{REFS_PREFIX}feature/w",
            LEASE.format(ref=REFS_PREFIX + "feature/w"),
            check=False,
        )
        suite.ok(
            "an update to a ref the lease says must not exist is refused (arm 2)",
            with_lease.returncode != 0,
            with_lease.stdout + with_lease.stderr,
        )
        # And the same push without the lease succeeds, so the refusal above is the lease's.
        without_lease = git(
            two, "push", "--porcelain", "origin", f"{moved}:{REFS_PREFIX}feature/w", check=False
        )
        suite.ok(
            "and succeeds without it (so arm 2's refusal is the lease's own)",
            without_lease.returncode == 0,
            without_lease.stdout + without_lease.stderr,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        # Plant: the rollback removed, with a tree path that cannot be created. The ref is then
        # claimed by a start that failed -- the residue § 10 forbids.
        blocked = Path(tmp) / "occupied"
        blocked.write_text("not a directory\n")
        try:
            take(one, "feature/y", str(blocked), _release_on_tree_failure=False)
        except ClaimError:
            pass
        suite.ok(
            "without the rollback a failed cut leaves the ref behind (so the release is what holds it)",
            remote_ref_sha(one, "origin", "feature/y") is not None,
        )
        # The second half of the same rollback, planted away by the same flag and asserted
        # separately because it is a second residue with a second consequence. `worktree add -b`
        # creates the branch and *then* fails on the path, so the loser keeps a local branch
        # pointing at the base -- and a pre-filter matching the item's number against the ref
        # tail reads that as the item being held.
        suite.ok(
            "without the rollback it leaves the local branch behind too",
            _local_branch(one, "feature/y"),
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/win", str(Path(tmp) / "t1"))
        # Plant: the window arm's bound set to zero, which is the carrier as it stood when the
        # defect was measured. Read from the *other* clone, so no tree answers and the ref carries
        # no commits -- a live sibling 36 seconds into its own start, seen from outside.
        #
        # ⛔ This reaches the arm rather than asserting about it: with the bound at zero the same
        # reading that is `provisional` below comes back `orphaned-candidate`, whose remedy is to
        # ask a person about a session that is working.
        sha = remote_ref_sha(two, "origin", "feature/win") or ""
        born = "2026-11-05T20:37:54Z"
        asked = _instant(born) + timedelta(seconds=36)
        unwindowed = read_liveness(two, "origin", "feature/win", "main", sha, born, asked, window=0)
        suite.ok(
            "with the window's bound at zero a 36-second-old sibling claim reads orphaned",
            not unwindowed.provisional and not unwindowed.live and not unwindowed.landed,
            unwindowed.reason,
        )
        windowed = read_liveness(two, "origin", "feature/win", "main", sha, born, asked)
        suite.ok(
            "and the bound is what changes it, the same reading being provisional with it in place",
            windowed.provisional,
            windowed.reason,
        )

    # ---- Phase two: the rule. ----
    print("\nthe claim:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")

        first = take(one, "feature/x", t1)
        suite.ok("the first session claims the item", "claimed" in first, first)
        suite.ok("the claim is published, not merely local", remote_ref_sha(one, "origin", "feature/x") is not None)
        suite.ok("and the tree is cut", Path(t1).is_dir())

        refusal = ""
        refused = False
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"))
        except ClaimError as exc:
            refused, refusal = True, str(exc)
        suite.ok("a second session starting the same item is refused", refused)
        suite.ok("the refusal says the claim is taken", "taken" in refusal, refusal)
        suite.ok(
            "and names what it could not establish rather than guessing it",
            UNESTABLISHED in refusal,
            refusal,
        )
        suite.ok(
            "a refused start leaves no tree behind",
            not Path(Path(tmp) / "t2").exists(),
        )
        suite.ok(
            "a refused start leaves no local branch behind",
            git(two, "rev-parse", "--verify", "--quiet", "refs/heads/feature/x", check=False).returncode != 0,
        )
        suite.ok(
            "and does not disturb the claim it lost to",
            remote_ref_sha(two, "origin", "feature/x") is not None,
        )

    # The other shape of a refused cut, and the one the ref race never reaches: the branch name
    # is free and the *tree directory* is taken, so the push succeeds and the local half is what
    # fails. Both residues are the loser's own clone, which is why this is a fresh world.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        occupied = Path(tmp) / "occupied"
        occupied.mkdir()
        (occupied / "something").write_text("a directory somebody else is using\n")

        refused = False
        try:
            take(one, "feature/d", str(occupied))
        except ClaimError:
            refused = True
        suite.ok("a cut refused on the tree directory is a refusal", refused)
        suite.ok(
            "and leaves no local branch, so the number pre-filter reads the item as free",
            not _local_branch(one, "feature/d"),
        )
        suite.ok(
            "and leaves no published ref",
            remote_ref_sha(one, "origin", "feature/d") is None,
        )
        suite.ok(
            "and the directory it could not take is untouched",
            (occupied / "something").exists(),
        )

        # The opposite direction, because the rollback must not delete what it did not create:
        # a branch that was already here before the attempt is somebody's, not this call's.
        git(one, "branch", "feature/pre-existing")
        try:
            take(one, "feature/pre-existing", str(occupied))
        except ClaimError:
            pass
        suite.ok(
            "a failed cut leaves a branch that existed before it alone",
            _local_branch(one, "feature/pre-existing"),
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/x", t1)
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"))
        except ClaimError:
            pass

        # § 5's predicate, over the same store and no second one.
        free_before, _ = claim_free(two, "feature/x")
        free_other, _ = claim_free(two, "feature/never-taken")
        suite.ok("`claim_free` reads the taken ref as taken", not free_before)
        suite.ok("`claim_free` reads an unclaimed name as free", free_other)

    print("\nthe branch name, derived rather than composed:")

    # The three titles two sessions actually divided on, 2026-10-19. Each pair is one title that
    # produced two refs, and the divergence in all three was how much of the title was carried.
    MEASURED = [
        (
            41,
            "What counts as done is configuration, and who answers each check",
            ["feature/41-done-is-configuration", "feature/41-what-counts-as-done-is-configuration"],
        ),
        (
            76,
            "How a pull request lands is read by four roles and stated nowhere",
            [
                "feature/76-how-a-pull-request-lands",
                "feature/76-how-a-pull-request-lands-is-read-by-four-roles-and-stated-nowhere",
            ],
        ),
        (
            70,
            "Two sessions share one backlog: the claim on a work item is read by two roles and "
            "written by nothing",
            [
                "feature/70-two-sessions-share-one-backlog",
                "feature/70-two-sessions-share-one-backlog-the-claim-on-a-work-item-is-read-by-"
                "two-roles-and-written-by-nothing",
            ],
        ),
    ]
    # Plant: **the bound removed**, which leaves the word mapping alone -- the rule the start
    # role's "the item's title, slugged" amounted to. ⛔ The first form of this plant asserted
    # that two hardcoded names differ, which reads only `MEASURED` and never the derivation: it
    # stayed green with `slug_for` replaced by a function returning a constant, so it was not a
    # plant at all. Found reviewing the branch that wrote it.
    #
    # ⚠️ The plant is read on **length** and no longer on a name a sibling published, because
    # the derivation now drops a title's function words and so answers neither of the two
    # spellings the divergence was measured in. What the pair of published names is still
    # evidence for is the thing they had in common: every one of them is longer than the bound,
    # in both of each item's two spellings, so a rule with no bound admits all six and the
    # bound admits none -- and the assertion below is reached rather than vacuous because the
    # unbounded form of each title overruns it.
    unbounded = {item: slug_for(title, limit=None) for item, title, _ in MEASURED}
    # ⚠️ The **last** segment and the item's own prefix off it, not a split on the first slash:
    # a project may nest its prefixes, which is the reading `ref_is_for_item` is written to.
    published = [
        name.rsplit("/", 1)[-1][len(str(item)) + 1 :]
        for item, _, names in MEASURED
        for name in names
    ]
    suite.ok(
        "every slug two sessions actually published is longer than the bound, so a rule with no "
        "bound is what admitted them",
        all(len(slug) > SLUG_MAX for slug in published),
        ", ".join(f"{len(s)}:{s}" for s in published),
    )
    suite.ok(
        "and with the bound removed this derivation overruns it too (so the bound is what holds "
        "the length rather than the title being short)",
        all(len(slug) > SLUG_MAX for slug in unbounded.values()),
        ", ".join(f"{len(s)}:{s}" for s in unbounded.values()),
    )
    suite.ok(
        "while the derivation's own answer is within it, for every measured title",
        all(len(slug_for(title)) <= SLUG_MAX for _, title, _ in MEASURED),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )
    suite.ok(
        "while the bound answers one name, which is neither of the two",
        all(
            branch_for("feature", item, title) not in names and len(slug_for(title)) <= SLUG_MAX
            for item, title, names in MEASURED
        ),
    )
    suite.ok(
        "derived, each title answers one name however many times it is asked",
        all(len({branch_for("feature", i, t) for _ in range(3)}) == 1 for i, t, _ in MEASURED),
        ", ".join(branch_for("feature", i, t) for i, t, _ in MEASURED),
    )

    # ⛔ Two *processes*, because "a pure function" in one interpreter is not the claim being
    # made. The claim is that two sessions agree, and anything environment-carried -- a locale,
    # a hash seed, a Unicode normalisation default -- would show up only across processes.
    here = [branch_for("feature", i, t) for i, t, _ in MEASURED]
    probe = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); import claim; "
        "print(json.dumps([claim.branch_for('feature', i, t) for i, t in json.load(sys.stdin)]))"
    )
    asked_of: list[list[int | str]] = [[i, t] for i, t, _ in MEASURED]
    elsewhere = subprocess.run(
        [sys.executable, "-c", probe, str(Path(__file__).resolve().parent)],
        input=json.dumps(asked_of),
        capture_output=True,
        text=True,
    )
    derived: object = None
    if elsewhere.returncode == 0:
        printed_names: object = json.loads(elsewhere.stdout or "[]")
        derived = printed_names
    suite.ok(
        "and a second interpreter derives the same names",
        elsewhere.returncode == 0 and derived == here,
        elsewhere.stdout + elsewhere.stderr,
    )

    # The length rule, which is the arm all three divergences turned on. Properties rather than
    # one frozen string, so a reworded title is not a failing test.
    long_title = MEASURED[2][1]
    long_slug, full = slug_for(long_title), slug_for(long_title, limit=None)
    suite.ok("a long title is bounded", len(long_slug) <= SLUG_MAX, long_slug)
    suite.ok("the unbounded form would not have been", len(full) > SLUG_MAX, full)
    suite.ok("and leaves no trailing separator", not long_slug.endswith("-"), long_slug)
    suite.ok("a word that will not fit ends the slug, and the bound can be reached exactly",
             slug_for("one two three", limit=7) == "one-two",
             slug_for("one two three", limit=7))

    # The word rule, which is what the bound is spent on. ⚠️ `minor=frozenset()` reads a title's
    # own vocabulary out of the derivation itself, so these are assertions about the title rather
    # than about a word list written out a second time here.
    vocabulary = {
        item: slug_for(title, limit=None, minor=frozenset()).split("-")
        for item, title, _ in MEASURED
    }
    # Plant: **a character cut at the same bound** -- the rule before words were selected, and
    # what every reading of "the title, slugged" licenses. ⚠️ Asserted over the three titles
    # rather than one, because a cut lands mid-word only where the bound does not happen to fall
    # on a separator, and for two of these three it does.
    halved = [
        item
        for item, title, _ in MEASURED
        if slug_for(title, limit=None)[:SLUG_MAX].rsplit("-", 1)[-1] not in vocabulary[item]
    ]
    suite.ok(
        "a character cut at the same bound ends on half a word (so selecting whole words is "
        "what holds it)",
        bool(halved),
        ", ".join(slug_for(t, limit=None)[:SLUG_MAX] for i, t, _ in MEASURED if i in halved),
    )
    suite.ok(
        "while every segment the derivation answers is a whole word of its title",
        all(
            segment in vocabulary[item]
            for item, title, _ in MEASURED
            for segment in slug_for(title).split("-")
        ),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )
    suite.ok(
        "and a single word longer than the bound stands whole rather than halved",
        slug_for("Incomprehensibility") == "incomprehensibility",
        slug_for("Incomprehensibility"),
    )

    # ⛔ The list's own hygiene, because a mistyped entry is **silent**: the list is one string
    # split on whitespace, so `the,` or `The` matches no word the mapping ever produces and the
    # bound goes on being spent on that word with nothing to show it. Nothing else here would
    # redden, which is what makes this an assertion rather than a convention.
    suite.ok(
        "every word in the list is lowercase and letters only, so no entry is silently dead",
        bool(MINOR_WORDS) and all(w.isalpha() and w == w.lower() for w in MINOR_WORDS),
        ", ".join(sorted(w for w in MINOR_WORDS if not (w.isalpha() and w == w.lower()))),
    )

    # Plant: **the function words kept**, which is the same bound spent on a title's articles and
    # prepositions instead of its nouns and verbs.
    unselected = [slug_for(title, minor=frozenset()) for _, title, _ in MEASURED]
    suite.ok(
        "with the function words kept, the bound is spent on them (so dropping them is what "
        "fits the title's own words in)",
        any(set(slug.split("-")) & MINOR_WORDS for slug in unselected),
        ", ".join(unselected),
    )
    suite.ok(
        "while the derivation's answer carries none of them",
        not any(set(slug_for(title).split("-")) & MINOR_WORDS for _, title, _ in MEASURED),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )

    for label, title, limit, expected in (
        ("punctuation collapses to one separator",
         "Two:  sessions -- share!!  backlog", None, "two-sessions-share-backlog"),
        ("case is dropped", "TwO SeSSiOnS", SLUG_MAX, "two-sessions"),
        ("digits survive, and the function word between them does not",
         "§ 10 and #70", SLUG_MAX, "10-70"),
        ("a word the title repeats is not carried twice",
         "A run, and a run cancelled", None, "run-cancelled"),
        ("a title whose every candidate is one character keeps the words it has",
         "A: b -- c!!  d", SLUG_MAX, "a-b-c-d"),
        ("and so does a title that is all function words", "Of the and", SLUG_MAX, "of-the-and"),
        ("while a repeat is dropped on that path too, as on the common one",
         "A a, and an a", SLUG_MAX, "a-and-an"),
        ("a second script carries no function word this list knows, so the bound shortens it",
         "Две сессии делят один бэклог", SLUG_MAX, "две-сессии-делят"),
        ("a script of its own survives rather than becoming hyphens",
         "Две сессии", SLUG_MAX, "две-сессии"),
        ("a decomposed title slugs as its composed form does",
         unicodedata.normalize("NFD", "resum\u00e9"), SLUG_MAX,
         unicodedata.normalize("NFC", "resum\u00e9")),
    ):
        answered = slug_for(title, limit=limit)
        suite.ok(f"the derivation: {label}", answered == expected, answered)

    suite.ok(
        "a title that slugs to nothing leaves the number alone, not a trailing hyphen",
        branch_for("feature", 70, "!!! ---") == "feature/70",
        branch_for("feature", 70, "!!! ---"),
    )
    suite.ok(
        "an empty prefix is refused rather than producing `/70-x`",
        _raises(lambda: branch_for("", 70, "x")),
    )

    print("\nthe tree's leaf, derived rather than composed:")

    # The leaf is `<item>-<slug>`. What the earlier rule -- a leaf of the identifier alone --
    # protected is that the *directory* keeps answering "is this item being worked" across a
    # reworded title, so these are the properties: the identifier leads, the leaf is the branch's
    # own tail rather than a second slug rule, and the shipped candidate test answers for both of
    # two leaves one item could be started under.
    TREES = "../p-trees"
    # ⚠️ A reword of the title's **opening**, because the bound is spent on a title's first few
    # words: a reword that leaves those alone -- a subtitle added, a tail rewritten -- now answers
    # one leaf rather than two, which is the direction that helps the directory keep answering
    # whose it is and is why the question is asked on the prefix either way.
    REWORDED = ("Two sessions share one backlog", "One backlog, shared by two sessions")
    leaves = [tree_for(TREES, 70, title).name for title in REWORDED]

    # Plant: the two halves composed the other way round, `<slug>-<item>` -- the form that reads
    # better in an `ls`, which is why the ordering is asserted rather than assumed. Built from the
    # same `slug_for` and handed to the same shipped test, so what reddens is the ordering.
    suite.ok(
        "with the slug leading, no shipped test can tell whose directory it is (so the ordering "
        "is what holds it)",
        not any(ref_is_for_item(f"{slug_for(title)}-70", "70") for title in REWORDED),
        ", ".join(f"{slug_for(title)}-70" for title in REWORDED),
    )
    suite.ok(
        "a reword gives two leaves, which is why the question is asked on the prefix",
        leaves[0] != leaves[1],
        ", ".join(leaves),
    )
    suite.ok(
        "and `ref_is_for_item` answers for both of them, as it does for the ref names",
        all(ref_is_for_item(leaf, "70") for leaf in leaves),
        ", ".join(leaves),
    )
    suite.ok(
        "the leaf is the branch's own tail -- one derivation and not two",
        all(
            tree_for(TREES, item, title).name == branch_for("feature", item, title).rsplit("/", 1)[-1]
            for item, title, _ in MEASURED
        ),
        ", ".join(tree_for(TREES, i, t).name for i, t, _ in MEASURED),
    )
    suite.ok(
        "the configured directory is joined and never slugged into the leaf",
        tree_for("../p-trees", 70, "A title") == Path("../p-trees/70-title"),
        str(tree_for("../p-trees", 70, "A title")),
    )
    suite.ok(
        "a title that slugs to nothing leaves the identifier alone, not `70-`",
        tree_for(TREES, 70, "!!! ---").name == "70",
        tree_for(TREES, 70, "!!! ---").name,
    )
    suite.ok(
        "no item is refused, rather than collecting every such branch in one directory",
        _raises(lambda: tree_for(TREES, "", "A title")),
    )
    suite.ok(
        "and an empty `tree_dir` is refused rather than defaulted to somewhere",
        _raises(lambda: tree_for("", 70, "A title")),
    )

    print("\n`take` cuts the tree at the derived path:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        trees, title = Path(tmp) / "trees", "Two sessions share one backlog"
        said = take(
            one, None, None, item="70", prefix="feature", title=title, tree_dir=str(trees)
        )
        # ⚠️ The derivation rather than a frozen string: what this arm holds is that `take` cut
        # the tree where `tree_for` says, and the spelling itself is held by the assertions above.
        cut = tree_for(trees, "70", title)
        suite.ok("the tree is cut where the derivation says", cut.is_dir(), said)
        suite.ok("and the report names that path, which is the path to enter", str(cut) in said, said)
        suite.ok(
            "end to end, the leaf and the branch's tail are the one string",
            cut.name == branch_for("feature", "70", title).rsplit("/", 1)[-1],
            cut.name,
        )
        both = _message(
            lambda: take(
                one, None, str(trees / "stated"), item="71", prefix="feature", title=title,
                tree_dir=str(trees),
            )
        )
        suite.ok(
            "stating the directory and the path together is refused",
            both is not None and "state one" in both,
            both or "it was accepted",
        )
        neither = _message(
            lambda: take(one, None, None, item="71", prefix="feature", title=title)
        )
        suite.ok(
            "stating neither is refused, and the refusal names both forms",
            neither is not None and "--tree-dir" in neither and "--tree" in neither,
            neither or "it was accepted",
        )
        no_item = _message(lambda: take(one, "feature/a-branch-with-no-item", tree_dir=str(trees)))
        suite.ok(
            "a branch carrying no item derives no leaf, and is told to state the path",
            no_item is not None and "--tree" in no_item,
            no_item or "it was accepted",
        )

    print("\nthe claim resolves on the item, not on the name:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        mine, theirs = "feature/70-two-sessions", "feature/70-two-sessions-share-one-backlog"

        # Plant: both guards removed, which is the state the measured failures happened in --
        # the ref name is the whole of the test-and-set, and two names are two claims.
        take(one, mine, str(Path(tmp) / "t1"), _item_precheck=False, _item_postcheck=False)
        raced = True
        try:
            take(two, theirs, str(Path(tmp) / "t2"),
                 _item_precheck=False, _item_postcheck=False)
        except ClaimError:
            raced = False
        suite.ok(
            "with the ref-name arms alone two sessions claim one item under two names "
            "(so the item guard is what holds it)",
            raced and len(refs_for_item(one, "origin", "70")) == 2,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        mine, theirs = "feature/70-two-sessions", "feature/70-two-sessions-share-one-backlog"
        take(one, mine, str(Path(tmp) / "t1"))

        refusal = ""
        try:
            take(two, theirs, str(Path(tmp) / "t2"))
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok("a second session under a different name is refused", "refused" in refusal, refusal)
        suite.ok("and the refusal names the ref that holds the item", mine in refusal, refusal)
        suite.ok("it leaves no second ref", len(refs_for_item(two, "origin", "70")) == 1)
        suite.ok("no local branch", not _local_branch(two, theirs))
        suite.ok("and no tree", not Path(Path(tmp) / "t2").exists())

        # Each arm attributed separately, as the two ref-name arms above are: the pre-check
        # holds the order where the sibling's ref was already there, the post-check holds the
        # order where it appears while this session is publishing.
        suite.ok(
            "the pre-check alone refuses it (the sibling was already there)",
            _refuses_item(two, theirs, str(Path(tmp) / "t3"), _item_postcheck=False),
        )
        suite.ok(
            "the post-check alone refuses it too (the window the pre-check leaves)",
            _refuses_item(two, theirs, str(Path(tmp) / "t4"), _item_precheck=False),
        )
        suite.ok(
            "and the post-check gives this session's own ref back rather than leaving two",
            len(refs_for_item(two, "origin", "70")) == 1
            and refs_for_item(two, "origin", "70")[0][0] == mine,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        item, title, _ = MEASURED[0]
        take(one, prefix="feature", item=str(item), title=title, tree=str(Path(tmp) / "t1"))
        refusal = ""
        try:
            # Both guard arms off, so what is left is the ref-name test-and-set alone. This is
            # the point of deriving the name: the guard above becomes the residue case rather
            # than the mechanism, and the common arm engages again.
            take(two, prefix="feature", item=str(item), title=title, tree=str(Path(tmp) / "t2"),
                 _item_precheck=False, _item_postcheck=False)
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok(
            "two sessions deriving from one title collide on the ref itself, with the item "
            "guard planted away",
            "taken" in refusal,
            refusal,
        )

    _hold_concurrent_takes(suite)
    _hold_session_holder(suite)
    _hold_in_flight(suite)

    print("\nwhat the branch namespace says about a work item:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        held = status_for_item(two, "70")
        suite.ok("an item no ref claims reads free", "free:" in held.report(), held.report())

        take(one, "feature/70-a", str(Path(tmp) / "t1"))
        held = status_for_item(two, "70")
        suite.ok("an item one ref claims reads taken", held.report().startswith("taken:"),
                 held.report())
        suite.ok("and names the ref, so the answer is checkable",
                 "feature/70-a" in held.report(), held.report())
        suite.ok("while a different item is still free",
                 "free:" in status_for_item(two, "81").report())

        # ⛔ The trap the bullet names: the ref tail still matches after the work lands, so a
        # filter that stopped at the match would hold the item for as long as the ref survives
        # the merge. Planted by reading the candidate list, then held by reading the status.
        t2 = Path(tmp) / "t2"
        take(one, "feature/81-done", str(t2))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t2, "config", key, value)
        (t2 / "work.txt").write_text("work\n")
        git(t2, "add", "work.txt")
        git(t2, "commit", "--quiet", "-m", "work")
        git(t2, "push", "--quiet", "origin", "feature/81-done")
        git(two, "fetch", "--quiet", "origin", "feature/81-done")
        git(two, "checkout", "--quiet", "main")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "--quiet", "-m", "squashed")
        git(two, "push", "--quiet", "origin", "main")

        suite.ok(
            "a ref-tail match alone still matches after the merge (so the reading is what holds it)",
            [b for b, _ in refs_for_item(two, "origin", "81")] == ["feature/81-done"],
        )
        landed = status_for_item(two, "81")
        suite.ok("but the item reads free, because the only ref claiming it has landed",
                 "free:" in landed.report(), landed.report())
        suite.ok("and a start on it is not refused",
                 "claimed" in take(two, "feature/81-again", str(Path(tmp) / "t3")))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/70-a", str(Path(tmp) / "t1"),
             _item_precheck=False, _item_postcheck=False)
        take(two, "feature/70-b", str(Path(tmp) / "t2"),
             _item_precheck=False, _item_postcheck=False)
        contested = status_for_item(two, "70")
        suite.ok("two live refs for one item read as contested, not as taken",
                 contested.report().startswith("contested:"), contested.report())
        suite.ok("and the report says it is a person's call",
                 "person's call" in contested.report(), contested.report())

    # A ref listed and then gone before it could be read -- the window this module's own
    # rollback opens. Plant: the `taken` arm removed, which is what counted it as a claim.
    gone = Status(taken=False, ref_sha=None, holder=Holder(), liveness=None, local_only=False)
    planted = ItemStatus(item="70", readings=[("feature/70-gone", gone)], local_only=False)
    suite.ok(
        "without the `taken` arm a vanished ref counts as a claim (so that arm is what holds it)",
        [b for b, held in planted.readings if not (held.liveness and held.liveness.landed)]
        == ["feature/70-gone"],
    )
    suite.ok(
        "a ref gone since the refs were listed holds the item against nobody",
        planted.contending() == [],
    )
    suite.ok(
        "and the report says it is gone rather than printing `free` under a `taken` verdict",
        "gone since the refs were listed" in planted.report()
        and "free: no ref named this exists" not in planted.report(),
        planted.report(),
    )

    print("\na merged pull request found by branch name, against the ref standing there now:")

    # The measured misreading, 2026-10-19: a ref published at 14:47:34 read back as landed on a
    # pull request that merged at 22:17:55 the day before. No host is needed to hold the rule --
    # what went wrong was the comparison that was never made.
    born = "2026-10-19T14:47:34Z"
    merged_before = "2026-10-18T22:17:55Z"
    merged_after = "2026-10-19T18:02:11Z"
    suite.ok(
        "a merge that predates the ref does not land it (the measured misreading)",
        merge_lands_this_ref(born, merged_before) is False,
    )
    suite.ok(
        "a merge that postdates the ref does land it",
        merge_lands_this_ref(born, merged_after) is True,
    )
    suite.ok(
        "and with either instant unreadable the arm declines rather than guessing",
        merge_lands_this_ref(None, merged_after) is None
        and merge_lands_this_ref(born, None) is None,
    )
    suite.ok(
        "and declines rather than raising where one instant carries a zone and the other does not",
        merge_lands_this_ref(born, merged_after.rstrip("Z")) is None
        and merge_lands_this_ref(born.rstrip("Z"), merged_after) is None,
    )

    print("\nliveness, and what is reported rather than broken:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/z", t1)

        # Read from the *other* clone: a claim from elsewhere has no tree here, which is the
        # orphan-looking state a second machine always sees.
        seen = status(two, "feature/z")
        suite.ok("a claim with no commits and no tree here reads as an orphaned candidate",
                 seen.liveness is not None and not seen.liveness.live)
        suite.ok("and is reported with both readings rather than broken",
                 "ask" in seen.report() and "orphaned-candidate" in seen.report(), seen.report())
        suite.ok("and it still refuses a start",
                 not claim_free(two, "feature/z")[0])

        # Arm 1: work against the ref makes it live, from anywhere.
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1, "config", key, value)
        (Path(t1) / "work.txt").write_text("work\n")
        git(t1, "add", "work.txt")
        git(t1, "commit", "--quiet", "-m", "work")
        git(t1, "push", "--quiet", "origin", "feature/z")
        live = status(two, "feature/z")
        suite.ok("a ref carrying its own commits reads as live",
                 live.liveness is not None and live.liveness.live, live.report())

        # Arm 2: a tree on this machine with a session in it. Read from the clone that holds it.
        here_status = status(one, "feature/z")
        suite.ok("the clone holding the tree also reads it live",
                 here_status.liveness is not None and here_status.liveness.live, here_status.report())

    print("\nthe window in front of the orphaned reading:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/win", str(Path(tmp) / "t1"))
        # Read from the other clone throughout: no tree here, no commits, no host record of a
        # pull request. Every live arm declines for timing rather than for state, which is
        # the state a start is in between publishing its ref and cutting its tree.
        sha = remote_ref_sha(two, "origin", "feature/win") or ""
        born = "2026-11-05T20:37:54Z"
        # ⚠️ Both instants are stated rather than taken from the clock, so the two sides of the
        # bound are reached without sleeping through it and the suite does not change answer at
        # whatever second it happens to run.
        #
        # ⛔ **And they are stated as absolute offsets rather than as the bound plus or minus
        # something**, which the first draft did and which made this whole block follow the
        # constant wherever it was moved: with the bound planted to a negative, offsets of
        # `CUT_WINDOW_SECONDS ± 1` went negative too and the arm fired on a ref *older* than its
        # own creation. What that cost is in the mutation table the facet's own record carries, and
        # is not restated here. The inside offset is the 36 seconds the defect was measured at; the
        # outside one is an hour, which no plausible bound reaches.
        inside = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born) + timedelta(seconds=36),
        )
        outside = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born) + timedelta(seconds=3600),
        )
        # ⚠️ The reports are compared on the **reading's name** and not on the word `ask`, which
        # was the first draft and went red on the suite's own first run: the provisional wording
        # ends "rather than asking", so a check forbidding the word matched its own remedy. The
        # spelling a report is held to is the one that names which question a person is being put.
        said_inside = Status(True, sha, Holder(), inside, False).report()
        said_outside = Status(True, sha, Holder(), outside, False).report()
        suite.ok("a ref younger than the bound reads provisional, not orphaned",
                 inside.provisional, inside.reason)
        suite.ok("⛔ and the reading names the ref's own age, not only the bound",
                 "36s old" in inside.reason, inside.reason)
        suite.ok("⛔ and its report names re-reading, carrying no orphaned reading at all",
                 "read it again" in said_inside and "orphaned-candidate" not in said_inside,
                 said_inside)
        suite.ok("the same ref a second past the bound reads as an orphaned candidate",
                 not outside.provisional and not outside.live and not outside.landed,
                 outside.reason)
        suite.ok("⛔ and that one asks, the reading a person settles being unchanged",
                 "orphaned-candidate" in said_outside and "ask." in said_outside,
                 said_outside)
        # ⛔ The declining arm, which is the whole of what this project's own remote supports: a
        # bare repository records no `branch_creation`, so `status` hands the age arm nothing.
        unread = read_liveness(two, "origin", "feature/win", "main", sha)
        suite.ok("a ref whose creation cannot be read stays an orphaned candidate",
                 not unread.provisional, unread.reason)
        suite.ok("⛔ and names the half it could not establish rather than dropping it",
                 any("young enough" in item for item in unread.unestablished),
                 "; ".join(unread.unestablished))
        # ⛔ The arm's second decline, which had no check at all until this diff was read as a
        # whole: an instant carrying a zone against one that does not makes the subtraction raise
        # rather than answer, and this arm is reached from a refusal's own wording -- so a crash
        # would land on the path that reports the refusal.
        naive = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born).replace(tzinfo=None) + timedelta(seconds=36),
        )
        suite.ok("a creation and an instant that are not comparable decline rather than raising",
                 not naive.provisional, naive.reason)
        suite.ok("⛔ and that decline is named too",
                 any("not being comparable" in item for item in naive.unestablished),
                 "; ".join(naive.unestablished))
        # ⛔ Must stay green: the readings every other consumer keys on are untouched, which is
        # what keeps the release's *landed or held here* test and the sweep's *not landed* branch
        # behaving exactly as they did. Checked on the reading itself, because a `provisional`
        # that had set either flag would change both of those silently.
        suite.ok("⛔ provisional sets neither `live` nor `landed`, so nothing downstream moves",
                 not inside.live and not inside.landed)
        suite.ok("⛔ and a provisional claim still refuses a start",
                 not claim_free(two, "feature/win")[0])

    print("\nrelease:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/r", t1)
        out = release(one, "feature/r", t1)
        suite.ok("release deletes the published ref", remote_ref_sha(one, "origin", "feature/r") is None, out)
        suite.ok("release removes the tree", not Path(t1).exists(), out)
        suite.ok("release deletes the local branch",
                 git(one, "rev-parse", "--verify", "--quiet", "refs/heads/feature/r", check=False).returncode != 0)
        suite.ok("a released claim is free again", claim_free(two, "feature/r")[0])
        again = release(one, "feature/r", t1)
        suite.ok("release is re-runnable, reporting what was already gone",
                 "already gone" in again, again)
        suite.ok("so the item can be claimed again after a release",
                 "claimed" in take(two, "feature/r", str(Path(tmp) / "t2")))

    print("\na relative tree is the code root's, wherever the release runs from:")

    # Plant: the finishing role's own call shape — a relative `--tree` under the configured
    # directory — run from a sibling directory, which is where a session releasing one item's tree
    # stands while it works the next. Read against the process's directory, the path named nothing
    # there, nothing was removed, and the release still said *released*.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        relative = str(Path("trees") / "a")
        sibling = Path(tmp) / "sibling"
        sibling.mkdir()
        take(one, "feature/a", relative)
        cut = Path(one) / relative
        before = os.getcwd()
        try:
            os.chdir(sibling)
            out = release(one, "feature/a", relative, tree_dir="trees")
        except ClaimError as refused:
            out = str(refused)
        finally:
            os.chdir(before)
        suite.ok("⛔ from a sibling directory a relative --tree removes the tree it names",
                 not cut.exists() and f"tree {cut} removed" in out, out)
        suite.ok("⛔ and its local branch", not _local_branch(one, "feature/a"), out)

    print("\na named tree that is not there is not a release:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        real = str(Path(tmp) / "real")
        take(one, "feature/m", real)
        missing = str(Path(tmp) / "missing")
        said = _message(lambda: release(one, "feature/m", missing)) or ""
        suite.ok("⛔ a --tree matching no worktree is refused, naming the path looked for",
                 "no such tree" in said and missing in said, said)
        suite.ok("with the tree the branch is checked out in", real in said, said)
        suite.ok("⛔ and the claim is left whole — ref, tree and local branch",
                 remote_ref_sha(one, "origin", "feature/m") is not None
                 and Path(real).exists() and _local_branch(one, "feature/m"), said)
        suite.ok("never reported as a branch kept by choice", "local branch kept" not in said, said)
        printed, complained = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["release", "--repo-root", one, "--branch", "feature/m", "--tree", missing])
        suite.ok("⛔ the command exits nonzero with nothing on the success stream",
                 code != 0 and not printed.getvalue() and "no such tree" in complained.getvalue(),
                 f"{code} {printed.getvalue()!r} {complained.getvalue()!r}")

    # The control: a release that removed its tree and stopped before the local branch went — the
    # half-released claim the command exists to be re-run on. The branch is in no tree, so the
    # named tree being gone is that release's own work, and the re-run finishes it.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        half = str(Path(tmp) / "half")
        take(one, "feature/h", half)
        # The release's own order: the ref first, then the tree, and the branch not reached.
        git(one, "push", "origin", "--delete", "feature/h")
        git(one, "worktree", "remove", half, "--force")
        try:
            out = release(one, "feature/h", half)
        except ClaimError as refused:
            out = str(refused)
        suite.ok("⛔ a half-released claim named by its gone tree is released on the re-run",
                 not _local_branch(one, "feature/h") and "released" in out, out)

    print("\na removal that fails is reported as one:")

    # Plant: a locked tree, which git refuses to remove unless `--force` is given twice. Without
    # the read-back the release answered *removed* for a tree still on disk.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "locked")
        take(one, "feature/l", tree)
        git(one, "worktree", "lock", tree, "--reason", "planted")
        said = _message(lambda: release(one, "feature/l", tree)) or ""
        suite.ok("⛔ a locked tree is reported as not removed, and it is still there",
                 "**not** removed" in said and tree in said and Path(tree).exists(), said)
        suite.ok("with git's own reason", "planted" in said, said)
        suite.ok("⛔ and the ref's deletion is stated beside the tree left behind",
                 "ref deleted" in said
                 and remote_ref_sha(one, "origin", "feature/l") is None, said)
        suite.ok("the local branch staying with the tree",
                 "local branch kept" in said and _local_branch(one, "feature/l"), said)
        printed, complained = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["release", "--repo-root", one, "--branch", "feature/l", "--tree", tree])
        suite.ok("⛔ and the command exits nonzero with nothing on the success stream",
                 code == 1 and not printed.getvalue() and "**not** removed" in complained.getvalue(),
                 f"{code} {printed.getvalue()!r} {complained.getvalue()!r}")
        # The control: the same release once the lock is gone, so the arm above is the lock's.
        git(one, "worktree", "unlock", tree)
        again = release(one, "feature/l", tree)
        suite.ok("while unlocked, the same release removes it and says so",
                 f"tree {tree} removed" in again and not Path(tree).exists()
                 and not _local_branch(one, "feature/l"), again)

        # Under a kept ref the tree left behind is reported the same way.
        kept_tree = str(Path(tmp) / "locked-kept")
        take(one, "feature/lk", kept_tree)
        git(one, "worktree", "lock", kept_tree)
        said = _message(lambda: release(one, "feature/lk", kept_tree, keep_ref=True)) or ""
        suite.ok("and a kept ref is named as kept beside the tree left behind",
                 "**not** removed" in said and "ref kept" in said
                 and remote_ref_sha(one, "origin", "feature/lk") is not None, said)

    print("\nthe project's teardown runs before the removal:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "torn"), Path(tmp) / "ran"
        take(one, "feature/t", tree)
        # What the command can see is written down by the command: the tree it was told, whether
        # that tree still stood, whether the ref did, and where it ran.
        record = (
            f'{{ echo "$MJOLNIR_TREE"; test -d "$MJOLNIR_TREE" && echo standing; '
            f"git ls-remote --heads origin feature/t | grep -c feature/t; pwd; }} > '{ran}'"
        )
        broken = _message(
            lambda: release(one, "feature/t", tree, teardown="echo the reason; exit 3")
        ) or ""
        suite.ok("⛔ a teardown that fails keeps the tree, the ref and the local branch",
                 Path(tree).exists() and _local_branch(one, "feature/t")
                 and remote_ref_sha(one, "origin", "feature/t") is not None, broken)
        suite.ok("⛔ and the refusal names the tree, the exit and what the command said",
                 all(one_of in broken for one_of in (tree, "exited 3", "the reason")), broken)
        suite.ok("⛔ which --force does not skip",
                 "exited 3" in (_message(lambda: release(
                     one, "feature/t", tree, force=True, teardown="exit 3")) or "")
                 and Path(tree).exists())
        short = _message(lambda: release(
            one, "feature/t", tree, teardown=record, seconds_left=lambda: 1.0)) or ""
        suite.ok("⛔ a teardown with too little time left is not started, and is reported",
                 "did not run" in short and not ran.exists() and Path(tree).exists(), short)
        # The child outlives its shell unless the whole group is stopped, so what it would write
        # a moment later is what says whether it was.
        late, began = Path(tmp) / "late", time.monotonic()
        stopped = _message(lambda: release(
            one, "feature/t", tree, teardown=f"(sleep 8; touch '{late}') & wait",
            seconds_left=lambda: float(TEARDOWN_FLOOR_SECONDS))) or ""
        took = time.monotonic() - began
        suite.ok("⛔ a teardown past its bound is stopped, reported, and the tree kept",
                 "did not finish in 5s" in stopped and took < 8 + GRACE_SECONDS
                 and Path(tree).exists(), f"{took:.1f}s {stopped}")
        time.sleep(max(0.0, 9 - (time.monotonic() - began)))
        suite.ok("⛔ along with what it started", not late.exists())
        released_said = release(one, "feature/t", tree, teardown=record)
        saw = ran.read_text().split("\n")
        suite.ok("a teardown that succeeds is followed by the removal, and the report says it ran",
                 "teardown ran" in released_said and not Path(tree).exists(), released_said)
        suite.ok("⛔ it was told which tree, and ran with the tree and the ref both standing",
                 saw[0] == os.path.realpath(Path(tmp)) + "/torn" and saw[1:3] == ["standing", "1"],
                 str(saw))
        suite.ok("from the main checkout", os.path.realpath(saw[3]) == os.path.realpath(one),
                 str(saw))
        ran.unlink()
        release(one, "feature/t", tree, teardown=record)
        suite.ok("a tree already gone has nothing to tear down", not ran.exists())

        take(one, "feature/u", tree)
        plain = release(one, "feature/u", tree)
        suite.ok("with none stated the release says what it always said",
                 "teardown" not in plain and not Path(tree).exists(), plain)

        # A teardown run from one of the repository's other trees still runs at the main checkout.
        other = str(Path(tmp) / "other")
        take(one, "feature/v", other)
        take(one, "feature/w", tree)
        release(other, "feature/w", tree, teardown=f"pwd > '{ran}'")
        suite.ok("whichever of the repository's trees asked",
                 os.path.realpath(ran.read_text().strip()) == os.path.realpath(one),
                 ran.read_text())

        # A session that enters while the teardown runs: planted by a process the teardown itself
        # leaves working in the tree, in a session of its own.
        take(one, "feature/z", tree)
        lingering = (
            f"cd '{tree}' && {shlex.quote(sys.executable)} -c "
            "'import os,time; os.fork() and os._exit(0); os.setsid(); time.sleep(30)'"
        )
        if foreign_occupants(tree) is not None:
            entered = _message(lambda: release(one, "feature/z", tree, teardown=lingering)) or ""
            suite.ok("⛔ occupancy is read again once the teardown is done",
                     "another session is working" in entered and Path(tree).exists()
                     and remote_ref_sha(one, "origin", "feature/z") is not None, entered)
            for pid, _command in foreign_occupants(tree) or []:
                os.kill(pid, signal.SIGKILL)

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "configured"), Path(tmp) / "ran"
        take(one, "feature/c", tree)
        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        call = ["release", "--repo-root", one, "--branch", "feature/c", "--tree", tree,
                "--skills-root", one]
        printed, complained = io.StringIO(), io.StringIO()
        stated.write_text("roots: [")
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ a configuration that does not resolve refuses the release",
                 code == 1 and "teardown is unknown" in complained.getvalue()
                 and Path(tree).exists(), complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", f"branch_model:\n  teardown: \"touch '{ran}'\"\n", 1))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ the command reads the configured teardown itself, no caller passing it",
                 code == 0 and ran.exists() and "teardown ran" in printed.getvalue(),
                 printed.getvalue() + complained.getvalue())
        stated.unlink()
        suite.ok("and a root stating no configuration is named, rather than read as no teardown",
                 stated_before_removal(one, one)[0] == BeforeRemoval()
                 and "no configuration" in stated_before_removal(one, one)[1])

    print("\na tree whose resource is up is kept:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "served"), Path(tmp) / "ran"
        take(one, "feature/r", tree)

        def whole() -> bool:
            return (Path(tree).exists() and _local_branch(one, "feature/r")
                    and remote_ref_sha(one, "origin", "feature/r") is not None)

        def refused_with(
            command: str, force: bool = False, seconds_left: Callable[[], float] | None = None
        ) -> str:
            return _message(lambda: release(
                one, "feature/r", tree, resource_up=command, force=force,
                seconds_left=seconds_left)) or ""

        said = refused_with("echo stack-a; echo stack-b")
        suite.ok("⛔ what is up keeps the tree and the claim whole, and every resource is named",
                 whole() and "still up" in said and "stack-a, stack-b" in said and tree in said,
                 said)
        said = refused_with("echo stack-a", force=True)
        suite.ok("⛔ which --force does not skip", whole() and "stack-a" in said, said)
        said = refused_with("echo the daemon is away >&2; exit 1")
        suite.ok("⛔ a check that fails is unanswered, which keeps the tree and says why",
                 whole() and "unanswered" in said and "exited 1" in said
                 and "the daemon is away" in said, said)
        said = refused_with("echo stack-a; exit 1")
        suite.ok("⛔ and so is one that printed before it failed",
                 whole() and "unanswered" in said and "stack-a" not in said, said)
        said = refused_with("a-command-nothing-provides")
        suite.ok("⛔ and one that does not exist", whole() and "unanswered" in said, said)
        said = refused_with(f"touch '{ran}'", seconds_left=lambda: 0.2)
        suite.ok("⛔ a check with no time left is not asked, and the tree is kept",
                 whole() and "was not asked" in said and not ran.exists(), said)
        # The child outlives its shell unless the whole group is stopped, so what it would write a
        # moment later is what says whether it was.
        began = time.monotonic()
        said = refused_with(f"(sleep 4; touch '{ran}') & wait", seconds_left=lambda: 1.0)
        suite.ok("⛔ one that does not answer in time is stopped, and the tree is kept",
                 whole() and "did not finish in 1s" in said and time.monotonic() - began < 4, said)
        time.sleep(max(0.0, 5 - (time.monotonic() - began)))
        suite.ok("⛔ along with what it started", not ran.exists())
        held_limit, began = RESOURCE_UP_SECONDS, time.monotonic()
        setattr(sys.modules[__name__], "RESOURCE_UP_SECONDS", 1)
        said = refused_with("sleep 8")
        setattr(sys.modules[__name__], "RESOURCE_UP_SECONDS", held_limit)
        suite.ok("⛔ the limit is the check's own where the caller states no bound",
                 whole() and "did not finish in 1s" in said and time.monotonic() - began < 8, said)
        # What the command can see is written down by the command.
        record = (
            f"(echo \"$MJOLNIR_TREE\"; test -d \"$MJOLNIR_TREE\" && echo standing; "
            f"git ls-remote --heads origin feature/r | grep -c feature/r; pwd) > '{ran}'; "
            "echo a warning >&2; echo"
        )
        said = release(one, "feature/r", tree, resource_up=record)
        saw = ran.read_text().split("\n")
        suite.ok("a check that names nothing lets the removal through, a warning beside it or not",
                 "no resource up" in said and not Path(tree).exists(), said)
        suite.ok("⛔ it was told which tree, and asked with the tree and the ref both standing",
                 saw[0] == os.path.realpath(tmp) + "/served" and saw[1:3] == ["standing", "1"],
                 str(saw))
        suite.ok("from the main checkout", os.path.realpath(saw[3]) == os.path.realpath(one),
                 str(saw))
        ran.unlink()
        release(one, "feature/r", tree, resource_up=record)
        suite.ok("a tree already gone is not asked about", not ran.exists())

        import enforce  # noqa: PLC0415 -- the lease store's one implementation

        enforce.SHARED_BASE = Path(tmp) / "shared-base"
        enforce.SHARED_BASE.mkdir()
        shared_at, shared_why = enforce.shared_store("a-daemon")
        assert shared_at is not None, shared_why
        held_there = shared_at
        foreign_tree = str(Path(tmp) / "another-repository")

        def released_holding(resource_up: str | None) -> tuple[str, list[str]]:
            """What a release of a tree holding a shared place said, and who holds one after."""
            for path in held_there.iterdir():
                path.unlink()
            take(one, "feature/g", tree)
            for key in (os.path.realpath(tree), foreign_tree):
                enforce.take({"name": "a-daemon", "cap": 5, "subject": "tree", "ttl": 600},
                             held_there, key, "s1", "run", True, 0, time.time())
            try:
                told = release(one, "feature/g", tree, resource_up=resource_up,
                               give_back=place_giver(one))
            except ClaimError as refusal:
                told = str(refusal)
            return told, sorted(str(lease.get("key"))
                                for _p, lease in enforce.live_leases(held_there, time.time()))

        said, holding = released_holding("true")
        suite.ok("⛔ a removed tree whose check printed nothing gives its shared place back, and "
                 "no other repository's",
                 holding == [foreign_tree] and "1 place(s) given back on a-daemon" in said,
                 f"{said} / {holding}")
        said, holding = released_holding(None)
        suite.ok("with no check stated nothing says the resource is down, so the place stays",
                 len(holding) == 2 and "given back" not in said, f"{said} / {holding}")
        said, holding = released_holding("echo stack-a")
        suite.ok("⛔ and a tree kept for what is up keeps its place", len(holding) == 2
                 and Path(tree).exists(), f"{said} / {holding}")
        release(one, "feature/g", tree)
        flag = Path(tmp) / "flag"
        flag.write_text("")
        take(one, "feature/x", tree)
        said = release(one, "feature/x", tree, teardown=f"rm '{flag}'",
                       resource_up=f"test ! -e '{flag}' || echo stack-a")
        suite.ok("⛔ it is asked after a teardown, so it reads what the teardown left",
                 "teardown ran, no resource up" in said and not Path(tree).exists(), said)
        take(one, "feature/y", tree)
        said = _message(lambda: release(
            one, "feature/y", tree, teardown="true", resource_up="echo stack-a")) or ""
        suite.ok("⛔ a teardown that succeeded and stopped nothing still keeps the tree",
                 "stack-a" in said and Path(tree).exists(), said)
        release(one, "feature/y", tree)
        take(one, "feature/s", tree)
        said = release(one, "feature/s", tree)
        suite.ok("with none stated the release says what it always said",
                 "resource" not in said and not Path(tree).exists(), said)
        other = str(Path(tmp) / "other")
        take(one, "feature/v", other)
        take(one, "feature/w", tree)
        release(other, "feature/w", tree, resource_up=f"pwd > '{ran}'")
        suite.ok("the main checkout it is, whichever of the repository's trees asked",
                 os.path.realpath(ran.read_text().strip()) == os.path.realpath(one),
                 ran.read_text())

    _hold_stack_left(suite)

    # `resources_listed`, the one reader of § 10's `resources_running`, in each of its shapes.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        lp, lu, lw = resources_listed(
            one, "printf 'served\\tstack-a\\n/abs/tree\\tstack-b\\n\\n'", 5)
        suite.ok("a listing names each tree with its resource, a relative path read against the "
                 "main checkout",
                 lw is None and not lu and lp == [
                     (os.path.realpath(os.path.join(one, "served")), "stack-a"),
                     (os.path.realpath("/abs/tree"), "stack-b")], str(lp))
        lp, lu, lw = resources_listed(one, "printf 'no tab here\\nt\\tstack-a\\n'", 5)
        suite.ok("a line naming no tree is returned unread, beside the lines that read",
                 lw is None and lu == ["no tab here"] and len(lp) == 1, f"{lp} {lu}")
        lp, lu, lw = resources_listed(
            one, "printf 't\\tstack-a\\n'; echo gone >&2; exit 2", 5)
        suite.ok("⛔ a listing that fails is unanswered, never nothing running",
                 not lp and lw is not None and "exited 2" in lw and "gone" in lw, str(lw))
        lp, lu, lw = resources_listed(one, "a-command-nothing-provides", 5)
        suite.ok("⛔ and so is one that cannot run", not lp and lw is not None, str(lw))
        lp, lu, lw = resources_listed(one, "sleep 5", 1)
        suite.ok("⛔ and one that does not answer in its bound",
                 not lp and lw is not None and "did not finish in 1s" in lw, str(lw))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "configured"), Path(tmp) / "ran"
        take(one, "feature/c", tree)
        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        call = ["release", "--repo-root", one, "--branch", "feature/c", "--tree", tree,
                "--skills-root", one]
        printed, complained = io.StringIO(), io.StringIO()
        stated.write_text("roots: [")
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ a configuration that does not resolve refuses the release",
                 code == 1 and "a resource check or a teardown is unknown" in complained.getvalue()
                 and Path(tree).exists(), complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", "branch_model:\n  resource_up: \"echo stack-c\"\n", 1))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ the command reads the configured check itself, no caller passing it",
                 code == 1 and "stack-c" in complained.getvalue() and Path(tree).exists(),
                 printed.getvalue() + complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", "branch_model:\n  resource_left: \"echo a-volume\"\n"
            "  resource_kept: [{ matches: \"^a-v\", why: \"the seed data\" }]\n", 1))
        suite.ok("⛔ what a stack leaves is read off the same configuration, its reasons included",
                 stated_before_removal(one, one)[0].left == StackLeft(
                     "echo a-volume", None, (("^a-v", "the seed data"),)),
                 str(stated_before_removal(one, one)))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["keep", "--repo-root", one, "--tree", tree, "--skills-root", one,
                         "--resource", "a-volume", "--why", "as asked"])
        suite.ok("and the choice to keep one is recorded from the command line",
                 code == 0 and kept_by_person(tree) == {"a-volume": "as asked"},
                 complained.getvalue())
        stated.write_text(example)
        suite.ok("a project stating none has none asked, and nothing is named as unread",
                 stated_before_removal(one, one) == (BeforeRemoval(), ""),
                 str(stated_before_removal(one, one)))
        stranger = str(Path(tmp) / "stranger")
        subprocess.run(["git", "init", "--quiet", stranger], check=True)
        suite.ok("⛔ a configuration about another repository is named as such",
                 "no code root in this repository" in stated_before_removal(one, stranger)[1])
        stated.unlink()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("and a root stating no configuration is named in what the release reports",
                 code == 0 and "no configuration at" in printed.getvalue(), printed.getvalue())

    print("\nleaving the tree before removing it:")

    # ⛔ Both sides of the scope, because a guard that refuses everything and a guard that is dead
    # both report green from one side only. The red side is a release called from inside the tree;
    # the green side is the *same* release, same arguments, one directory up.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "standing")
        take(one, "feature/e", tree)
        (Path(tree) / "sub").mkdir()
        cwd_before = os.getcwd()
        try:
            os.chdir(tree)
            suite.ok("a process in the tree reads as standing in it", standing_in(tree))
            # ⛔ On the message, not on the fact of a refusal. The caller is also a live process
            # at or below the tree, so the sibling guard below would refuse here too -- and with
            # `standing_in` dead these three assertions passed on *its* refusal, proving nothing
            # about the arm they are named for. Measured while adding that guard.
            suite.ok("a release from inside the tree is refused, as the caller and not a sibling",
                     "standing in" in (_message(
                         lambda: release(one, "feature/e", tree)) or ""))
            # ⚠️ The refusal has to leave the claim whole: it runs before the ref deletion, so a
            # pass that meets it has lost nothing and can leave and re-run.
            suite.ok("and the refusal leaves the published ref alone",
                     remote_ref_sha(one, "origin", "feature/e") is not None)
            suite.ok("and leaves the tree standing", Path(tree).exists())
            suite.ok("--force does not cover standing in the tree",
                     _raises(lambda: release(one, "feature/e", tree, "origin", force=True)))
            os.chdir(Path(tree) / "sub")
            suite.ok("at or below, not equal: a subdirectory of the tree is inside it",
                     _raises(lambda: release(one, "feature/e", tree)))
        finally:
            # ⚠️ Restored before the green side rather than after the suite: the removal below
            # deletes this directory, and a cwd that no longer exists breaks every later section.
            os.chdir(cwd_before)
        suite.ok("a tree nobody is standing in reads as not stood in", not standing_in(tree))
        left = release(one, "feature/e", tree)
        suite.ok("and the same release from outside the tree proceeds",
                 not Path(tree).exists(), left)
        suite.ok("so leaving is what clears the refusal, and nothing else does",
                 remote_ref_sha(one, "origin", "feature/e") is None, left)

    print("\na tree a sibling session is working in:")

    # ⛔ A real second process, not a stubbed reading: the defect was that `release` consulted the
    # caller's cwd and nothing else, and only another live process proves the second reading is
    # wired. Both sides again -- occupied refuses, unoccupied proceeds.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "sibling")
        take(one, "feature/sib", tree)
        # ⛔ `start_new_session` is the whole point: without it the child shares this process's
        # session and is this run's own helper, which is the case below. A sibling is a separate
        # session, and only setsid makes the fixture one.
        sibling_proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=tree,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            occupancy = foreign_occupants(tree)
            seen_one = None if occupancy is None else (len(occupancy) > 0)
            if seen_one is None:
                # ⚠️ No open-file table here. That is the third answer, and it must refuse too --
                # which is the arm this branch asserts instead.
                suite.ok("unreadable is not idle: the release refuses rather than removing",
                         _raises(lambda: release(one, "feature/sib", tree)))
                suite.ok("and --force removes it regardless",
                         "ref deleted" in release(one, "feature/sib", tree, "origin", force=True))
            else:
                suite.ok("a sibling process in the tree is seen", seen_one is True)
                suite.ok("a release over a tree a sibling occupies is refused",
                         _raises(lambda: release(one, "feature/sib", tree)))
                suite.ok("and the refusal leaves the tree and the ref alone",
                         Path(tree).exists()
                         and remote_ref_sha(one, "origin", "feature/sib") is not None)
                suite.ok("⛔ the refusal says what forcing would cost, not just that it is refused",
                         "git does not track" in (_message(
                             lambda: release(one, "feature/sib", tree)) or ""))
                # ⛔ And *who*. The measured incident cost an `lsof` by hand to find out that the
                # occupant was a keep-awake helper and not a session; a refusal that cannot name
                # the occupant hands that cost to every reader.
                suite.ok("and names the occupant, so the reader need not run lsof themselves",
                         str(sibling_proc.pid) in (_message(
                             lambda: release(one, "feature/sib", tree)) or ""))
                suite.ok("--force does cover a sibling, unlike the caller's own tree",
                         "ref deleted" in release(one, "feature/sib", tree, "origin", force=True))
        finally:
            sibling_proc.kill()
            sibling_proc.wait()

    print("\nthis run's own helper holding the tree's directory:")

    # ⛔ The measured incident, planted: a `caffeinate` the harness started while the session was
    # in its tree still held that directory after the session left, and the release of a tree
    # nobody was in was refused. The fixture is the same shape -- a child of this process, with
    # NO `start_new_session`, so it shares this session exactly as that helper did.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "helper")
        take(one, "feature/helper", tree)
        helper = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=tree,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            suite.ok("the open-file table does see it, which is why cwd alone was not enough",
                     process_in(tree) is not False)
            helper_occupants = foreign_occupants(tree)
            if helper_occupants is None:
                suite.ok("no open-file table here, so the distinction cannot be made either way",
                         True, "lsof absent")
            else:
                suite.ok("⛔ but a helper sharing this session is not another session",
                         helper_occupants == [], str(helper_occupants))
                # ⚠️ Through `_message` rather than called directly: with the session test
                # planted out this refuses, and an uncaught refusal kills the suite before the
                # sections below it run -- a plant has to redden its own check, not the file.
                helper_refusal = _message(lambda: release(one, "feature/helper", tree))
                suite.ok("so the release proceeds with no force, which is the bug this fixes",
                         helper_refusal is None and not Path(tree).exists(), helper_refusal or "")
        finally:
            helper.kill()
            helper.wait()

    print("\nthe real topology: the caller in its own session, the helper in the run's:")

    # ⛔ The fixture above is a child of this process and shares its session, which is NOT the
    # shape the incident had -- and believing it was is how a fix shipped green and left the case
    # broken. Measured: the harness gives each command a session of its own, so the *caller* is
    # the odd one out and the helper sits with the harness that spawned it.
    #
    # So the roles are inverted into a child here. This process plays the harness; a helper is
    # started in this session with the tree as its directory; and the reading is taken from a
    # grandchild in a session of its own, which is what a command run by the harness is. The
    # helper is then in an *ancestor's* session from the reader's point of view, exactly as the
    # keep-awake process was.
    with tempfile.TemporaryDirectory() as tmp:
        run_tree = Path(tmp) / "run"
        run_tree.mkdir()
        helper = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=str(run_tree),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            probe = (
                "import sys; sys.path.insert(0, %r); import claim, os; "
                "print(os.getsid(0)); print(claim.foreign_occupants(%r))"
                % (str(Path(__file__).resolve().parent), str(run_tree))
            )
            ran_proc = subprocess.run(
                [sys.executable, "-c", probe],
                capture_output=True, text=True, start_new_session=True,
            )
            lines = ran_proc.stdout.splitlines()
            if len(lines) != 2:
                suite.ok("the probe in its own session could not be run, and says so",
                         False, ran_proc.stderr.strip() or ran_proc.stdout.strip())
            else:
                suite.ok("the reader really is in a session of its own, as a harness's call is",
                         lines[0].strip() != str(os.getsid(0)), f"{lines[0]} vs {os.getsid(0)}")
                suite.ok("⛔ and a helper in an ancestor's session is not another session",
                         lines[1].strip() in ("[]", "None"), lines[1])
        finally:
            helper.kill()
            helper.wait()

    # The green side: the same release, same arguments, with nobody in the tree.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "empty")
        take(one, "feature/nosib", tree)
        suite.ok("nobody in the tree reads as unoccupied", process_in(tree) is not True)
        quiet = release(one, "feature/nosib", tree)
        suite.ok("and an unoccupied tree is released with no force",
                 not Path(tree).exists(), quiet)

    print("\na helper's tree is not a work tree:")

    # ⛔ Both sides, and the red one with a real nested worktree rather than a stubbed scan:
    # `git worktree list` is what reported the helper's tree as the item's, so a fixture that
    # did not register one would be asserting against this file's own idea of the output.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)

        branch_here = git(one, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        suite.ok("the main checkout is a work tree, which is the `in_place` reading",
                 tree_for_branch(one, branch_here) is not None, branch_here)

        outside_tree = str(Path(tmp) / "wt" / "7")
        take(one, "feature/item-7", outside_tree)
        # ⚠️ Compared as real paths: the temporary directory is reached through a symlink on one
        # of the two platforms this runs on, and git reports the resolved path either way.
        found = tree_for_branch(one, "feature/item-7")
        suite.ok("a tree cut outside the checkout resolves under the fallback reading",
                 found is not None and os.path.realpath(found) == os.path.realpath(outside_tree),
                 str(found))
        release(one, "feature/item-7", outside_tree)

        # The measured shape: a harness cuts a tree per helper inside the checkout, and the
        # helper checks out the branch it was sent to read. ⛔ The directory is named nothing in
        # particular on purpose -- the reading is about nesting, and a fixture spelling out one
        # harness's path would put that harness's value in this file, which is what § 10 refuses
        # for the process case and the same value under a different spelling.
        nested = Path(one) / "helpers" / "one"
        nested.parent.mkdir(parents=True, exist_ok=True)
        git(one, "worktree", "add", str(nested), "-b", "feature/item-7", "HEAD")
        suite.ok("⛔ and under that same reading a tree nested below the checkout does not, "
                 "whoever cut it",
                 tree_for_branch(one, "feature/item-7") is None,
                 str(tree_for_branch(one, "feature/item-7")))
        # ⛔ The answer above has to come from the reading rather than from the tree being
        # invisible: a fixture whose worktree never registered would assert the same thing for
        # the wrong reason, and pass with the reading deleted. So the scan is read directly.
        listed = git(one, "worktree", "list", "--porcelain").stdout
        suite.ok("and the scan did carry it, so the reading is what withheld it",
                 os.path.realpath(str(nested)) in listed
                 and f"branch {REFS_PREFIX}feature/item-7" in listed, listed)
        # ⚠️ Through `_message` so a refusal reddens this check rather than killing the suite.
        said_or_none = _message(lambda: release(one, "feature/item-7"))
        suite.ok("so the release that removed it as the item's tree removes nothing",
                 nested.exists(), said_or_none or "")

    print("\nthe work tree is the configured directory, one level under it:")

    # ⛔ The placement § 10 states: `tree_dir` inside the checkout, one level under the harness's
    # own managed root, with that root also holding the trees a harness cuts for its helpers. The
    # fixture spells no harness's directory -- the leaf names below are this project's own -- and
    # every arm is a real registered worktree, because `git worktree list` is what misread them.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        managed = Path(one) / ".claude" / "worktrees"
        configured = managed / "items"
        item_tree = configured / "7-a-thing"
        item_tree.parent.mkdir(parents=True, exist_ok=True)
        take(one, "feature/item-7", str(item_tree))

        found = tree_for_branch(one, "feature/item-7", str(configured))
        suite.ok("⛔ a tree one level under the configured directory resolves, nested or not",
                 found is not None and os.path.realpath(found) == os.path.realpath(item_tree),
                 str(found))
        suite.ok("⚠️ and handed no directory the fallback answers nothing, which § 10 states",
                 tree_for_branch(one, "feature/item-7") is None,
                 str(tree_for_branch(one, "feature/item-7")))

        # A helper's tree at the managed root itself -- the directory `tree_dir` sits one level
        # below, which is the placement that made a location test possible at all.
        beside = managed / "helper-one"
        git(one, "worktree", "add", str(beside), "-b", "chore/helper-one", "HEAD")
        suite.ok("⛔ a tree at the managed root beside it is no work tree of this project's",
                 not a_work_tree(str(beside), one, str(configured)),
                 str(beside))

        # And a worktree registered *inside* a work tree, which is the other direction the same
        # comparison has to answer -- placed here rather than measured, the helper placement a
        # harness was observed taking being the one above.
        within = item_tree / ".claude" / "worktrees" / "helper-two"
        within.parent.mkdir(parents=True, exist_ok=True)
        git(one, "worktree", "add", str(within), "-b", "chore/helper-two", "HEAD")
        suite.ok("⛔ and one nested inside a work tree is not either, being a level deeper",
                 not a_work_tree(str(within), one, str(configured)),
                 str(within))

        # ⛔ Each answer has to come from the reading rather than from an unregistered fixture:
        # the scan is read directly, as the nesting case above reads it.
        listed = git(one, "worktree", "list", "--porcelain").stdout
        suite.ok("and the scan carried all three, so the reading is what told them apart",
                 all(os.path.realpath(str(p)) in listed for p in (item_tree, beside, within)),
                 listed)

        # ⛔ The guard this feeds, both ways round: a claim that is neither landed nor held in a
        # tree *here* is a person's call, and with the directory withheld every nested tree reads
        # that way -- which turns the ordinary release of one's own unlanded claim into the
        # override § 10 reserves for breaking somebody else's.
        # ⚠️ The named tree is a directory that does **not** hold the branch, so the arm below it
        # cannot answer and this stays the withheld-directory case.
        elsewhere_path = Path(one) / "not-the-tree"
        elsewhere_path.mkdir()
        elsewhere_refusal = _message(lambda: release(one, "feature/item-7", str(elsewhere_path)))
        suite.ok("⛔ so the release of an unlanded claim is refused where the directory is withheld",
                 elsewhere_refusal is not None and item_tree.exists(), elsewhere_refusal or "")
        # ⛔ A named tree read against the branch answers the same question, which is what a
        # project whose trees were cut under an older directory has — and a tree that does not
        # hold the branch, above, is still refused.
        by_name = _message(lambda: release(one, "feature/item-7", str(item_tree)))
        suite.ok("while a named tree that does hold the branch is evidence the claim is held here",
                 by_name is None and not item_tree.exists(), by_name or "")

        # And the configured directory on its own, with no tree named at all.
        second = configured / "8-another"
        take(one, "feature/item-8", str(second))
        quiet_refusal = _message(lambda: release(one, "feature/item-8", tree_dir=str(configured)))
        suite.ok("and the directory alone resolves the tree, with no override spent",
                 quiet_refusal is None and not second.exists(), quiet_refusal or "")

        # ⛔ The branch namespace is per repository and a name is a string. ⚠️ Reproduced while
        # reviewing this reading rather than predicted: an unrelated repository with a branch of
        # the same name checked out answered *held here*, which releases a claim with no override
        # at all.
        third = configured / "9-third"
        take(one, "feature/item-9", str(third))
        stranger_repo = Path(tmp) / "stranger"
        stranger_repo.mkdir()
        git(stranger_repo, "init", "--quiet", "-b", "main")
        for key, value in (("user.email", "s"), ("user.name", "S")):
            git(stranger_repo, "config", key, value)
        (stranger_repo / "f.txt").write_text("x\n")
        git(stranger_repo, "add", "f.txt")
        git(stranger_repo, "commit", "--quiet", "-m", "one")
        git(stranger_repo, "checkout", "--quiet", "-b", "feature/item-9")
        suite.ok("⛔ another repository's tree holding the same branch name is not this claim's",
                 not tree_holds(one, str(stranger_repo), "feature/item-9"), str(stranger_repo))
        foreign = _message(lambda: release(one, "feature/item-9", str(stranger_repo)))
        suite.ok("so a release naming it is refused rather than taking the claim unopposed",
                 foreign is not None and third.exists(), foreign or "")
        suite.ok("while this repository's own tree, named, still answers",
                 tree_holds(one, str(third), "feature/item-9"), str(third))

    print("\nreleasing somebody else's live claim:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/s", t1)
        # Make it live in the way another machine can see: commits of its own.
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1, "config", key, value)
        (Path(t1) / "work.txt").write_text("work\n")
        git(t1, "add", "work.txt")
        git(t1, "commit", "--quiet", "-m", "work")
        git(t1, "push", "--quiet", "origin", "feature/s")

        # Plant: `force` on, which is what the command does without the guard -- the live claim
        # goes, from a clone that never held it.
        release(two, "feature/s", None, "origin", force=True)
        suite.ok(
            "with force a live claim held elsewhere is deleted (so the guard is what holds it)",
            remote_ref_sha(two, "origin", "feature/s") is None,
        )

        # And the rule: the same call without force is refused.
        take(one, "feature/s2", str(Path(tmp) / "t3"))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(str(Path(tmp) / "t3"), "config", key, value)
        (Path(tmp) / "t3" / "work.txt").write_text("work\n")
        git(str(Path(tmp) / "t3"), "add", "work.txt")
        git(str(Path(tmp) / "t3"), "commit", "--quiet", "-m", "work")
        git(str(Path(tmp) / "t3"), "push", "--quiet", "origin", "feature/s2")
        refusal = ""
        try:
            release(two, "feature/s2", None, "origin")
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok("a live claim held elsewhere is refused instead", "refused" in refusal, refusal)
        suite.ok("and says it is a person's call", "person's call" in refusal, refusal)
        suite.ok("and the claim survives the refusal",
                 remote_ref_sha(two, "origin", "feature/s2") is not None)

        # ⛔ The orphan case, which a guard keyed on `live` left open: a claim taken a minute ago
        # has no commits and no tree anywhere but its own clone, so from here it reads as an
        # orphaned candidate -- and releasing it would be one session ending another's claim.
        take(one, "feature/s3", str(Path(tmp) / "t4"))
        orphan_refusal = ""
        try:
            release(two, "feature/s3", None, "origin")
        except ClaimError as exc:
            orphan_refusal = str(exc)
        suite.ok(
            "a fresh claim held elsewhere is refused too, not only a live one",
            "refused" in orphan_refusal,
            orphan_refusal,
        )
        suite.ok("and that claim survives as well",
                 remote_ref_sha(two, "origin", "feature/s3") is not None)
        suite.ok("while the clone that holds the tree releases it with no force",
                 "ref deleted" in release(one, "feature/s2", str(Path(tmp) / "t3")))

    print("\na claim whose work has landed:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1_path = Path(tmp) / "t1"
        take(one, "feature/91-merged", str(t1_path))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1_path, "config", key, value)
        (t1_path / "work.txt").write_text("work\n")
        git(t1_path, "add", "work.txt")
        git(t1_path, "commit", "--quiet", "-m", "work")
        git(t1_path, "push", "--quiet", "origin", "feature/91-merged")

        before_status = status(two, "feature/91-merged")
        suite.ok(
            "before the merge it reads live",
            before_status.liveness is not None and before_status.liveness.live,
            before_status.report(),
        )
        # ⛔ The regression the first attempt at this introduced: a ref just claimed points at
        # the integration tip, so it is an ancestor of it, and reading ancestry as *landed* made
        # every fresh claim read as spent -- releasable with no override, by anyone.
        take(one, "feature/fresh", str(Path(tmp) / "tf"))
        fresh = status(two, "feature/fresh")
        suite.ok(
            "a claim with no work of its own does NOT read as landed",
            fresh.liveness is not None and not fresh.liveness.landed,
            fresh.report(),
        )

        # The squash merge, which is what rewrites the hashes: a new commit on the integration
        # branch carrying the ref's content, and the ref's own commit reachable from nothing.
        git(two, "fetch", "--quiet", "origin", "feature/91-merged")
        git(two, "checkout", "--quiet", "main")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "--quiet", "-m", "squashed")
        git(two, "push", "--quiet", "origin", "main")

        after = status(two, "feature/91-merged")
        suite.ok(
            "after a squash merge it reads landed, not live",
            after.liveness is not None and after.liveness.landed,
            after.report(),
        )
        suite.ok(
            "and it is not an ancestor of the integration branch, which is why the hash test alone was wrong",
            git(two, "merge-base", "--is-ancestor",
                remote_ref_sha(two, "origin", "feature/91-merged") or "", "main",
                check=False).returncode == 1,
        )
        suite.ok("the report says the claim is spent", "landed:" in after.report(), after.report())

        # ⛔ What makes `--keep-ref` affordable, asserted rather than argued. Under § 2's
        # `delete_branch: never` the branch stays on the host, so this is the state the option
        # leaves behind: a ref standing on an item the loop still has to be able to claim again.
        # ⛔ A landed claim is the only state this is testable in, which is why the arms are here
        # and not beside the other release arms.
        kept = release(two, "feature/91-merged", None, "origin", keep_ref=True)
        suite.ok("--keep-ref reports the ref kept rather than deleted", "ref kept" in kept, kept)
        suite.ok(
            "and the ref really is still standing, so the arm is not reading its own report",
            remote_ref_sha(two, "origin", "feature/91-merged") is not None,
        )
        # ⛔ The item question and not the name question, and the difference is the whole of what
        # this option costs. `status_for_item` reads a landed ref as claiming nothing, so the work
        # item is takeable again with the ref still standing. ⚠️ `claim_free` is keyed on one
        # *name* and answers *taken* for as long as a ref of that name exists — which is the true
        # answer to the question it was asked, and the arm below holds it rather than hiding it.
        kept_item = status_for_item(two, "91")
        suite.ok(
            "⛔ and the work item is free regardless, the landed ref claiming nothing",
            not kept_item.contending(),
            kept_item.report(),
        )
        suite.ok(
            "while the name question still answers taken, the ref being there",
            not claim_free(two, "feature/91-merged")[0],
            claim_free(two, "feature/91-merged")[1],
        )
        # ⛔ The control, without which the item arm above is consistent with `--keep-ref` freeing
        # an item by itself: a ref on a claim that has NOT landed still holds its item, so the
        # reading above belongs to the landing and not to this option.
        suite.ok(
            "while a ref on a claim that has not landed still holds its item",
            not claim_free(two, "feature/fresh")[0],
            claim_free(two, "feature/fresh")[1],
        )
        suite.ok(
            "and releasing it needs no override",
            "ref deleted" in release(two, "feature/91-merged", None, "origin"),
        )

        # ⛔ **The ref is now gone from the host and the branch is still landed**, which is § 2's
        # `delete_branch: host` state reached deliberately: the release above deleted the ref, and
        # `two` still has the local branch. ⚠️ Asserted here rather than in the consumer that
        # needed it, because the reading is this module's -- a consumer holding it would be the
        # second statement this whole file exists not to be.
        # ⚠️ Read from `one`, which is the clone that holds the local branch and its tree: the
        # release above ran in `two`, which never had either, so this is the state a project whose
        # host deletes the ref on merge is left standing in. The integration branch is stated
        # because `one`'s own `main` has not moved since the squash was pushed from `two`.
        git(one, "fetch", "--quiet", "origin")
        suite.ok(
            "a ref the host no longer carries is free, the claim being the ref",
            not status(one, "feature/91-merged", "origin", "origin/main").taken,
        )
        gone = status(one, "feature/91-merged", "origin", "origin/main")
        suite.ok(
            "⛔ and it still reads landed, from the branch on this machine",
            gone.liveness is not None and gone.liveness.landed,
            gone.report(),
        )
        suite.ok(
            "and reports the commit the reading was taken on, so a tree can be compared to it",
            gone.ref_sha is not None
            and gone.ref_sha
            == git(one, "rev-parse", "refs/heads/feature/91-merged").stdout.strip(),
            str(gone.ref_sha),
        )
        suite.ok(
            "and says both facts, a free claim and a landed branch being different questions",
            "free:" in gone.report() and "landed:" in gone.report(),
            gone.report(),
        )
        # ⛔ The control: a name this machine has never had reads free with no landed reading at
        # all, so the arm above belongs to the local branch rather than to the ref's absence.
        never = status(one, "feature/never-existed", "origin", "origin/main")
        suite.ok(
            "while a branch this machine does not have has no landed reading either",
            not never.taken and never.liveness is None,
            never.report(),
        )

    print("\nthe directory a removal is refused against is the caller's to state:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "stated")
        take(one, "feature/92-stated", tree)
        # ⛔ A carrier acting for a session rather than for itself is handed that session's
        # directory: a hook runs in a process of its own, and the directory that must not be
        # removed is the session's. ⚠️ Both answers, so the parameter is not merely accepted.
        suite.ok(
            "the directory handed in is what the reading answers about",
            standing_in(tree, here=tree) is True
            and standing_in(tree, here=str(Path(tmp))) is False,
        )
        suite.ok(
            "and with none handed in it is this process's own, which is the caller-is-itself case",
            standing_in(tree) is False and standing_in(os.getcwd()) is True,
        )
        suite.ok(
            "⛔ and a release refused on the stated directory names the tree and the remedy",
            "Leave the tree" in (_message(
                lambda: release(one, "feature/92-stated", tree, "origin", here=tree)) or ""),
            _message(lambda: release(one, "feature/92-stated", tree, "origin", here=tree)) or "",
        )

    print("\nthe integration branch, derived rather than named:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        suite.ok("it is derived from the remote's own default",
                 integration_branch(one, "origin") == "main")
        suite.ok("an explicit value overrides the derivation",
                 integration_branch(one, "origin", "release") == "release")
        # A root with a remote that advertises nothing and no local branch of its own: the one
        # state where a guess would be a claim cut from the wrong base.
        orphanage = Path(tmp) / "no-default"
        subprocess.run(["git", "init", "--quiet", "--bare", str(orphanage)], check=True)
        blank = Path(tmp) / "blank"
        # Empty on purpose -- a remote advertising nothing is the state under test -- so git's
        # warning about it is noise here too, and captured for the same reason as the seed's.
        blanked = subprocess.run(
            ["git", "clone", "--quiet", str(orphanage), str(blank)], capture_output=True, text=True
        )
        if blanked.returncode != 0:
            raise ClaimError(f"the fixture's blank clone failed: {blanked.stderr.strip()}")
        git(blank, "checkout", "--quiet", "--detach", check=False)
        derived = None
        try:
            derived = integration_branch(blank, "origin")
        except ClaimError as exc:
            derived = str(exc)
        suite.ok("and where it cannot be derived the caller is told, not given a guess",
                 "could not be derived" in (derived or ""), str(derived))

    print("\nliveness reads a session below the tree's own root:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        t1_dir = Path(tmp) / "t1"
        take(one, "feature/deep", str(t1_dir))
        deep = t1_dir / "a" / "b"
        deep.mkdir(parents=True)
        # A real process, working two directories below the tree root. Filtering the open-file
        # table by the tree's own path would not match this cwd, which is the false negative the
        # prefix comparison exists for: an actively worked claim reading as an orphan.
        occupant_proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=str(deep),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            occupied_now = process_in(str(t1_dir))
            if occupied_now is None:
                suite.ok("the open-file table is unreadable here, and that is reported as such",
                         True, "lsof absent: the arm reports unestablished rather than idle")
            else:
                suite.ok("a process below the tree root reads as occupying it", occupied_now is True)
        finally:
            occupant_proc.kill()
            occupant_proc.wait()

    print("\nthe derived absent case:")

    with tempfile.TemporaryDirectory() as tmp:
        solo = Path(tmp) / "solo"
        subprocess.run(["git", "init", "--quiet", str(solo)], check=True)
        for key, value in (("user.email", "solo"), ("user.name", "Solo")):
            git(solo, "config", key, value)
        (solo / "README.md").write_text("solo\n")
        git(solo, "add", "README.md")
        git(solo, "commit", "--quiet", "-m", "seed")
        git(solo, "branch", "-M", "main")

        out = take(solo, "feature/local", str(Path(tmp) / "lt"))
        suite.ok("a root with no remote claims locally and says so", "local-only" in out, out)
        suite.ok("and the local claim still refuses a second start",
                 not claim_free(solo, "feature/local")[0])
        suite.ok("and a second start is refused by git itself",
                 _refuses(solo, "feature/local", str(Path(tmp) / "lt2")))

    print("\nthe branch a claim is cut from, as a role reaches it:")

    # ⛔ The `integration-branch` subcommand's own wiring, asserted through `main` rather than
    # through the function beside it: what § 10 and § 30 hand a role is the command line, and the
    # derivation was already covered while the only route to it was covered by nothing — the
    # parser and the dispatch were each deletable with this suite green. Found by review on the
    # change that needed the value, whose `destination: null` means this branch.
    with tempfile.TemporaryDirectory() as tmp:
        # ⚠️ The stack is held in a name rather than passed inline: `_bare_world` takes the
        # directory *object*, so an inline one is collected -- and its tree removed -- before the
        # call below runs. Measured here as an exit 1 with nothing printed.
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, with_remote, _ = _bare_world(stack)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = main(["integration-branch", "--repo-root", str(with_remote)])
        suite.ok(
            "the invocation prints the branch a claim is cut from",
            code == 0
            and printed.getvalue().strip() == integration_branch(with_remote, "origin"),
            f"exited {code} having printed {printed.getvalue()!r}",
        )

    print("\nthe branch a grouping value names is the base, where its grouping states a prefix:")

    # ⛔ Through `main`, with a configuration on disk, because that is the route a role reaches:
    # the composition is the reader's, and a suite handing the ref in would cover a function no
    # role calls. The local `release/x` is planted stale on purpose -- the defect this guards was
    # a claim cut weeks behind the branch the work lands on, and a fixture whose local branch
    # happened to be current could not tell the remote tip from it.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        git(two, "config", "user.email", "two")
        git(two, "config", "user.name", "Two")
        git(two, "checkout", "--quiet", "-b", "release/x")
        (Path(two) / "release.txt").write_text("x\n")
        git(two, "add", "release.txt")
        git(two, "commit", "--quiet", "-m", "release x")
        git(two, "push", "--quiet", "origin", "release/x")
        tip = git(two, "rev-parse", "HEAD").stdout.strip()
        main_tip = git(one, "rev-parse", "origin/main").stdout.strip()
        git(one, "branch", "release/x", "main")

        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        prefixed = '    ref_prefix: "release/"\n'
        if prefixed not in example:
            raise ClaimError("the fixture's example no longer states the grouping's ref_prefix")
        stated.write_text(example)
        trees_dir = str(Path(tmp) / "trees")

        this_module = sys.modules[__name__]

        def started(item: str, *extra: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            # ⛔ The fixture is a shipped example naming a real tracker, so the assignee write
            # `take` now performs is pointed at a tracker that assigns nothing and reaches no host.
            kept_loader = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"read_item": _free_item}))
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main([
                        "take", "--repo-root", one, "--branch-prefix", "feature", "--item", item,
                        "--title", "x", "--tree-dir", trees_dir, "--skills-root", one, *extra,
                    ])
            finally:
                setattr(this_module, "_load_tracker_port", kept_loader)
            return code, out.getvalue(), err.getvalue()

        def head_of(item: str) -> str:
            return git(Path(trees_dir) / f"{item}-x", "rev-parse", "HEAD", check=False).stdout.strip()

        def published_at(item: str) -> str:
            return git(origin, "rev-parse", "--verify", "--quiet", f"refs/heads/feature/{item}-x",
                       check=False).stdout.strip()

        code, out, err = started("7", "--grouping-value", "x")
        suite.ok("⛔ the tree is cut at the remote tip of the branch the grouping value names",
                 code == 0 and head_of("7") == tip, out + err)
        suite.ok("⛔ and the claim ref is published at that same tip", published_at("7") == tip,
                 published_at("7"))
        suite.ok("and the start says which branch it was cut from", "from `release/x`" in out, out)

        # ⛔ The landed reading of that claim, taken against the branch it was cut from. The work
        # is squash-landed on `release/x` and never reaches `main`, so a reading taken against the
        # remote's default sees commits beyond it and keeps the tree for ever.
        seven = Path(trees_dir) / "7-x"
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(one, "config", key, value)
        (seven / "seven.txt").write_text("the work\n")
        git(seven, "add", "seven.txt")
        git(seven, "commit", "--quiet", "-m", "the work")
        git(seven, "push", "--quiet", "--force", "origin", f"HEAD:{REFS_PREFIX}feature/7-x")
        git(two, "fetch", "--quiet", "origin")
        git(two, "merge", "--quiet", "--squash", "origin/feature/7-x")
        git(two, "commit", "--quiet", "-m", "the work, squashed onto release/x")
        git(two, "push", "--quiet", "origin", "release/x")

        suite.ok("⛔ the claim records the branch it was cut from beside its local branch",
                 recorded_base(one, "feature/7-x") == "release/x",
                 str(recorded_base(one, "feature/7-x")))
        held_status = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        suite.ok("⛔ a claim squash-landed on the branch it was cut from reads landed",
                 held_status.liveness is not None and held_status.liveness.landed, held_status.report())

        # The planted violation: the reading as it stood before, against the remote's default.
        def no_recorded_base(
            root: str | Path, branch: str, timeout: float | None = None
        ) -> str | None:
            return None

        kept_base = recorded_base
        setattr(this_module, "recorded_base", no_recorded_base)
        try:
            unrecorded = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        finally:
            setattr(this_module, "recorded_base", kept_base)
        suite.ok("and a reading taken against the remote's default is read as not landed",
                 unrecorded.liveness is not None and not unrecorded.liveness.landed,
                 unrecorded.report())

        # ⛔ A base that cannot be read keeps the claim, rather than falling back to the default or
        # to a stale tracking ref. The tracking ref is planted holding the landed work, so a
        # reading that compared against it would answer landed.
        record_base(one, "feature/7-x", "release/gone")
        git(one, "update-ref", "refs/remotes/origin/release/gone", "refs/remotes/origin/release/x")
        try:
            unread_status = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        finally:
            record_base(one, "feature/7-x", "release/x")
            git(one, "update-ref", "-d", "refs/remotes/origin/release/gone")
        suite.ok("⛔ a recorded base the remote cannot answer for reads not landed, and says why",
                 unread_status.liveness is not None and not unread_status.liveness.landed
                 and any("could not be read" in u and "release/gone" in u
                         for u in unread_status.liveness.unestablished),
                 unread_status.report())

        import prune  # noqa: PLC0415 -- the sweep imports this module, so it is read here

        def no_occupants(_path: str) -> list[tuple[int, str]]:
            return []

        swept = prune.sweep(one, [], "never", tree_dir=trees_dir, occupants=no_occupants,
                            only="feature/7-x")
        suite.ok("⛔ and the sweep reaps its tree",
                 [os.path.realpath(v.path) for v in swept.removed] == [os.path.realpath(seven)]
                 and not seven.exists(),
                 swept.report())
        suite.ok("and the record goes with the local branch, outliving no claim",
                 recorded_base(one, "feature/7-x") is None,
                 str(recorded_base(one, "feature/7-x")))

        # The planted violation: the derivation as it stood before, which never consulted the
        # grouping. The check above has to read it as wrong, or it holds nothing.
        def no_grouping_ref(
            skills_root: str | Path, value: str, grouping: str | None = None
        ) -> str | None:
            return None

        kept_ref = grouping_ref
        setattr(this_module, "grouping_ref", no_grouping_ref)
        try:
            started("70", "--grouping-value", "x")
        finally:
            setattr(this_module, "grouping_ref", kept_ref)
        suite.ok("and a derivation ignoring the grouping is read as the wrong base",
                 head_of("70") == main_tip != tip, head_of("70"))

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = main(["integration-branch", "--repo-root", one, "--skills-root", one,
                         "--grouping-value", "x"])
        suite.ok("⛔ the pull-request base a finishing role asks for is the same branch",
                 code == 0 and printed.getvalue().strip() == "release/x", printed.getvalue())

        code, out, err = started("9", "--grouping-value", "y")
        suite.ok("⛔ a grouping branch absent from the remote refuses, never falling back",
                 code == 1 and "`release/y`" in err and not published_at("9")
                 and not (Path(trees_dir) / "9-x").exists(), out + err)

        print("\n§ 4.8's `ref_absent: default`: a value with no branch on the remote takes the default:")
        stated.write_text(example.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        def based(*extra: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(["integration-branch", "--repo-root", one, "--skills-root", one,
                             *extra])
            return code, out.getvalue().strip(), err.getvalue()

        code, out, err = started("11", "--grouping-value", "y")
        suite.ok("⛔ a value whose branch the remote does not hold is cut from the default",
                 code == 0 and head_of("11") == main_tip, out + err)
        suite.ok("⛔ and the start names the absent ref and the default it took",
                 "`release/y` is absent on `origin`" in out and "default `main`" in out, out)
        # The squash landing above moved `release/x`, so its tip is read from the remote again.
        x_tip = git(origin, "rev-parse", "refs/heads/release/x").stdout.strip()
        code, out, err = started("12", "--grouping-value", "x")
        suite.ok("⛔ a value whose branch the remote holds is still cut from that branch",
                 code == 0 and head_of("12") == x_tip, out + err)
        x_code, x_base, _ = based("--grouping-value", "x")
        y_code, y_base, _ = based("--grouping-value", "y")
        suite.ok("⛔ the pull-request base follows each: the branch, or the default",
                 (x_code, x_base, y_code, y_base) == (0, "release/x", 0, "main"),
                 f"{x_code} {x_base} {y_code} {y_base}")

        # ⛔ Read on the remote, not in the clone: `one` never fetched `release/z`.
        git(two, "checkout", "--quiet", "-b", "release/z", "main")
        git(two, "push", "--quiet", "origin", "release/z")
        z_tip = git(two, "rev-parse", "HEAD").stdout.strip()
        code, out, err = started("13", "--grouping-value", "z")
        suite.ok("⛔ a branch on the remote this clone never fetched is still the base",
                 code == 0 and head_of("13") == z_tip
                 and recorded_base(one, "feature/13-x") == "release/z", out + err)

        # ⛔ A remote that cannot be read refuses, never taking the default.
        url = git(one, "remote", "get-url", "origin").stdout.strip()
        git(one, "remote", "set-url", "origin", str(Path(tmp) / "no-such-remote"))
        try:
            code, out, err = started("14", "--grouping-value", "y")
        finally:
            git(one, "remote", "set-url", "origin", url)
        suite.ok("⛔ a remote that could not be read refuses, cutting nothing",
                 code == 1 and "could not be read" in err and "`release/y`" in err
                 and not published_at("14") and not _local_branch(one, "feature/14-x")
                 and not (Path(trees_dir) / "14-x").exists(), out + err)

        print("\n§ 10: a later value started while an earlier open value has no branch either:")
        record_at = example.index("\n  record:\n")
        record_end = example.index("\n  revisit_when:", record_at)
        ordered = (
            example[:record_at]
            + '\n  record:\n    carrier: grouping\n    grouping: grouping\n    order: stated\n'
            + '    sequence: ["v1", "v2"]\n    dir: "<a directory outside every tree>"'
            + example[record_end:]
        )
        stated.write_text(ordered.replace(prefixed, prefixed + "    ref_absent: default\n", 1))
        code, out, err = started("15", "--grouping-value", "v2")
        suite.ok("⛔ starting v2 with v1 earlier and unbranched stops before any claim ref",
                 code == 1 and "'v1'" in err and "earlier than 'v2'" in err
                 and "--earlier-on-default" in err and not published_at("15")
                 and not (Path(trees_dir) / "15-x").exists(), out + err)
        suite.ok("and says the open values went unread where the tracker lists none",
                 "went unread" in err, err)
        code, out, err = started("16", "--grouping-value", "v2", "--earlier-on-default")
        suite.ok("⛔ the person's answer to go on takes the claim on the default",
                 code == 0 and head_of("16") == main_tip, out + err)
        code, out, err = started("17", "--grouping-value", "v1")
        suite.ok("the earliest value in the order is started with nothing to stop it",
                 code == 0 and head_of("17") == main_tip, out + err)
        private_at = ordered.index("\nprivate:\n")
        private_end = ordered.index("\nloop_exempt:", private_at)
        kept_private = (
            ordered[:private_at]
            + '\nprivate:\n  carrier: file\n  source: ".claude/mjolnir.private.yaml"\n'
            + "  keys:\n    - ordering.record.dir\n"
            + ordered[private_end:]
        ).replace('\n    dir: "<a directory outside every tree>"', "", 1)
        if '    dir: "<a directory outside every tree>"' in kept_private:
            raise ClaimError("the fixture's record no longer states the dir the case moves out")
        stated.write_text(kept_private.replace(prefixed, prefixed + "    ref_absent: default\n", 1))
        code, out, err = started("20", "--grouping-value", "v2")
        suite.ok("⛔ a record whose `dir` the private layer resolves reads its order, never a "
                 "refused block, and stops v2 on v1 the same way",
                 code == 1 and "'v1'" in err and "earlier than 'v2'" in err
                 and "--earlier-on-default" in err and "ConfigError" not in err
                 and not published_at("20") and not (Path(trees_dir) / "20-x").exists(),
                 out + err)
        stated.write_text(ordered.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        def only_v2_open(_configuration: config.Config, _grouping: str | None) -> list[str]:
            return ["v2"]

        kept_open = _open_values
        setattr(this_module, "_open_values", only_v2_open)
        try:
            code, out, err = started("18", "--grouping-value", "v2")
        finally:
            setattr(this_module, "_open_values", kept_open)
        suite.ok("⛔ an earlier value the tracker lists closed stops nothing",
                 code == 0 and head_of("18") == main_tip, out + err)
        print("\n§ 38: a start while a rules file at the base is over its ceiling:")
        import config as reader  # noqa: PLC0415 -- the fixture's own reading of the example
        import rules_files  # noqa: PLC0415 -- the reading `take` asks

        before_rules = stated.read_text()
        parsed = reader.as_block(reader._load_yaml(before_rules, "the fixture"))
        over_text = rules_files.OLD

        def ceiling(value: int | None) -> None:
            facet = reader.as_block(parsed["documents"])
            facet.pop("rules_files", None)
            if value is not None:
                facet["rules_files"] = {"ceiling": value}
            stated.write_text(reader._dump_yaml(parsed))

        def land_files(files: dict[str, str | None]) -> None:
            """Another clone lands `files` on the base, so this one's own copy of it is stale."""
            git(two, "fetch", "--quiet", "origin")
            git(two, "checkout", "--quiet", "-B", "main", "origin/main")
            for path, text in files.items():
                at = Path(two) / path
                at.parent.mkdir(parents=True, exist_ok=True)
                if text is not None:
                    at.write_text(text)
            git(two, "add", "-A")
            git(two, "commit", "--quiet", "-m", "a landing")
            git(two, "push", "--quiet", "origin", "main")

        def untouched(number: str) -> bool:
            return (not published_at(number) and not _local_branch(one, f"feature/{number}-x")
                    and not (Path(trees_dir) / f"{number}-x").exists())

        ceiling(900)
        code, out, err = started("30", "--rules-split")
        suite.ok("⛔ the split flag is refused while no rules file is over",
                 code == 1 and "Take the item without the flag" in err and untouched("30"),
                 out + err)
        code, out, err = started("31")
        held_before = code == 0
        land_files({"CLAUDE.md": over_text})
        code, out, err = started("32")
        suite.ok("⛔ over a stated ceiling the start is refused before any ref, tree or tracker "
                 "write, naming the file, its size, the ceiling, the sections and the route",
                 code == 1 and untouched("32") and all(part in err for part in (
                     "`CLAUDE.md`", str(len(over_text)), "900", "stated", "CLAUDE.md#build",
                     rules_files.SPLIT_FLAG, "next candidate")) and "assignee:" not in out,
                 out + err)
        suite.ok("⛔ an item claimed before the file grew reads as held, with its base, unstopped",
                 held_before and status(one, "feature/31-x").taken
                 and base_branch(one, "origin", "feature/31-x")[0] == "main", err)
        code, out, err = started("33", "--rules-split")
        suite.ok("⛔ the split itself is started over the ceiling, and its branch is marked",
                 code == 0 and bool(published_at("33")) and "this claim splits a file" in out
                 and git(one, "config", "--get",
                         f"branch.feature/33-x.{rules_files.MARK_KEY}").stdout.strip() == "true",
                 out + err)
        land_files({path: text for path, text in rules_files._split_of(over_text).items()})
        code, out, err = started("34")
        suite.ok("⛔ once the split has landed the next ordinary start is admitted, this "
                 "checkout's own base still holding the old file",
                 code == 0 and bool(published_at("34")), out + err)
        ceiling(None)
        default = rules_files._default_ceiling()
        land_files({"CLAUDE.md": "x" * (default + 1)})
        code, out, err = started("35")
        suite.ok("⛔ a project stating no ceiling is refused on the default, and told it is one",
                 code == 1 and untouched("35") and str(default) in err and "defaulted" in err,
                 out + err)
        ceiling(900)
        reader.as_block(parsed["documents"])["budget"] = {
            "chars_per_token": 1, "always_loaded": {
                "frontmatter": ["skills/*.md"], "rules": ["CLAUDE.md"], "commands": [],
                "tokens": 5}}
        stated.write_text(reader._dump_yaml(parsed))
        land_files({"CLAUDE.md": "short\n",
                "skills/a.md": "---\ndescription: " + "d" * 4000 + "\n---\n" + "b" * 9000})
        code, out, err = started("36")
        suite.ok("⛔ a total over `always_loaded.tokens` through frontmatter, and a long skill "
                 "body, refuse nothing", code == 0 and bool(published_at("36")), out + err)
        (Path(two) / "CLAUDE.md").write_bytes(b"\xff\xfe\xff")
        land_files({})
        code, out, err = started("37")
        suite.ok("⛔ a rules file that does not decode is said unread, and refuses no start",
                 code == 0 and bool(published_at("37")) and "went unread" in out, out + err)
        land_files({"CLAUDE.md": "short\n"})
        stated.write_text(before_rules)

        git(two, "checkout", "--quiet", "-b", "release/v1", "main")
        git(two, "push", "--quiet", "origin", "release/v1")
        code, out, err = started("19", "--grouping-value", "v2")
        suite.ok("⛔ and once v1 is branched, v2 is started on the default with no stop",
                 code == 0 and head_of("19") == main_tip, out + err)
        stated.write_text(example.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
            code = main(["release", "--repo-root", one, "--skills-root", one,
                         "--branch", "release/x"])
        suite.ok("⛔ a release pointed at a version's branch is refused, and the branch is kept",
                 code == 1 and bool(git(origin, "rev-parse", "--verify", "--quiet",
                                        "refs/heads/release/x", check=False).stdout.strip()),
                 printed.getvalue())

        # ⛔ The branch created mid-flight: claim 11 was cut from the default for `y`.
        git(two, "checkout", "--quiet", "-b", "release/y", "main")
        git(two, "push", "--quiet", "origin", "release/y")
        code, out, err = based("--grouping-value", "y", "--branch", "feature/11-x")
        suite.ok("⛔ a release branch created after the claim stops the base, naming both",
                 code == 1 and "`main`" in err and "`release/y`" in err
                 and "another checkout" in err, out + err)
        t_code, t_base, t_err = based("--grouping-value", "x", "--branch", "feature/12-x")
        suite.ok("and a claim cut from the branch it still derives passes",
                 (t_code, t_base) == (0, "release/x"), f"{t_code} {t_base} {t_err}")
        stated.write_text(example)

        code, out, err = started("10")
        suite.ok("an item handing no grouping value is cut from the remote's default",
                 code == 0 and head_of("10") == main_tip, out + err)
        suite.ok("⛔ and records no base, so its landed reading is taken as it always was",
                 recorded_base(one, "feature/10-x") is None, str(recorded_base(one, "feature/10-x")))

        # ⚠️ The example's corpus is read at the grouping's ref and so requires the prefix; the
        # project under test here states neither, which is the configuration the default arm is for.
        # A fit step reading that corpus is refused once no corpus is kept (§ 52), so it is skipped.
        corpus = example.index("\nspec_corpus:\n")
        unprefixed = (
            example[:corpus]
            + "\nspec_corpus:\n  carrier: none\n  absent_reason: a fixture keeping no corpus\n"
            + example[example.index("\nbuilt_check:", corpus):]
        ).replace("\n  corpus: read\n", "\n  corpus: skip\n", 1)
        stated.write_text(unprefixed.replace(prefixed, "", 1))
        code, out, err = started("8", "--grouping-value", "x")
        suite.ok("⛔ a grouping stating no ref_prefix keeps the remote's default",
                 code == 0 and head_of("8") == main_tip, out + err)
        suite.ok("⛔ and records no base either",
                 recorded_base(one, "feature/8-x") is None, str(recorded_base(one, "feature/8-x")))

    _hold_assignee(suite)
    _hold_status(suite)
    _hold_identifier(suite)
    _hold_person_route(suite)
    _hold_tracker_reading(suite)
    _hold_attempts(suite)
    _hold_throttled_reads(suite)

    print()
    if suite.failures:
        print(f"{suite.failures} check(s) failed.")
        return 1
    print("every check passed, each having been shown it can fail.")
    return 0


def _refuses(root: str | Path, branch: str, tree: str) -> bool:
    try:
        take(root, branch, tree)
    except ClaimError:
        return True
    return False


def _refuses_item(
    root: str, branch: str, tree: str, *, _item_precheck: bool = True, _item_postcheck: bool = True
) -> bool:
    """A refusal with one of the item guard's two arms planted away."""
    try:
        take(root, branch, tree, _item_precheck=_item_precheck, _item_postcheck=_item_postcheck)
    except ClaimError:
        return True
    return False


def _raises(call: Callable[[], object]) -> bool:
    try:
        call()
    except ClaimError:
        return True
    return False


def _message(call: Callable[[], object]) -> str | None:
    """The refusal's text, for an assertion about what a refusal *says* rather than that it fired.

    ⚠️ A guard that refuses without naming the cost is half a guard here: the sibling arm's whole
    remedy is a person deciding, and they cannot decide from the word "refused".
    """
    try:
        call()
    except ClaimError as exc:
        return str(exc)
    return None


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument; each subcommand sets its own."""

    self_test: bool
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
    parser.add_argument("--self-test", action="store_true", help="plant a violation per check, then hold the rule")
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
    if args.self_test:
        return self_test()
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

            wanted = args.item or holder.item_of(args.branch or "")
            if wanted:
                roots, unread_roots = claim_roots(args.repo_root, args.skills_root)
                answer = in_flight_answer(
                    roots, item=wanted, grouping_run=args.grouping_run, remote=args.remote,
                    tree_dir=args.tree_dir, unread=unread_roots,
                )
                if answer.kind == ITEM_HELD:
                    raise ClaimError(answer.text)
                if answer.kind == HELD_UNREAD:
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
                        args.branch or "", landed, keep_ref=False, skills_root=args.skills_root
                    )
                    raise ClaimError(f"{stopped}\n{line}") from stopped
                raise
            print(said + (f" {unread}." if unread else ""))
            # ⛔ A kept ref included: the tree is gone, and an entry left would read as a landing.
            given_up(args.repo_root, args.branch or "", landed)
            print(
                released_status_line(
                    args.branch or "", landed, keep_ref=args.keep_ref,
                    skills_root=args.skills_root,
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
