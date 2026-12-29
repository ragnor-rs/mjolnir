# The facets this repository states as absent, and what the loop carries here

This repository runs the loop it ships. This document states which facets of its own configuration
are absent and why, and the command that derives what the loop carries here. That set is derived by
the command in the last section, not listed.

## A carrier that exists is not evidence that it ran

A carrier can sit in the tree while item after item is started by hand, and nothing in the tree
would differ. Nothing in the tree records that distinction and no check holds it: whether a role was
invoked or performed by hand is a fact about a session's transcript rather than about the
repository. So neither this document nor the command below speaks for it, and it is stated here per
[`schema.md § 11`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish) —
an unstated limit reads later as coverage.

Which roles this project carries is
[`schema.md § 7`](../plugins/mjolnir/config/schema/10-s7-carrier.md#7-carrier)'s facet, and every
tracker operation a role performs goes through the port of
[`schema.md § 3`](../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port).

## The absent facets this repository depends on

- **`day_log.ritual_retired` is stated empty on purpose.** Every command name in this
  repository's own transcripts is either on the shared script's closed bookkeeping list or is
  work — the loop's roles and the adoption check — so nothing bookkeeping is retired here. The
  reader names the emptiness, because the failure it guards is a total that is quietly *high*:
  a project whose history does carry a command it does not have any more, and which says nothing,
  counts every one of those turns as work. The key is
  [`schema.md § 9`](../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s.
- **`work_item.type` and `work_item.template` are both absent.** Work here is classified by the part
  of the toolkit it touches, and every issue states its outcome and its acceptance check without a
  template. So the filing role's check of an item's type against the template its body uses has no
  subject here. The facets are
  [`schema.md § 4.4`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#44-template)'s and
  its neighbours'.
- **This project's tracker has no `in_flight` status at all**, because plain issues are open or
  closed. So *an absent status role is legitimate* is a property the toolkit's own repository runs
  on, and
  [`schema.md § 4.2`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)
  is where the roles are stated.
- **Every issue here is planned into a GitHub milestone, one per version**, which the issue
  carries natively, and several are open at once with none marked current. So the ordering record
  is that grouping, and the order between the milestones is a stated sequence: GitHub orders
  milestones only by due date, and these carry none. What is takeable next is the milestones in
  that order, then the dependency graph and the tier inside each. *A project that plans in no
  grouping* is therefore exercised by the suites' fixtures rather than by this repository. The
  keys are
  [`schema.md § 4.8`](../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s
  and
  [`§ 40`](../plugins/mjolnir/config/schema/43-s40-the-record-a-projects-ordering-is-kept.md#the-order-between-groupings-and-what-a-pass-over-them-reports)'s.

## What the loop carries here, derived

```bash
python3 plugins/mjolnir/skills/adoption/scripts/adoption.py <this checkout>:github-issues \
  --carriers <a map kept outside this repository> --no-host
```

It reads the loop's size off the surface, then reports which roles the plugin ships, which ones this
project carries locally, and which of those are still unshipped — the target is an argument, so the
command above names this checkout rather than carrying a path, and so is the map saying what each
carrier on that checkout's disk is.

The map is a per-project fact, so running the command needs a file this repository does not hold.
What is held here is the half that needs no target at all — the shipped carriers' own declarations
and the loop's size — and the `Adoption check` run holds it.

No figure it prints is copied into this document. The loop is stated once, in
[`schema.md § The loop`](../plugins/mjolnir/config/schema/03-the-loop.md#the-loop).
