## Publishing a release: the two writers, and the precondition that holds a target

The reasons behind
[`§ 33 → Publishing a grouping`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
and the two operations it rests on in
[`§ 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does):
what a release writes that is not an item.

### One act or two, decided by the writers rather than by the shape

Two. A version can be marked released by hand — the step is a link handed to a person — while the
items in that version are advanced programmatically in the same pass. One half's writer is a person
and the other's is the procedure, and a single operation cannot carry two writers: the surface
states a writer per status
([`§ 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer))
and a writer per grouping
([`§ 4.8`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s
`closed_by`), and folding the acts together would oblige one of those keys to be ignored. The
deploying role is the one that closes a grouping, and it asks as `deploy`.

### Which subset: one key, because the rest was already derived

§ 33 already derives the role an item is advanced *from* — the status immediately before `advances`
in § 4.2's order — and states the role it advances *to*. The one addition is which grouping a target
is scoped to: a name § 4.8 carries, or `none`.

`none` is not only the case of a project with no grouping. A project can plan in an iteration and
deploy what landed: its batch must not be narrowed by the time box, because an item whose code
shipped from an earlier column is in the deploy and not in the iteration. So a project that has a
grouping still writes `none` on a target not scoped to it.

### The precondition: a key, and the two shapes that make it one

The precondition is stated, not derived:
[`§ 33 → Publishing a grouping`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target).
The required role can coincide with the role the advance is made from: a release that may carry only
items a person has already accepted, or a live deploy that refuses to run while any item with
commits on the integration branch has not reached the staging-deployed state. Deriving it from
`advances` would look right on both, and would give every project with a ladder a precondition it
never ruled; a project whose statuses map no such role publishes as it does today.

The key changes the consequence, not the role.
[`§ 33 → The batch`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)'s
rule for an item outside the advance's role is *named and not advanced*, with the deploy going
ahead; this one holds the whole target and names every item short of the role, because a release is
a set and a person needs to know everything it is waiting on.

The procedure cannot produce the state: § 4.2 maps the role to a status written by the person who
ordered the work, or by a lower environment's own deploy. It is
[`§ 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
`answered_by` one state later.

Such a gate can have a hole: an item whose change is confined to a shared library may never reach
the earlier role, because no deployable service names it. So the bar is read over a reported set: an
item the answer could not place is reported unanswered, never short and never clear, since a release
held by an item nobody could place reads exactly like one held by nothing.

### Where the set comes from, and the two arms it has

The publishing set is the grouping's items where a target names one and the batch's own candidates
where it does not — the two arms at
[`§ 33 → Publishing a grouping`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target),
which is why the precondition is independent of the grouping key. The second arm is for a gate that
reads *items with commits on the integration branch*, on a project that plans in no grouping at all.

The batch stays the only source of candidates for the advance, as
[`§ 33 → The batch`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)
rules: the grouping narrows, and an item the grouping holds that the batch never named is reported,
not advanced. An unread grouping and an empty one are the same list, so the report carries which of
the two it was.

### What the trackers can actually do, which is where the absence is real

Reading a grouping's membership rides a query on every tracker that has one — a milestone's issue
listing, a board read filtered on a field's value, a bounded query on the field a project names — so
it is one of the two operations at
[`§ 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does).
Marking one released does not: a grouping held in a field's value is not an object anything can
close, and a board's iteration rolling over is a date passing rather than an act. So the set is
readable wherever a tracker's grouping has a query, and the mark only where the grouping is a native
object with a state of its own. No count is given here, for the reason at
[`schema.md § 3 → Who declares a capability`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#who-declares-a-capability):
each implementation declares what it does by implementing it.

Implementations that cannot mark one declare the mark absent rather than implementing it against an
iteration's dates or a label that cannot be closed;
[`schema.md § 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)
states what an absence does.

A carrier a given tracker has no object for is refused with the key named rather than reported
absent —
[`§ 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s rule
for a status word a tracker cannot hold. *This tracker cannot do it at all* takes § 3's fallback and
the run carries on; *this project wrote something this tracker has nowhere to put* stops with the
key.
