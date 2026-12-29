## Which item is next is read, never derived

[`schema.md § 12`](../../plugins/mjolnir/config/schema/15-s12-ordering.md#12-ordering) is the thinnest
facet on the surface, and it rests on two shapes.

- **A readiness gate can check an item's position in a priority queue.** A gate whose input is a
  convention is the shape this document catches, and that check's input is a facet of its own
  ([`schema.md § 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority))
  rather than anything this ordering supplies: the two are different questions, which is why a
  project may configure either without the other and why neither reads the other's key.
- **An ordering can be a row table in a document outside every tree**, with the argument for each
  row written beside it. Nothing shipped from a plugin can reach that file, so a role would read it
  through a carrier only that project resolves, which is the duplication the extraction is for, one
  level up. This repository's own ordering is the sequence of its milestones, in its configuration.

The two have nothing in common but their output, which is why the facet is a pointer. A tracker
query can answer it on one project and a document on another, so an operation on the port
([`schema.md § 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port)) would
oblige every adapter to answer a question its tracker does not hold — and a rule in the procedure
would have the toolkit ordering somebody's work, which is the one judgement here that is never the
toolkit's.

A project with no ordering is not a
project whose next item is the first row of whatever the tracker listed: that reading turns
*nobody decided* into *this was decided*, which is
[`schema.md § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s absence-of-signal rule one
store over. So `carrier: none` makes a role ask for an item by number, and the plain-issues
example is written that way rather than given a query to look tidy.

A project that keeps an ordering is asked nothing when a start names no item. The start works the
first open milestone of the stated order, or ends and says what holds each issue of it, by
[`schema.md § 12 → A start with nothing named`](../../plugins/mjolnir/config/schema/15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated).
Closing the milestone is what moves the work to the next one. A recorded plan is followed only where
its step names work that can be taken now, by
[`§ 12 → The plan, and what the start does over each step`](../../plugins/mjolnir/config/schema/15-s12-ordering.md#the-plan-and-what-the-start-does-over-each-step),
since a question over a stale plan stopped the session with nobody there to answer it.
