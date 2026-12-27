from __future__ import annotations

import re

# An item identifier this module can recover from a branch name on its own: a run of digits that
# is the whole of the last segment or is followed by a hyphen. ⛔ Deliberately narrow. A tracker
# whose identifiers carry their own hyphens cannot be parsed out of a slugged branch name without
# guessing where the identifier ends, and a guess here turns the by-item guard on for the wrong
# item -- so those projects state `--item` and the parse declines.
NUMERIC_ITEM = re.compile(r"^(\d+)(?:-|$)")

# An identifier a tracker qualifies with its project key, `<KEY>-<number>`, and the number in it.
KEYED_ITEM = re.compile(r"^[A-Za-z][A-Za-z0-9_]*-([1-9]\d*)$")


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
