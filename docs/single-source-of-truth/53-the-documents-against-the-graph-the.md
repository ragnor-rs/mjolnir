## The documents against the graph, the forbidden list and their own blocks

[The document checks](02-the-three-kinds-and-why-one-of-them-is.md#the-three-kinds-and-why-one-of-them-is-absent)
and [the names sweep](06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project)
hold *this* repository's prose, and their graph and their forbidden list are
written in the script. The rows, the globs, the entry points, the forbidden names and anything
quoted are a project's configuration ([`schema.md
§ 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)).
`plugins/mjolnir/scripts/documents.py` is the one implementation that reads them, for the reason in
[`configuration-surface.md`](../configuration-surface/42-the-document-checks-and-why-they-are-a.md#the-document-checks-and-why-they-are-a-facet).

Each check declares which of the three kinds it is, and the run prints the kind beside the verdict:

| Name | Check | Kind |
|---|---|---|
| the governed set is read, and every row is in it | every governed file readable, every row about a governed file, and every `derived_from` entry naming one | computed |
| a document names only what its row allows | the enforced edge, in the direction a filename appearing is the defect | computed |
| a row names only edges the text carries | the same edge, in the direction nothing else reports | computed |
| every document is reachable from an entry point | a document nothing names and nothing addresses, what a reader of a document with no row can follow read from its text, a comment and a fenced block left out | computed |
| every link resolves | each relative link against the index and each fragment against its target's headings, an address outside the repository never fetched and a target the project exempts skipped | computed |
| no forbidden name appears | each stated pattern over the governed set, a pattern that cannot be evaluated reported rather than read as no match | forbidding |
| a table keeps its shape | every row of a table carrying the same number of cell delimiters, an escaped pipe counted as a cell's own character | computed |
| a table row keeps its table | a run of pipe lines with no delimiter row, which renders as a paragraph | computed |
| no document leaves a fence open | an opening delimiter with no matching close | computed |
| a box diagram keeps its edges | where a project turns it on, every corner, tee and cross in a fenced box-character diagram meeting a line that reaches back, columns counted by display width | computed |
| a quoted sentence is still in its document | the kind that does not work, performed as configured and warned about on every run | quoting |
| a document keeps its budget | where a project states a budget, a file two classes match, a governed document no class holds, and a file or command the budget could not read; every size above a target or ceiling, a section's and a whole file's, is printed as recommended and never refused | computed |
| the budget's base is read | where a project states a budget, the configuration at the merge base read, on a session's machine as on the host, so what a change does to the budget is never read as nothing; a value raised, an entry added or a glob dropped against it is printed as recommended and never refused | computed |

The quoting kind is admitted and not refused, as that section rules: refusing it would leave a
project already carrying such a check unable to state what holds its documents at all. So it runs,
and every run names both of its failure modes — red on an innocent reword, green when the claim is
reworded into its opposite ([`schema.md § 38 → The three
kinds`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-three-kinds-of-check-and-the-one-that-is-admitted-with-a-warning)).

This repository states a target for the whole file beside the one for a section, in each class of
`documents.budget`. A document over it is split into an index and parts, by
[`schema.md § 38 → A document's size`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states),
or named in the baseline with its size. The target for what every session loads is the person's: 100
tokens for each skill or agent description, plus the hook's tables. A run inside a worktree reads a
few tokens more than one in a checkout, since the hook adds a sentence naming the tree.
`documents.copied_words` is 12, the length the copies in the skills and documents were measured with.

Two runs, each answering one question. `Documents carrier` reads a project built for it and answers
about the **carrier**: every arm reddens on its planted violation and every exemption stays green,
which is the answer an adopter whose `documents.carrier` is `none` can still get. `Documents` reads
*this* tree and answers about **these** documents, since most of what this repository ships is
prose and a facet held only through its carrier's suite is a facet nothing has ever run over real
text ([`schema.md
§ 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)).

### What this check deliberately does not hold

- **A project's own domain checks.** Whether a project's request shapes each have a home in
  its layout is a computed property of that project's subject matter, and it stays in that
  project's own script. The facet does not even name them: a key pointing at a command that
  answered one would satisfy the boundary's letter and leave the adopting project writing the
  whole working procedure for a name back ([`schema.md § 38 → What a red
  says`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#what-a-red-says-and-what-stays-in-a-projects-own-script)).
- **A link to another host.** An address with a scheme is never fetched, so a page that moved on
  someone else's site is not reported: a network read would make the verdict a fact about the day
  the run happened ([`schema.md § 38 → A link
  resolves`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-link-resolves-to-something-the-repository-holds)).
- **Whether a document is true.** Every check here is structural. A row that is current, an edge
  that resolves and a table that renders say nothing about whether the sentences are right.
- **Where in a document a forbidden name appears.** The forbidding kind reads every line of a
  governed document, fenced lines and shown examples among them, so a project that documents its
  own forbidden name is refused on the sentence that forbids it, as is the implementation this kind
  was read out of. The remedy is the pattern rather than a scope: an entry states an expression, so
  a project in that position narrows it ([`schema.md § 38 → The
  three kinds`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-three-kinds-of-check-and-the-one-that-is-admitted-with-a-warning)).
- **The `derived_from` edge against the text.** Content that flowed in obliges no citation, so
  that edge is held acyclic where a row states it and never compared with any document's words
  ([`schema.md § 38 → The two
  edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)).
- **Anything about a document the globs do not govern, or the index does not carry.** The set comes
  from `git ls-files`, so a file nobody has added is outside every check here — and a project that
  narrows its globs narrows the check with them, which is visible in its own configuration and
  nowhere else.
- **What a renderer other than the code host's would do.** The block properties were measured
  against one renderer. A different one may break a block this passes, and nothing here reports it.
- **A mention whose meaning depends on which document it is in.** A row states one spelling for the
  document it is about, so a project where one file's name counts only in a particular form inside
  two particular others cannot say that. What a key for it would have to carry is in
  [`configuration-surface.md`](../configuration-surface/42-the-document-checks-and-why-they-are-a.md#two-keys-the-edges-needed).
- **A link nobody intended, in a document no row restricts.** A document with no row, or whose row
  states `may_name: null`, may name anything, so the two edge checks say nothing about it. The run
  counts the documents that have a row and names every `null` one. Where no row restricts a document
  it says that those two checks hold nothing. A document with a `null` row that nothing reaches is
  not reported there either, and where every governed document has one, reachability holds nothing
  ([`schema.md § 38 → The two
  edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)).
- **A box diagram's straight runs, an ASCII diagram, or a diagram this project has not turned the
  check on for.** Only a junction is held, so a run that ends early with no corner at its end is
  not reported; a block drawn in `+`, `-` and `|` is not read; and an arm landing on text is read
  as a line drawn to a label, so a box whose corner lands on a letter of its own content passes
  ([`schema.md § 38 → A box
  diagram's edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-box-diagrams-edges-held-where-a-project-turns-the-check-on)).
- **A budget removed whole.** The run reads the budget this change states against the one at
  the base, so a change deleting the `budget` block has nothing to recommend against and stays
  green.
  That is an edit to the configuration a reviewer reads in the diff
  ([`schema.md § 38 → A document's size`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#a-documents-size-held-against-a-budget-the-configuration-states)).
- **Whether a size is the right size.** A token is an estimate, characters divided by the
  configured ratio, and a target is the project's judgement; the check reads a file against the
  number and says nothing about whether the number is well chosen.
- **Whether a document under its target lost an instruction to get there.** A size is
  recommended and never refused, so nothing pushes a cut; whether a shortened document still
  carries every rule it carried is a reviewer's reading of the diff, not this check's.
- **Whether the graph is the right graph.** The rows for this repository were read off the text
  rather than composed, so they assert nothing about the commit that landed them; they assert every
  commit after it — an edge added with no row, and a row whose edge the text dropped, are each a
  failure ([`schema.md § 38 → The two
  edges`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-two-edges-and-which-of-them-is-enforced)).
