# File a work item: a priority on the invocation

Contents: where a priority the invocation carries goes, and who may write it.

`$ARGUMENTS` may carry a priority, and [`§ 4.6`](../../../config/schema/07-s4-work-item-facets.md#46-priority) states where it
goes, which values the axis holds and **who may write it**. A tier is written here only where that
facet's `writer` is `procedure`; under any other writer it is reported for whoever does write it and
the item is filed without one. Where the facet is absent the reader says so and the argument is
reported as **unused** rather than silently dropped. **No tier is ever derived** — not from the
request's urgency, not from what the item blocks — so an argument that carries none leaves the item
unranked.

A lead's id, `lead-…`, is no priority: [`mjolnir-bug.md`](mjolnir-bug.md) is read for it instead.
