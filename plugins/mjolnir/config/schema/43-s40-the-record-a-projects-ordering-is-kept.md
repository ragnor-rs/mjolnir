## 40. The record a project's ordering is kept in, and what brings one into existence

```yaml
ordering:
  record:
    carrier: grouping | document | none    # required; absent_reason
    grouping: "<the § 4.8 grouping the order is kept in>"   # required_when: ordering.record.carrier = grouping
    dir: "<the directory outside every tree the baseline sits in>"   # required_when: ordering.record.carrier = grouping; required_when: ordering.record.carrier = document; private
    document: "<the document inside it, where the record is one>"   # required_when: ordering.record.carrier = document
    order: none | tracker | stated         # default: none
    sequence: []                           # required_when: ordering.record.order = stated
    absent_reason: "…"                     # required when carrier is none
    revisit_when: "…"
```

[§ 12](15-s12-ordering.md#12-ordering) states how an ordering is *read* and this section states where it is *kept*.
That key is a command whose output the procedure does not interpret, which is the whole of what a
role taking the next item needs; a role that brings the ordering back into agreement with the
backlog needs the record itself, and this section names it for the closing-out leg
[§ The loop](03-the-loop.md#the-loop) admits.

This is a facet and not one of the axes, the shape [§ 11](14-s11-session-context.md#11-session-context)'s artifact store and
[§ 25](28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)'s memory store already have:
whether the `document` carrier is reachable at all is decided by `branch_model.kind`
([§ 10](13-s10-branch-model.md#10-branch-model)) and by where the directory sits, and the rules below are read off those.

⛔ **This key is required of every project, so a configuration that does not state it is refused** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s own case: the absent form is stated here
and in every shipped example, and configurations outside this repository are refused until each
writes the key.

### The two carriers, and the one thing neither of them is

A tracker that plans in sets already holds the ordering, and a project whose tracker does not keeps
it in a document. Those are the two shapes and the carrier is which one a project is — never a
branch inside the procedure. The closing-out role names *the record*, and what a read or a write of
it means is the carrier's: the same pass that moves an item between rows on one project moves it
between groupings on another.

| `carrier` | where the ordering is | what brings one into existence |
|---|---|---|
| `grouping` | one of [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s groupings, named by `grouping` here — the tracker's own iteration, version or milestone | [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `create_grouping`, which is a **write through the port**. ⛔ Never a file beside the tracker: a grouping the tracker does not hold is one no `grouping_items` can read |
| `document` | the one document `dir` and `document` address, outside every tree | drafted by the role from the live state, **summarised, and written only on the person's approval** — the subsection below |
| `none` | nowhere here | nothing. ⚠️ Not a project with no order of work but one whose order is kept where this toolkit cannot see it, which `absent_reason` states |

`dir` is written under both of the first two and not only under `document`, the baseline being what
needs it, as the subsection after next states.

`grouping` names an entry § 4.8 carries, and the reader refuses a name that facet does not state —
including every name under `work_item.grouping.carrier: none`, which is a project ordering into a
grouping it has told the surface it does not have. It is the grouping's key and not its value: which
iteration is current is § 4.8's `current` question, so this key says *which grouping the order lives
in* and nothing about which one is open.

⛔ **Under this carrier, where `order` is `none`, the grouping's own value arrives on the role's
invocation, and a pass given none stops.** § 4.8 states that the `discoverable` read is the filing
role's alone, so that holds under either value of `current`: an order read off whichever grouping a
tracker answered with is wrong while every figure in the report is correct about the wrong set.

⛔ **A pass over one grouping, where `order` is `none`, judges that grouping's own items.** It
lists the open groupings through `open_groupings` and reads what each holds:

| a live item | in that pass |
|---|---|
| in the grouping named | placed, and its relations tested |
| in another open grouping | neither placed nor unplaced, and its relations not tested. The pass counts these items and leaves each to its own grouping's pass. ⚠️ Its blockers are still read, since an item here that blocks it has that relation on its read alone |
| in no open grouping | `UNPLACED`, a live item held only in a closed grouping included, closed groupings not being listed |

Where the listing went unread, nothing tells an item planned elsewhere from one planned nowhere, so
every item outside the grouping named stays in the pass as unplaced, and the report says why.

The baseline keeps one reading per grouping, under its value as the tracker spells it, and a stamp
writes its own reading alone. A later pass over any other grouping reads exactly what it would have
read without the stamp. Once a grouping has its own reading, what another grouping's reading
knows about an item is read too: an item replanned into it reads as from another grouping, never
as filed since, and a relation test answered there stays answered. A baseline written whole,
before it held one reading per grouping, mixes every grouping's items and is read for none. So is
a baseline kept one reading per grouping, by a pass that reads every grouping at once.

⛔ **Under this carrier a landed item in its grouping is not a finding.** A grouping keeps its closed
items as the record of what shipped in it, so asking for one to be taken out would erase that
record. Retiring a landed item is the `document` carrier's edit, where a row places work still to
do.

### The order between groupings, and what a pass over them reports

A grouping is a set, and § 4.8 states no order between two of them. A project that plans its
groupings in sequence states that order with `order`, and only under `carrier: grouping`. The reader
refuses the key, and `sequence`, under any other carrier.

| `order` | where the order between groupings comes from |
|---|---|
| `none` | nowhere. A pass reads the one grouping named on its invocation over that grouping's own items, as the subsection above states, and the ordering checks are reported unavailable. This is the reading where the key is absent |
| `tracker` | the tracker's own order, as [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `open_groupings` returns it (a version list's position, a milestone's due date). ⚠️ An open grouping with no place in that order leaves the order **unavailable**: the pass reports it as an edit to make, names the grouping and states no order. ⛔ A listing that went unread (the capability absent, a failed read, a shape the tracker keeps no order for, a listing cut by its bound) stops the pass, since the open groupings are what it reads |
| `stated` | `sequence`, the grouping values in the order they are taken, earliest first. ⛔ **The tracker's own order wins wherever it places every open grouping**, and any disagreement with `sequence` is reported as a conflict. A disagreement means the two order two open groupings differently, or `sequence` leaves out an open grouping the tracker places |

⛔ **The order is never a sort of the names.** It comes from the tracker or from `sequence`, and no
reading derives one. A new grouping's place is worked out once, by the subsection below, and is read
from `sequence` from then on.

Where an order is stated, a pass reads every grouping it knows of, takes no value on its invocation,
and refuses one. The groupings it knows of are the open ones and the ones `sequence` names. A closed
grouping comes before every open one and keeps its relative place in `sequence`. Every grouping is
named as the tracker spells it once read, so a value matched regardless of case is one grouping.

| what the pass finds | what it reports |
|---|---|
| a live blocker in a later grouping than the live item it blocks | `VIOLATION`, because the earlier grouping cannot finish |
| a live item in none of the groupings read | `UNPLACED`, with the scope stated. A grouping that is neither open nor named in `sequence` is not read, so under `tracker` a closed grouping never is |
| a live item in a closed grouping `sequence` names, and in no open one | its own finding |
| an open grouping the order does not place | reported, and its items are held in it rather than counted unplaced or dropped |
| a value in `sequence` the tracker does not hold | reported with the tracker's own answer. ⚠️ A tracker that answers an unknown value with an empty set cannot say so, so a value that holds nothing and is not listed open is reported as possibly not held |
| two live items with a relation inside one grouping | nothing. The order within a grouping is yield, and the relations' layers already state all there is to state there |

`--queue` prints the takeable items grouping by grouping in that order. Within a grouping it prints
them by identifier, which states no preference. It refuses where the order is unavailable or leaves
an open grouping out, since either would print items in an order nobody stated.

The drift compares each live item's grouping by the grouping's value, never by its position. A
grouping planned ahead of the others moves nothing, and neither does a grouping that closes and
stops being read.

The reader refuses `carrier: none` beside a mapped closing-out role, which is
[§ 25](28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carrier-and-the-third-have-to-agree-in-both-directions)'s shape between a carrier and
the third that writes it: a role whose whole subject is the record, mapped against a project that
states there is no record, is a role that will compose one. The other direction is
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s absent-leg case — a project
may keep this record by hand and map no role — so only one of the two pairs is refused,
and the refusal names both keys.

### The one directory, why it is marked, and what is not a key here

`dir` is required under *both* carriers because of the baseline. The drift a pass reports — what was
filed, what landed, and which relations were added or removed — is readable from nothing a tracker
holds: no tracker bumps an item's own modification time when an edge changes, so a query keyed on
that time cannot see one. A pass therefore compares against a baseline it wrote, and that baseline
needs a place to stand whichever carrier the record itself is on; a project whose order lives in a
grouping keeps the baseline alone there.

It carries the `# private` mark, because a file that outlives the work and sits in no tree is a path
on somebody's machine. [§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold) is what resolves it,
and the mark is the whole of what makes the key eligible for that layer — a project whose directory
it may commit simply writes it, the mark obliging nothing.

⛔ **The directory is outside every tree under `branch_model.kind: worktree`.** This is a different
lifetime from [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)'s store, which is crossed at a
role boundary and spent with the item; this one states the order of work nobody has started yet, so
a teardown that takes it takes the backlog's plan. ⚠️ **A directory under a system temp root does
not survive a reboot**, which § 11 states about its own store and which bites harder here
for the same reason.

Three things a project might expect to configure are not keys:

- **the baseline's own name.** It is derived from the record, under the carrier's own rule; a key
  would let a project point the record and its baseline at different places, which reads as a pass
  that found no drift.
- **the tiers an ordering is allowed to carry.** That is [§ 4.6](07-s4-work-item-facets.md#46-priority)'s `values`, read
  there and not restated: an item outside the set is named by the role and the role writes no
  priority on either carrier, a tier being importance and a place in the ordering being yield.
- **the document's own grammar** — what places an item, what retires a row. It is the `document`
  carrier's procedure, stated with the carrier's implementation, where the parser is.

### A directory that outlives a checkout, and the two ways one goes missing

⛔ **A configured directory that outlives a checkout is addressed by nothing a checkout decides.**
The agent harness keeps a store per project, in a folder whose name encodes the whole path of one
checkout, the account included — so a moved or renamed checkout, a tree, another account and another
machine each derive a different folder. The keys this binds are `ordering.record.dir`,
`memory.store` and `day_log.destination.out_dir`.

A value inside that store is reported, and not refused. The reader names the key, why the value goes
stale and what to write instead, beside what it reports as unavailable, where every role reads it. ⛔
**The report names the key and never the value**, by
[§ 28](31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold). A project whose memory is meant to be the
harness's own states [§ 25](28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)'s
`derived`, which is that fact without a path.

It is recognised and never composed, for the reason § 25 gives for composing no store:

| what is recognised | how |
|---|---|
| the form | the harness's configuration directory, its per-project store, and a folder named for an absolute path — a leading `-`, or a drive letter and two. ⚠️ Under any account's home, which is what reaches a value written on another machine |
| the harness's own root | anything inside that store, where the environment states a relocated configuration directory |

Both are asked of the value as written and of what it resolves to.

An absent directory and an absent document are two answers with two remedies. A directory that
is not there stops the pass under either carrier, naming the key and what it resolved to, and saying
that the record may exist elsewhere: the remedy is to check the value. A document absent from a
directory that is there is an ordering that does not exist yet, and the remedy is the bootstrap. A
directory that could not be asked about is neither, and stops as unestablished. Absence alone does
not refuse the bootstrap, a first adoption having no directory either: it says that the directory is
missing before it reports a layer, and creates nothing.

What [the asking step](63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)
offers for these keys is under `~` and named by the code host's repository, so it carries neither an
account nor a checkout's path. It is an offer and not a default: silence does not take it.

### An ordering that does not exist yet, and the one act that is the person's

⛔ **Bringing a project to its first ordering is this role's and nothing else's, and under the
`document` carrier the write waits for an approval.** The live set, the tiers and the graph's layers
are reported — a layer being what the relations already force — and then the ordering is summarised
and written once the person running the role has said so. A layer is not a place in the ordering:
the order *inside* one is yield, which nothing derives, so a role that wrote the document unasked
would be ordering the work on this toolkit's judgement — [§ 12](15-s12-ordering.md#12-ordering)'s own refusal.

⛔ **No existing ordering is overwritten.** A record that is already there is read and edited; the
bootstrap is refused where one exists, naming it — and the refusal is not itself a bootstrap: a run
taken from the wrong place can fail to find a record that exists.

Under `carrier: grouping` the same act is `create_grouping` and carries no approval of its own,
the grouping being a named set rather than an order of work: what goes *into* it is the role's
ordinary pass, and what the tracker holds about which is current is § 4.8's.

### A new grouping, and the place recorded before it is open

An open grouping the order leaves out stops `--queue` for every session. ⛔ So under `order: stated`
a grouping is opened through `close_out.py --create --in <value>`, which puts its place in
`sequence` first and only then opens it. A place given with `--before` or `--after` wins. Otherwise,
where the new value and every value of `sequence` are dotted numbers and `sequence` ascends, the
place is before the first greater one. Components are compared as numbers, the shorter value padded
with zeros.

| What the create meets | What it does |
|---|---|
| A place it can tell | Writes the value there, every other key and comment kept, then opens the grouping. The output says where it went and that the edit still has to land |
| No place it can tell: a name that is no such number, an order holding one or not ascending, an equal number | Exits 5, printing the question that asks where it goes. ⛔ It writes nothing and opens nothing |
| A linked work tree, the main checkout not placing the value yet | Writes the place in the tree and exits 6 without opening it, since the queue of every other session is read in the main checkout. The same command is run again once the edit has landed, or with the main checkout as `--root` |
| A value the order already places | Writes nothing, and opens the grouping or answers that the tracker holds it. A creation cut short is finished this way |
| `sequence` supplied by another file than the project's configuration | Refuses, naming where it comes from |
| A comment on or between the values of `sequence` | Refuses, quoting it, since the write would lose it. The person writes the place, and the same command then opens the grouping |

Under any other `order` it opens the grouping and writes no place.

### What a pass may not do, whatever the carrier

⛔ **A pass that finds nothing to change writes nothing**, including no record of having run. The
record states the order that is true now, which is [§ The loop → An artifact states what is true
now](03-the-loop.md#an-artifact-states-what-is-true-now)'s rule, and what is true of a *pass* goes in the reply
([§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)). The baseline is not an exception: it holds the
state the drift is measured from rather than an account of a pass.

⛔ **Another session's residue is reported and never repaired.** Two sessions share one backlog
([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item) being what they share a *claim* through) and the record has no
lock, so a pass that tidied a sibling's half-made edit would be resolving a disagreement only the
sibling can. The baseline above is what makes the report possible: what moved under the pass is a
fact about the record's own placements.

Whose the residue is cannot be established from the record, so it is reported as unestablished.
Neither carrier's record carries an author — a document outside every tree has none, and a grouping
a tracker holds says who changed an item and not who changed the order. So what is nameable is
*which* placements moved and never *who* moved them, and a report naming a session would be
[§ 27](30-s27-the-role-to-person-map.md#27-the-role-to-person-map)'s own substitution: an identity composed because one
was expected.

Every open item is in scope, whoever filed it. An item with no place in the ordering is unprocessed
whether this session filed it or not.
