## The role-to-person map, and why it is a pointer

The readiness library carried `assignee_matches_role` with no configured source for it to read, and
the gating role said so: presence and correspondence are two questions, and only the first was
answerable. What closed it is
[`schema.md § 27`](../../plugins/mjolnir/config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map).

Such a map can live in any of several kinds of store — a reference file, a project instructions
file, a memory index section, a memory fact. Copied into a skill, it goes wrong in the way every
copy does: two gates on one route that each carry their own copy will disagree about the same card,
and two records of who owns the work that are allowed to disagree are worse than one.

That is this toolkit's own founding argument, applied one level in: the thing being duplicated here
is not a rule but a fact about people.

### Why a pointer rather than a map

The maps hold personal names, handles and tracker member ids. None of that may enter a toolkit
several projects share, and the reason is not § 14's for a credential: an identity is a fact about
somebody who did not agree to be named in anybody's tooling. So the facet carries the pointer and
the shape, and the lookup is the shared reader's — one implementation rather than one per project.

Such stores are prose, and a reader that parsed one would be guessing at a table's columns, so a
project keeping the fact in a document writes a mapping beside it. A command carrier, as the
ordering facet has, is what `revisit_when` on this facet records; one parser is cheaper now than one
more configured command for every project that keeps its map as data already.

### The shortcut that is forbidden

Never resolve a role by asking who the current user is —
[`schema.md § 27`](../../plugins/mjolnir/config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map).
Asking the tracker answers *who is running the skill*, not *who holds the role*. The two coincide
exactly while one person runs everything, and the check then silently becomes *assigned to whoever
is asking*, green on every item including the ones on the wrong person.

The rule is therefore held in three places. The reader refuses `current_user` wherever a
configuration writes it, the sweep over the carrier roots refuses the spellings that ask, and the
reader's own suite writes a map with one identity in it and the shell with another and asserts the
answer is the map's. None of those reaches a role instructed in words to ask; what holds that is
§ 27 being the single statement of the rule.

The sweep's grammar has two failure directions: separating the two words on `[_-]?` refuses a
carrier describing the rule in English — *the current-user spelling* — and a lookbehind rejecting
the dash leaves `--current-user`, the one spelling that cannot be anything but code, unread. A
forbidding check about a rule is the one most likely to forbid the prose that states it; planting
the English form and watching it redden is what tests it.

Writing an assignee is a different act: recording who *took* an item is a fact about this run, so
the implementation behind `assign` may translate the running user's own spelling. The sweep is
scoped to the carrier roots for that reason, and the exemption is asserted on the green side.
