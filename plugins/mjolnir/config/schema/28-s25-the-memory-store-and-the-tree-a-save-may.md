## 25. The memory store, and the tree a save may refresh it from

```yaml
memory:
  carrier: path | derived | none             # required; absent_reason
  store: "<the one store — absolute, ~-relative, or relative to the skills root>"   # required_when: memory.carrier = path
  index: "<the one file inside the store that every session reads>"   # required_when: memory.carrier = path
  write_from: main_tree | any_tree   # required_when: memory.carrier = path; required_when: memory.carrier = derived
  absent_reason: "…"                         # required when carrier is none
```

The counterpart key to [§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)'s memory third
and [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)'s memory reading. That third
writes a store and that reading reads one; with no key naming it, a project running the third gets
it back as **unavailable** rather than as a third that ran.

This is a facet and not one of the axes, the shape [§ 11](14-s11-session-context.md#11-session-context)'s artifact store
has. The axes are independent of one another; this store is not — whether it moves under the role
at all is decided by `branch_model.kind` ([§ 10](13-s10-branch-model.md#10-branch-model)), and the rule below is read off
that key.

It is a store of its own, none of the others on this surface.
[§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) names the store a role boundary is crossed in —
a work plan, a progress file, read by the next role and then spent — and
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) the record a gate reads.
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session) keeps the plan a person stated for the next
session, which is their instruction about a session rather than a fact, and stands until they state
another. This one holds what **outlives the work entirely**. A fact written into the wrong one of
the four is either spent with the item or unreadable by the thing that needed it.

### The carrier and the third have to agree, in both directions

⛔ `carrier: none` and a `session.parts` list that omits the memory third are one statement made
twice, and the reader refuses every disagreement between them. A project that runs that third with
`carrier: none` leaves the role choosing a path of its own; a project stating a store the third
never runs has a path nothing writes, which reads like a store being kept current. That is
[§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)'s own shape between `parts` and
`carriers`, in both directions.

The agreement is a rule of the reader, not a `# required_when` marker. That marker compares one
key's value against a stated literal; the condition here is a **list's membership**, which no
comparison of that shape reaches — the division [§ The file itself](02-the-file-itself.md#the-file-itself) draws for
§§ 10, 11 and 12.

`carrier: none` is how *keeps no memory* is written, and it is a real configuration: a project that
runs the other two thirds states it with a reason, as a commit-third-only project states its `parts`
in § 23, and the reader reports it in `unavailable`.

⛔ No key under this block carries a default. A marked default is applied by creating whatever
blocks it needs to land in, so a default here would write this block into every project — including
the ones that state `carrier: none` with a reason, for whom it would write a key the rules below
refuse. `write_from` in particular decides whether work somebody did is written or refused, and a
project that inherited that silently would read its own store as current.

### Why a project cannot simply be told to write a path

⛔ The store's location is derived from the working directory, so a session in a tree gets a
different store. The index every session loads is absent there, and what a save writes lands where
the checkout will never read it. ⚠️ Nothing announces either half — the save reports success.

A checkout moved or renamed also derives a different store, with no tree involved, and the old one
is orphaned — [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#what-a-load-may-not-assume-survived) lists a moved checkout among what a load
must not assume survived.

A store outside the tree is outside `.gitignore` as well, so the argument that two copies of a thing
are safe when both are ignored does not reach it: these facts are neither committed nor ignored,
they are elsewhere. The measurements are in
[`docs/configuration-surface.md`](../../../../docs/configuration-surface/29-the-memory-store-is-derived-from-the.md#the-memory-store-is-derived-from-the-working-directory).

### The carriers, and what each of them closes

| `carrier` | what the procedure does | what that closes | what it leaves open |
|---|---|---|---|
| `path` | resolves `store`, writes the fact as a file under it, and appends the index line under a lock | one store from every tree, whatever the working directory would have derived; and an index that keeps concurrent entries | that the store the project states is the store the harness writes. Two stores held apart by nobody is the same defect one level out |
| `derived` | composes no path at all, and names the store as the harness's | nothing by construction. The refusal `write_from` carries below is the whole of what is closed here | the index's contention, the moved checkout, and the admission below left **unreachable** — three rather than two, each **reported** rather than closed |
| `none` | nothing: the memory third does not run, which `session.parts` states as well | the question: not a hazard closed but one the project does not have | what a later pass has to re-derive, which is the cost § 23 already prices for a project running fewer thirds |

⛔ `derived` is not an absence and is never reported as one. The facet is carried — by the harness —
and the procedure's whole part in it is to name that and refuse to guess. A role that composed the
derivation itself would be a second implementation of somebody else's rule: correct until that rule
changes, and then silently writing to a store nothing reads.

⛔ `store`, `index` and `write_from` are each refused under the carrier that cannot read them:
`store` and `index` under `derived`, because the procedure resolves nothing inside a store it must
not guess at, and all three under `none`, because nothing writes. A key naming a file nothing opens
reads as a store somebody pinned.

A `store` naming a folder the harness derived is reported, by
[§ 40](43-s40-the-record-a-projects-ordering-is-kept.md#a-directory-that-outlives-a-checkout-and-the-two-ways-one-goes-missing)'s rule.

### `write_from`, and the pair of outcomes a refusal is one half of

- **`main_tree`** — the third runs from the shared checkout alone. ⛔ Run from a tree it refuses,
  and the refusal is reported: it never writes the tree's own store, and it never passes in
  silence.
- **`any_tree`** — the third runs wherever the session is standing and writes the **configured**
  store rather than the one the working directory derives.
- ⛔ `derived` with `any_tree` is refused. Under a derived store, *wherever the session is standing*
  is a different store, so that pair is the hazard above written as a permission. A project that has
  made every tree's derived directory resolve to one store has made the store **pinnable**, so it
  names that path under `carrier: path` and every tree writes it ([the reasons](../../../../docs/configuration-surface/29-the-memory-store-is-derived-from-the.md#what-a-memory-step-rests-on)), and the refused
  pair is the other case: a project that has done nothing.
- ⛔ Either the one store was written or the third refused, and the reply names which
  ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)). A third that quietly wrote nothing reads
  exactly like one that wrote.
- Under a branch model that cuts no tree the key decides nothing, there being no second working
  directory to run from, and the reader says so rather than refusing it: the mode is the project's
  and may change. It is still written, so a project does not have to revisit it when it changes
  mode, which is the moment the hazard arrives.

### What may enter the store, and what a reader does with what is in it

⛔ Admission is at write time: an entry carries where the fact came from and what it rests on. A
store whose only policy is *the save writes it* has no admission at all;
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from) states the read-time half — a
recalled fact is checked or reported unchecked — and this is the half that makes that reachable:

- **Provenance**, so that a measured fact and a repeated one are told apart. A store that renders
  them identically is one where the second becomes the first by being read twice.
- **The premise**, so that a reader checks rather than restates. An entry that does not say what
  would falsify it obliges the reader to invent the check.
- The fields themselves are the carrier's and are written into no role's text —
  [§ 23](26-s23-session-bookkeeping--which-thirds-a.md#the-artifacts-form-is-the-carriers-not-the-roles)'s rule for the save artifact's form.
- The admission rule reaches the entry's shape and not its truth: that a fact states its provenance
  and its premise is decidable, and whether the premise still holds is read. Filtering a store that
  is already wrong at the point of reading it is reportedly where this fails, which is the argument
  for spending the rule at write time
  ([the reading](../../../../docs/configuration-surface/29-the-memory-store-is-derived-from-the.md#the-memory-store-is-derived-from-the-working-directory)).

⛔ The contents stay in the project. A memory store holds hosts, names and operational facts, and
none of that crosses into the toolkit: this facet carries a pointer and a shape — the boundary § 1
draws for a project's code and § 9 for its evidence.

### What a reader does with a store whose admission never ran

⛔ Under `carrier: derived` the admission is unreachable — the third thing this carrier leaves open.
The write-time rule above is held by the one command that places a fact in the store, and under a
derived carrier that command composes no path and writes nothing — so an entry such a store holds
went through none of the admission. The index's contention loses work somebody did and a moved
checkout orphans it; this one leaves a fact in the store unprovenanced and uncheckable while reading
exactly like a fact that carries both.

That is an expectation, never a claim about every entry in the store. Nothing stops an entry in the
form from being placed in such a store by hand, and one that is reads back whole — so the carrier's
report states what to *expect*, and ⛔ the reading answers per entry what that entry actually
states. A report asserting that no entry states either field is falsified by the reading itself.

The read-time half is written for the store a project in that position actually has, and each of
its rules fails in the direction that under-claims:

- ⛔ A fact stating no provenance reads as `repeated` and never as `measured`. *Measured* is a value
  an entry has to state. A reader gets two answers — what the entry **states**, and what it **reads
  as** — and the second is never better than the first.
- ⛔ A fact stating no premise is unchecked and is never reported current. There is nothing to read
  against the tree, so the check § 24 obliges is not takeable through the entry, and the reading
  reports the premise as **unstated**.
- The one foreign shape the carrier reads is read rather than refused, and whatever it does not
  carry is named: the reader is left with the fact **and** the knowledge that it is neither
  provenanced nor checkable. Which shape it is, is the carrier's — a store's own layout is the
  harness's fact, and the one measured here is recorded in
  [`docs/configuration-surface.md`](../../../../docs/configuration-surface/29-the-memory-store-is-derived-from-the.md#what-the-admission-costs-a-store-it-cannot-reach).
  ⛔ Anything outside it is refused: a file with no structure could be anything, and reading its
  whole text as a fact asserts a fact nobody wrote. A project whose store writes some other layout
  gets its entries refused rather than misread, and the reply says they were.
- ⛔ No key of a foreign shape is read as one of these fields — a mapping invented at read time
  would be the procedure guessing another tool's vocabulary, and the guess on offer is a subject
  label, which is not an evidence class. A document carrying the form's own fields inside such a
  shape is still read as stating none.

### The standing a recalled fact is reported under

⛔ Three standings, and the premise's answer comes from the reader, not from the entry: *current*
where the premise was checked and holds, **stale** where it was checked and does not, and
*unchecked* where nothing checked it. A fact whose premise has gone is reported **stale** and never
restated as current — [§ 24](27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)'s rule given
somewhere to land.

⛔ *Current* over an entry that states no premise is refused: there was nothing to check, so a reader
answering that it holds has asserted the fact rather than checked it.

The other half is deliberately *not* symmetric: stale over an entry stating no premise stands. A
reader who has found the fact wrong has found that out whatever the entry says; `stale` under-claims
where `current` over-claims, so refusing both would refuse the safe one for the unsafe one's reason.

What this reaches is which of the three was reported, not whether the answer is right: the premise
is read against the tree by a person or a role. These words are this section's and not only the
carrier's — the division [§ 23](26-s23-session-bookkeeping--which-thirds-a.md#the-artifacts-form-is-the-carriers-not-the-roles) draws the
*other* way for a save artifact's boundary set — because the rules above spend themselves on two of
these names outright. The carrier holds every one of its own spellings to this section's text, and
a value it performs and this prose does not name is a failure of its own suite.

### The index is the one file two sessions contend on

⛔ The per-fact files are safe under parallel trees and the index is not. Two sessions rarely write
the same fact, so the files do not collide; the index is the file **every** session reads, and two
concurrent rewrites of one file lose each other. So `index` names it, and a write to it is an
**append under a lock** rather than a read, an edit and a write back.

⚠️ Under `carrier: derived` that protection is unavailable and is reported as unavailable, the
store's own directory being the thing the procedure must not guess. Of the halves that arm leaves
open, this is the one that loses work somebody did.

⛔ `index` names a file inside the store and is refused where it reaches outside one — an absolute
path, or one that climbs out with `..`. An index somewhere else is a second store with one file in
it, pointed at by the key that was supposed to name the first one's. The same containment holds
the fact's own file name, which the role hands over and the procedure places: a role naming a path
rather than a file could write wherever it liked through this command.
