## The three kinds, and why one of them is absent

The classification is [`schema.md § 38 → The three
kinds`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-three-kinds-of-check-and-the-one-that-is-admitted-with-a-warning)'s,
read out of two independent implementations that reached the same conclusion: **computed** checks
derive the property and cannot be fooled by a reword; **forbidding** checks assert a name or
pattern must not appear, and are sound when the thing forbidden is stable; **quoting** a sentence
back at the file it came from fails in both directions. Every check below is one of the first two.

The `Name` column is the script's own name for the check, matched against the run's list: a row
keyed on its number alone does not say *which* check it is: a check inserted rather than appended
renumbered every reference below, and the run stayed green.

| # | Name | Check | Scope | Kind |
|---|---|---|---|---|
| 0 | `every document has a role` | Every markdown document that may cite the schema has a declared role | root `*.md`, `docs/**`, `plugins/**` | forbidding |
| 1 | `citations resolve` | Every citation of the schema resolves — **both its path and its fragment**, the fragment against the headings of the part the path names | every document with a role | computed |
| 2 | `no orphan section` | Every schema heading below the title is cited by at least one document | every level the schema uses, container sections excepted | computed |
| 3 | `outcomes live in the surface or a work item` | Every ruling's outcome cell resolves, and the section it names — by number or by heading — agrees with its link | the `Outcome lives in` column of every rulings table, outside fences | computed |
| 4 | `binding statements cite the surface` | A ⛔ statement carries a citation naming a **section** | documents that explain or record | forbidding |
| 5 | `configurations match the surface` | Every configuration's top-level key set equals the one the schema declares | top level only | computed |
| 6 | `no citation names a container` | No citation names a **container** — a section whose whole content is in its subsections | every citation, in every document with a role | computed |
| 7 | `the footprint covers what is walked` | The footprint report covers every file the checks walk | the report's own coverage | computed |
| 8 | `citations between documents resolve` | Every **other** anchored link into a markdown heading resolves — between two documents, out of the schema into one, from one part of the schema into another, and within a document | every document with a role, the schema included | computed |
| 9 | `the record has a row per check` | This table's rows are the script's checks, in its own order and under its own names | the number and the name, not what the remaining cells say | computed |
| 10 | `no document leaves a fence open` | No document ends inside a fenced block | every document with a role, the schema included | computed |
| 11 | `the front page names every carrier` | Every carrier the plugin ships is offered on the front page as a command **and** linked in the inventory below it, and neither list names a carrier that does not ship | both lists, fenced examples excepted | computed |
| 12 | `ruling ordinals are unique and contiguous` | Every ruling's ordinal names one row, and every ordinal from one to the largest stated names a row | the first column of every rulings table, one in a ruling's own `###` unit included, not the order its rows are written in | computed |
| 13 | `the index lists every part as it stands` | The index is byte for byte the parts' render: each one's heading, file and `###` headings, in order | the index against every part | computed |
| 14 | `no leg asks a design question after the first edit` | No leg asks with options or the question tool after the first edit; both citers cite the rule | implement, review, first finishing pass | forbidding |
| 15 | `no artifact carries a figure computed from the repository's files` | No undated size or line count beside a file of this repository | every document with a role | forbidding |
| 16 | `every design question cites the rejection rule` | Every text that puts a design question cites the rule giving it an option rejecting every proposal | implement and its approach reference, the filing role's split, fit ask and open questions | forbidding |
| 17 | `every question that can end the work cites the rule` | Every text that puts a question one of whose answers ends the work cites the rule putting it alone and first, and names its mark | the starting, restoring, implementing, filing, gating, deploying, releasing, adoption and setup roles, at each such ask | forbidding |
| 18 | `the release suite lists every check a push starts` | Every `host.checks` check a push starts, a step of a shared job by its own name, is in this repository's `test_tiers.at_release.full_suite`, nothing else is, and an entry no push starts is named beside the list with its reason | this repository's own configuration | computed |
| 19 | `every split document's index lists its parts` | A document split into parts lists each one, as its headings stand, at its own path | every document of `docs/` with a directory of its name | computed |
| 20 | `a shared job's step runs its stated command` | Each check that is a step of a shared job runs the one command `host.checks` states under its name | this repository's own configuration against its workflow files | computed |
| 21 | `the configuration carries no comment` | `.claude/mjolnir.yaml` holds no comment, except a check named as left out inside `test_tiers.at_release.full_suite`; each one found is named by its line | this repository's own configuration, the example configurations excepted | forbidding |
| 22 | `every text that takes or lists a choice cites the test` | Every text that takes a choice without asking, or lists one, cites the one test of when a role may, and copies none of its lines | the planner, implement, review, finish and the filing role's open questions, with the section that states the test | forbidding |
| 23 | `a shared job's step states a time limit` | Each check that is a step of a shared job states `timeout-minutes` of its own, so one that hangs does not keep the others from running | this repository's own configuration against its workflow files | computed |

Check 2 runs in the direction nobody checks by hand: a section added to the schema with nothing
recording why it has that shape fails the build when it is added. It holds **every level the
schema uses**: the depth is read from the headings, so a `####` added tomorrow is held the day it
exists.

The one exemption is a **container**, and it is what checks 2 and 6 share. A `##` section whose
whole content lives in its subsections states nothing of its own — § 4 is the live instance — so
check 2 reads it through its subsections, each held in its own right. Check 6 is the other face of
the same fact: a citation of such a section resolves to a heading and a list. The exemption is
planted on the **green** side and was verified by disabling it.

Check 4 is scoped to documents that explain or record, not to a skill. That is the schema's own
[boundary rule](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls),
under which a skill states procedure for its own role legitimately; the hazard there is a
*value* — [#19](https://github.com/ragnor-rs/mjolnir/issues/19)'s sweep. A skill's citations
are still held by check 1.

A skill's reference — a file directly under its `references/` directory — is classified as the
skill's procedure by check 0's own rule for it, so check 1 holds its citations like the skill's,
and a citation left at the depth of the skill it was moved out of resolves to no file and reddens.
Check 0 matches a rule one path segment at a time, so a file under a reference directory's own
subdirectory is classified by nothing and reddens: the layout is one level, by
[schema § 38](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property).

Check 3 permits a third, partial home. A ruling whose outcome is split between the surface and the
skill that carries it may name `the skill` **alongside** a section — ruling 6 does — but never
instead of one.

Check 3's cell reads `[schema § <N or heading>](…#a)`. Where the section is numbered, the number
and the anchor must agree; where it is named, the heading's own title ties the cell to it. A named
section whose link points at a different heading is a planted violation the build reddens on.

A cell names a section and links an anchor *within* it, and the anchor resolves through the section
it sits under — so a `###` subsection is nameable by its enclosing section, numbered or not, which
ruling 11 relies on. `4.1` and the `N → Subsection` form the documents use in prose resolve on
their leading ordinal. **Naming a `###` subsection as though it were the section is refused**:
the cell names the home and the link names the place in it, and the refusal says which of the two
disagrees.

Check 12 holds the rulings table's ordinals, which check 3 reads only to name a row in a refusal.
The rows cite each other by number in prose, so a duplicate makes every such reference name two
rulings and a skipped ordinal makes a reference to it name none — and neither shows in review,
because each row reads correctly on its own. ⚠️ **It was measured before it was held**: two sibling
branches computed the same next ordinal twice while one item was in review
([#45](https://github.com/ragnor-rs/mjolnir/issues/45)), and what caught both times was git, only
because the rows were appended at the same offset. Rows landing at different offsets merge clean.
The expected sequence is derived from the table on every run — one to the largest ordinal it
states — so no count of rulings is written here or in the script. A duplicate's refusal names the
ordinal and the line that stated it first, which is the form
[#194](https://github.com/ragnor-rs/mjolnir/issues/194) settled for a key stated twice.
