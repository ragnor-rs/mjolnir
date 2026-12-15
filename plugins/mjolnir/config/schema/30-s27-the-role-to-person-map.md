## 27. The role-to-person map

```yaml
people:
  carrier: file | none         # required; absent_reason
  source: "<a path, relative to the skills root>"   # required_when: people.carrier = file
  key: handle | field | label  # required_when: people.carrier = file
  field: "…"                   # when key is field
  label_prefix: "who:"         # when key is label
  absent_reason: "…"           # required when carrier is none
  revisit_when: "…"
# procedure: current_user
```

Who holds a role on this project — whoever writes the code, whoever orders the work, whoever reads
a diff — so that [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `assignee_matches_role` has
something to compare against, and so that a role writing an assignee writes a person rather than
whoever happens to be running it.

⛔ The configuration carries a pointer and a shape, and never a value. The maps measured hold
personal names, handles and tracker member ids, and none of that may enter a toolkit several
projects share: an identity is a fact about somebody who did not agree to be named in it —
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#nothing-credential-shaped-leaves-for-a-surface-outside-the-project)'s reason arriving at a
different class of value. So `source` addresses the file the project already keeps its map in,
`key` says how to read an entry out of it, and nothing on this surface holds a name. A tree that
does not carry the file reads it from the main checkout, by
[§ 28's rule for an untracked file](31-s28-a-configured-value-a-repository-may-not.md#an-untracked-file-read-from-a-tree-that-does-not-carry-it).

Two places a person's name legitimately appears in a toolkit, and neither is this facet: a licence
names its copyright holder and a plugin manifest names its author, because the format requires it.
⛔ Everything else is this facet's, and the test is the shape rather than the string: a name beside
a *role* — `reviewer: <somebody>` — is the map, wherever it is written and whether it is live
configuration or a fixture.

**Four stores, one map, and each copy argues against being copied.** The survey found this fact in
four places across the projects — a sibling reference file, a project instructions file, a memory
index section and a memory fact — each stating its own justification: *two gates on one route that
each carry their own copy will disagree about the same card*, and *two records of who owns the work
that are allowed to disagree are worse than one*. So the facet points at the project's single copy
rather than restating a map here
([the measurement](../../../../docs/configuration-surface.md#the-role-to-person-map-four-stores-and-one-pointer)).

⛔ Never resolve a role through *who am I*. Asking the tracker, the host or the shell who the current
user is answers *who is running the role*, never *who holds it*. The two coincide while one person
runs everything, and the check silently becomes **assigned to whoever is asking** — green on every
item, the ones on the wrong person included. A role is a known identity, looked up. ⛔ So
`current_user` is procedure and no key turns it on: the marker above refuses a configuration that
writes one, wherever in the file it is written.

Writing an assignee and comparing one are different acts, and only the second is this facet's.
[§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `assign` records who *took* the item,
a fact about this run, legitimately the session's own identity where the project states no map.
`assignee_matches_role` asks who *holds* the role, which is a lookup. ⛔ Where the map answers, the
carrier that takes the claim writes the identity it resolved for the role the gate's
`assignee_matches_role` names, not the running user — otherwise it writes an assignee the gate is
configured to reject ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)).

**`key` is where the person is read from on an item**, so the comparison compares like with like.
`handle` is the tracker's own account identity — a login, an account id, a member id — read through
[§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s `read_item` as the person assigned.
`field` is a named field's value and `label` a prefixed axis in a flat label list — § 4.6's two
carriers reaching a different fact. ⛔ Those two need the field's name and the axis's prefix, for
§ 4.6's own reason: a reader matching a bare value picks up whatever else the project labels with
that word.

The second and third readings exist because a tracker that cannot assign still has a person on its
items: § 3 states `assign` as an absent-capable operation, and a project whose tracker carries no
assignee writes the person where it writes everything else. No example ships under either, every
tracker this surface has an adapter for being one that assigns — § 4.7's `title_prefix` situation —
and the reader's own suite holds the two readings.

**The file is read as a mapping of role to identity**, an entry being either the identity itself or
a block the identity is read out of under `key`. ⛔ The role names in it are the project's own and
this surface publishes none, so the reader looks up the role it was handed and interprets nothing
else in the file. ⛔ A role the map does not name is *unanswered* and never *nobody* —
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s rule in the direction that costs: the
permissive reading of a missing entry is every item passing.

⛔ One identity per role, and a collection is a stop rather than the text of one —
[§ 4.7](07-s4-work-item-facets.md#47-code-root)'s rule for a carrier an item holds one of. A role two people hold is two
roles as far as this facet is concerned, or a map this surface cannot resolve: rendering the
collection as its own text matches nobody on any tracker, so the comparison would answer *the person
is somebody else* about a map that may have named exactly the right people.

A project whose map lives in prose pays for a mapping beside it. All four measured stores are
documents, and a reader that parsed one would be guessing at a table's columns — so the pointer
addresses a mapping, and a project keeping the fact in prose writes one. `revisit_when` is where
that is recorded: a map the procedure cannot be pointed at in this shape at all is what would make
a command carrier the answer, as [§ 12](15-s12-ordering.md#12-ordering) already is for the ordering.

⛔ `carrier: none` is an answer and not a stop, and it is the one state in which
`assignee_matches_role` may not be configured: § 5 refuses that pair and quotes this facet's own
`absent_reason`, as it refuses `queue_position` against [§ 4.6](07-s4-work-item-facets.md#46-priority). The inverse does not
hold, unlike [§ 4.7](07-s4-work-item-facets.md#47-code-root)'s pair — a project may carry the map and configure no check,
the gate being one reader of the map rather than its purpose. A project carrying no map runs every
role that asks for no person unchanged; it loses the one check, reported in the absent list.
