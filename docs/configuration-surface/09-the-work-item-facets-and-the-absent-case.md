## The work-item facets, and the absent case

Issue type
([`schema.md § 4.1`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#41-type)), status
([`§ 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)),
estimate ([`§ 4.3`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#43-estimate)),
template ([`§ 4.4`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#44-template)),
priority ([`§ 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority)), code
root ([`§ 4.7`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#47-code-root)) and the
grouping a set of items is planned into
([`§ 4.8`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into))
are each per-project, and each can be carried by a different mechanism depending on the project.
Each but status has a real absent case of its own — which is where the schema's
absence-is-a-configuration rule comes from: a procedure that treats absence as an unset value fails
on a project that is correctly configured.

- **Type** — the carriers are a native field; a label convention; a bare label whose absence means
  the other value; and a prefixed label mapping onto a branch-type vocabulary. The branch prefix is
  a **function** of type whose range differs from project to project, and one type can resolve to
  one of two prefixes by whether a user can see the change.
- **Estimate** — the carriers are a board number field; a prefixed label in hours where each rung is
  the **top of a band**; a value on a card; a native field; and none. **A stated absence is the
  model for all of them**: it names the workflow the estimate comes from, why it does not apply, and
  the condition under which to revisit — a stated decision with a trigger, not an unset value.
- **Template** — where every filing role owns its own template, the roles diverge. The procedure
  genuinely reads sections: a project can define an item as ready to start only if it states an
  outcome, an acceptance check and the seam touched, and cross-check the type label against the
  template the body uses, because a mismatch surfaces later as a branch under the wrong prefix and a
  branch name is the thing nobody goes back and corrects. A project can also fail a free-prose
  description however clear, because the structure is what makes it checkable. Hence the
  semantic-section map in
  [`schema.md § 4.4`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#44-template).
- **Priority** — the carriers are a prefixed label, the tracker's own priority field, and none. A
  prefixed axis can put exactly one label on every item, or label the top tier alone and leave
  everything below it bare. A filing role that takes a priority with nowhere on the tracker to put
  it is the absent case with a working loop around it rather than a gap in one. Two projects on one
  tracker kind need not share a prefix, so a procedure matching a literal would read one project's
  axis and no other's.

- **Code root** — a project with more than one code repository ([reasoned in the sibling
  document](../build-surface/01-a-verdict-is-a-command-a-root-and-a.md#a-verdict-is-a-command-a-root-and-a-condition)) can easily **carry this
  fact nowhere**, and then no skill on the route drives the second one: that repository's branches,
  pull requests, dispatch and board moves are done by hand. What decides which repository a card
  belongs in is *whose code it is, never which track asked for it* — work one track needs can have
  all its code in a repository that track does not own. A label for whose need the work serves and a
  label for who does the work answer neither question, so the fact is not derivable from them. The
  carriers a tracker can hold it in are a label, a field, a component or a title prefix.

- **Grouping** — a grouping is more than the field a gate reads. What one can hold is the list of
  questions the facet answers:

  | The question | Why it is asked |
  |---|---|
  | what a grouping is | a board's iteration, a milestone, a version, or a plan document that carries the list of its items |
  | how an item says which one it is in | a named field, a milestone or a label on the item. ⛔ Not the place the item happens to sit in, which can say only whether it is archived |
  | how the current one is found | a mark on the grouping itself makes it **discoverable**. ⚠️ On a tracker where several are open at once with no such mark it is not, which is the whole reason that is a key |
  | which one a new item goes into, where none is marked | the one named on the request, or a default the project states: a map from another facet, or the first open one in the order it states |
  | whether it carries its own acceptance | it can — an acceptance list for the grouping as a whole. ⛔ Then the bar a change is judged by is not on the item at all, and a role reading the item alone would be holding the work to a standard nobody wrote there |
  | whether closing it closes its items | a close can sweep what is still open in it, and an item may also close on its own first |
  | what marks its stages | it may have a kickoff, a freeze and an archive, each recorded somewhere of its own. The facet carries none of them |
  | who closes it | a person, in the pass that cuts the release, or an automation of the tracker's |

  A grouping kept as a file in a tree has no key for its carrier: a tree is the tracker
  [`schema.md § 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-trackerless-adapter-and-a-kind-with-no-implementation)
  declines to grow an adapter for. The carrier arrives when those items move onto a real tracker.

  **A project can have more than one, which is why the facet is a collection.** A readiness gate can
  refuse an item with no sprint, then one with no fix version, then one whose release branch for
  that fix version is missing from the remote — **two groupings in one project**, two fields, two
  checks, and the third check a ref named after the second one's value. Such a gate carries nothing
  else about its grouping — not which one is current, not who closes it, not what it is judged by.

  A gate that carries the project's own word for the grouping inside a `field_present` entry is what
  makes this a facet rather than two more predicates: the check states a field and nothing else, so
  the sprint and the fix version are spelled in the gate and no second project can adopt that gate
  without renaming its own fields. That is the indirection
  [`§ 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)
  was built to keep out of the procedure, one layer up — and
  [`§ 5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)
  refuses that exact pair with the field named.

  The absent case is not the exceptional one. A flat backlog ordered by its blockers and a tier
  plans nothing into anything, and the shipped examples carry `none` with a reason wherever the
  tracker has nowhere to put one. This repository plans in milestones, so the suites' fixtures are
  what exercises that case —
  [`building-itself.md`](../building-itself.md#the-absent-facets-this-repository-depends-on)'s subject.
  Every key answers a question above rather than a shape that seemed likely, and a ref as the
  carrier is left off the surface.

**What priority needed that the other facets did not: a statement of how two items compare.** The
others answer a question about one item — what type it is, what it is worth, which template it used.
This one is read by a check that asks whether work ranking above an item is ahead of it, and axes
answer that in different ways: one ranks by a list of values, and another by a single label whose
absence covers everything else. Hence the ordered `values` list and the rule that an item carrying
none is unranked rather than lowest, both in
[`schema.md § 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority) — and
hence the refusal there rather than a check reporting itself unanswered forever on a project that
configured it with no axis to read.

**And what it does not carry.** A gate can turn the tier into a due date through a table, which is
the derivation [the date facet's own paragraph](01-gating-is-a-role-of-its-own.md#gating-is-a-role-of-its-own) declines to generalise.
This repository's own axis is the other half of why the facet is a carrier rather than a rule — its
two labels sat on the host while what they meant lived in a person's head and in one project-local
script.
