## The ordering record: the leg the route consumed and no leg produced

The closing-out role is this repository's own prototype promoted, and it is the one candidate so
far admitted to [`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop)'s closed
list rather than ruled a facet, on the test
[`schema.md § 36`](../../plugins/mjolnir/config/schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)
states.

| what the list's test asks | the answer for this candidate |
|---|---|
| does the **route** need a leg here? | **yes, and the gap is readable off the surface.** [`§ 12`](../../plugins/mjolnir/config/schema/15-s12-ordering.md#12-ordering) is read by the starting role to decide which item to offer, and no leg of the route wrote one. A route that consumes an ordering and never maintains it reads a stale answer on its first act |
| is the reason statable, and the same one every time? | **yes**: it is the leg after a batch lands, the same way filing is the leg before a gate. It is not *this thing has several copies* — the candidate has exactly one copy, in this repository |
| would a facet and a check do instead? | **no.** The pass makes **writes** that are judgement — which item goes where in an order — and § 38's own argument is that what a facet carries is a graph, a file set or a list that arrives already written as data. An order of work does not: nothing derives it |

The facet it needed came with it: what a project differs on is *where the order is kept*, and
that is [`schema.md § 40`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#40-the-record-a-projects-ordering-is-kept-in-and-what-brings-one-into-existence)
— a role on the list, with one block of configuration under it.

The de-duplication test is silent here. One copy does not rule a candidate out; the scope is what
decides, as § 36 states.

### What the prototype hardcoded, which is the facet

The prototype is an implementation under a carrier of its own, tracked in this repository's
own skills root — so already under the strictest naming rule here and free of a project's name. It
was not free of this project's own *shape*, and the four values it composed are what the facet had
to answer:

| what the prototype held | what it is now |
|---|---|
| a filename glob for the ordering document | `ordering.record.document` — **one** document and not a glob. The glob was there because the prototype could not be told the name, and it carried a refusal for *several matched* that the key makes unreachable |
| the directory, composed from a home directory and the working tree's own path | `ordering.record.dir`, marked `# private`. The composition was a second implementation of the harness's own rule, which is exactly what [`§ 25`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carriers-and-what-each-of-them-closes) forbids a role to do about the memory store |
| the baseline's filename, beside the document | **procedure, and deliberately not a key.** A key would let a project point the record and its baseline at different places, which reads as a pass that found no drift. Its *directory* is `ordering.record.dir`, which is why that key is required under the grouping carrier too — the baseline needs a place to stand whichever carrier the record is on |
| the row table's grammar — an integer label places, a non-integer retires | **procedure, and the `document` carrier's.** A project that could reword it is a project whose ordering the shared role cannot read, which is the whole of what the carrier is for |

The tiers an ordering may carry already came out of
[`§ 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority) through the shipped reader rather than a
constant, so that is not a key of this facet. The three that are deliberately not keys are stated
together at
[`§ 40 → The one directory`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#the-one-directory-why-it-is-marked-and-what-is-not-a-key-here).

### The second carrier came from the trackers rather than from this project

This repository runs on plain issues with no board, so the only carrier it can measure is a
document, and a facet read off it alone would have shipped a path key — the reading
[`§ 40 → The two carriers`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#the-two-carriers-and-the-one-thing-neither-of-them-is)
refuses. The grouping carrier is read off
[`§ 4.8`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into):
a tracker can hold a time box and a release scope as two fields, and keep the order of work in the
first of them.

That is why the record's `grouping` key is a *name* and not a flag. A project carrying two
groupings has one it orders work in and one it does not, so a carrier word alone would leave the
role choosing, invisibly on the item.

A third shape is carried by neither carrier
([`§ 40 → The two carriers`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#the-two-carriers-and-the-one-thing-neither-of-them-is)).
A board's order can be the position of a card in a list, written by whoever drags it: neither a
grouping nor a document, and nothing here reads or writes it. Such a project states
`ordering.carrier: command` with `ordering.record.carrier: none` — the one combination that shows
the two keys are different questions — and the shipped Trello example is written that way.

### Why `derived` is not one of the carriers, measured against the store that has it

[`§ 25`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)
carries a `derived` carrier for the memory store and this facet carries none. Under `derived` the
procedure composes no path and resolves nothing inside the store, and the memory facet survives
that because the harness itself does the reading. There is no second reader here: the closing-out
role has to open the document, so a derived carrier would state a store the role may not look
inside — and the prototype's answer to that was to guess the harness's layout, which is the defect.

### The private layer's absence is not a load-time refusal, measured

[`§ 28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold) states
that a `source` which does not open is refused, which might read as a clone without the untracked
file being unable to read its configuration at all. Measured, it is not: with this project's
private file moved aside, the whole mirrored gate set returns the same verdict on every check as
with it in place, and the reader itself loads and prints. The layer is held at load time for its
*shape* — the pointer, the list, the marks, the collision with a tracked value — and the values are
resolved where they are read.

The refusal moves to the role: a closing-out pass run on a machine with no private layer is
refused with the key named, the one place the absence can be reported to somebody who can fix it.
This repository carried `private.carrier: none` while every value it held could be committed; an
ordering document's directory is the first value here for which that is false.

### The two operations the port did not state

The prototype reached the host directly — one client call for the repository and two GraphQL
queries — and two of those reads and one write had no operation on
[`§ 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
closed list:

| what the pass needs | what answered it before | what answers it now |
|---|---|---|
| the open set and each item's tier | a GraphQL query over every issue | `search_items`, which already states both states and the fields |
| the whole relation graph | the same query's `blockedBy` edges | `read_blockers`, asked per item — the adapter is free to batch, and the **role** no longer names a tracker's word for the relation |
| the change that closed a landed item, and its commit | a second GraphQL query | **`read_closing_change`**, new: `link_for_close`'s own read after the fact |
| an ordering that does not exist yet, where it is a grouping | nothing — the prototype has no such arm | **`create_grouping`**, new: the one write about a grouping made before any item is in it, which is what [`§ 39 → An ordering that does not exist yet`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#an-ordering-that-does-not-exist-yet-and-the-one-act-that-is-the-persons) makes the bootstrap on that carrier. A new grouping under a stated order has its place recorded before it is open, by [`§ 40 → A new grouping`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#a-new-grouping-and-the-place-recorded-before-it-is-open) |

Neither new operation is implemented by every adapter
([`§ 3 → The operations`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)).
The closing-change read is implemented on both GitHub kinds, where an item *is* an issue on the
host that holds the change, and absent on the other two: a Trello card holds no reference to a
change in either direction, and what a Jira item shows is written by a code-host integration
somebody installed. The grouping create is implemented on plain issues alone, the milestone being
an object; everywhere else the grouping is a field's value, which nothing creates. The release mark
is not absent on that argument everywhere: where a Jira grouping's field holds versions, the value
names a version object, which `mark_grouping_released` marks by
[`schema.md § 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
rule for it.

### The prototype's own rule the promotion kept, and the one it had to make general

The prototype already left no audit trail — its carrier says the ordering document states what is
true now and that everything about a pass goes in the reply — and
[`§ 40 → What a pass may not do`](../../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#what-a-pass-may-not-do-whatever-the-carrier)
states that rule on the surface. No gate reaches a document outside every tree, which is why the
rule is written there.

The residue rule had to become general. The prototype's statement about another session's
half-made edit is about *the plan file*, which has no lock; on the grouping carrier the same
situation is two sessions writing one tracker. So the surface states the act and not the file —
reported, never repaired, with whose it is named — and the baseline makes the report possible on
either carrier, no tracker bumping an item's own modification time when a relation changes.
