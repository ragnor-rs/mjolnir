# File a work item: recording a relation to another item, sections 4 and 5

**Relations are recorded through `link_dependency`, in the tracker, never as a line of prose in the
body** — except where that capability is absent, which is the one case its fallback allows.
[`§ 3 → An edge is a relation`](../../../config/schema/06-s3-tracker-port.md#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it)
is the rule and this role is where it is performed; the gate that reads what this writes is
`read_blockers`, so an edge written as a sentence is an edge no gate can see. What the body keeps
instead is the reasoning about the edge, and it is written, not dropped.

**Restate the direction in plain language before writing it.** "B cannot ship until A is done"
means B is blocked by A. Terse phrasing is ambiguous in both readings, and a misread direction costs
a remove-and-recreate round trip.

⛔ **Then read what the blocked item needs against its blocker**, by section 4b, before the relation
is written: the port refuses one without that reading
([`§ 3`](../../../config/schema/06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts)).

⛔ **A relation is between the work, never between the branches.** The test: could this item be
built and accepted if the other did not exist? A stacked change, a branch cut off another branch,
an agreed merge order — all of that is sequencing, and none of it is a relation. A readiness gate
refuses an item whose blocker is still open, so a merge order written up as a relation turns
finished work into work that reads as blocked.

**Tolerating and requiring are different, and the test is each consumer's own acceptance
condition** ([`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#nothing-is-deferred)).
An item every consumer can be built *tolerating* is not a blocker, and recording it as one stops
work that nothing is waiting on.
