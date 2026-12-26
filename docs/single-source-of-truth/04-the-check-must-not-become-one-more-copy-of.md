## The check must not become one more copy of the principles

A check that hardcoded the loop's role count, the list of axes, or which facets have an absent
case would have to be edited on every change to the surface whose
[single-authority claim](../../plugins/mjolnir/config/schema/00-the-configuration-surface.md#the-configuration-surface) it
enforces; a copy that has to be kept in sync is the defect, not the maintenance burden.

So the script **derives every expectation from the schema at run time** and hardcodes grammar
only:

| Derived, at run time | Hardcoded |
|---|---|
| the section list, from the headings | markdown heading syntax |
| the anchor set, from the same | the code host's slug rule |
| the key vocabulary, from the fenced blocks | yaml top-level key syntax |
| the citation targets, from the anchors | the citation and outcome-cell forms |
| the rulings, from every table carrying the `Outcome lives in` column | that column's name |
| which sections are containers, from each one's own text and its subsections | that a section is `##` and a subsection `###` |
| the footprint, from the files the checks already walk | the two directive markers it counts |
| | the binding marker, and which document plays which role |

Adding a section to the schema grows what the script expects with no edit to the script, and
check 2 reddens until a document motivates it. Deleting one shrinks it the same way. Renumbering
one changes nothing: a rulings table is found by its column header, not by a section number.

**The only thing that forces an edit is a change of grammar** — a new marker, a new citation
form, a new column name, a new kind of document — and check 0 makes that residue loud: a markdown
document at the root, under `docs/`, or under `plugins/` with no declared role fails the build
instead of being skipped.

This is [`schema.md § 38 → The two
edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)'s rule
applied here, for the reason
[`configuration-surface.md`](../configuration-surface/17-the-strongest-argument-for-extraction-is.md#the-strongest-argument-for-extraction-is-not-borrowed)
gives.
