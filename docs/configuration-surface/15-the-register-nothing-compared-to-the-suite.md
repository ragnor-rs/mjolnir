## The register nothing compared to the suite

An end-to-end tier can carry a record of what it covers: a register table of its scenario groups, in
a document a reader trusts to say what is covered. Two checks in the host's workflows hold the
suite, the register and a change together.

The first check compares the register with the scenario files **both ways**, because neither
direction shows the failure on its own: the run prints its scenarios, the register prints a shorter
list, and nothing compares the two. A group can sit unlisted while the register is otherwise
accurate — a list that is wrong by one row.

The second compares the suite with the **change**: a pull request touching the source tree that
carries neither a new case nor a register row fails, and the escape is a section of that same
document reading *what is deliberately not covered, and why*. Its rule is the one the facet keeps:
an uncovered change is allowed; an uncovered change nobody wrote down is not
([`schema.md § 15`](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)).

Its limit is one an adopter inherits. It judges the trees it is told to, so a change to a container
or deployment tree passes unremarked and a reviewer stands in for it there. That limit is carried
onto the surface as the `judged` key and the run's own report of what it left unjudged, rather than
closed by widening the judgement: a check that asked for an end-to-end case on a change to the thing
that builds the image is a check somebody turns off.

Without such a record, which cases pin which behaviour is prose — a section of a README and each
case's own comments — so a case too old for an assertion is a paragraph rather than a check.

**Why the comparisons generalise and the content does not.** The suite root, the glob a case file
matches, where the register lives, the heading its table sits under and which trees a behavioural
change lands in are each one project's decision — the same boundary the unit tier's local
conventions sit on, one section up. *Does the register still describe the suite* and *is this change
covered* are neither, and asking them needs no stack, no credential, no indexed material and no
money. So the facet states the five values and the procedure holds the agreement between them,
authoring none of it
([`schema.md § 15`](../../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)).

**Why it is a host check rather than a local one.** A command the host already runs is refused as a
local check by
[`schema.md § 17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#a-local-check-the-host-already-runs-is-a-misconfiguration),
and this one belongs on the host for one reason: it is the cheap half of a tier whose expensive half
cannot run there at all. The suite itself is the opposite case — a command no workflow mirrors,
which is what that facet states and what a `done:` list's `local` check reads.
