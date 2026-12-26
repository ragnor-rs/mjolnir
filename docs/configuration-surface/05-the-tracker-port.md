## The tracker port

The operation list itself, and what the procedure does where an operation is unavailable, are
[`schema.md § 3 → The operations`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does).
What follows is the reason for that list: the shapes the three implementations give these
operations, which is why none of them could be assumed.

Each row is keyed by the operation § 3 states. § 3's list is longer than the table, and
`advance_on_merge`, `set_labels`, `assign`, `checklist_read` and `checklist_write` are argued below
rather than in the table. The operations § 3 gained later have a table of their own,
[below](#the-operations-with-a-table-of-their-own).

`search_items` is on § 3's list and not in the table. Its shapes were measured separately, against
plain issues rather than against the three trackers below: terms and a field's value with no terms,
each across every state the tracker holds, and two ways an empty answer lies — a state qualifier
carried in with the terms, which narrows the search while the all-states flag is still on the
command line, and a label the repository does not have, which the host answers identically to a
label nothing carries. Both are refused there rather than reported, because this is the one search
the filing role performs.

`set_field` has no row either. It serves the gating role: of the two values that role writes, the
estimate can reach the item as a label, and the date
([`schema.md § 4.5`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#45-due-date))
reaches it as a field, which no other operation carries. Two of the implementations perform the
write, and each shapes a value by the field's own type rather than by what the value is — a column's
type on the board, and a site-wide field catalogue on the issue tracker, where the estimate turns
out to be a member of a composite field rather than a scalar.

| Operation | GitHub Projects | Jira | Trello |
|---|---|---|---|
| `create_item` | create, add to project, set status | one call | create, then **one label attach per label** — labels cannot be set at creation |
| `read_item` | one call | one call | one call, **plus a separate call for checklists** |
| `set_state` | update a field value by project, field and option id | find the transition by name, then transition | move to a list |
| `item_number` | the item number | the item key | **parsed out of the returned URL** — there is no short-id field |
| `link_dependency` | a dependencies API keyed on the **internal id, not the number**, posted on the *blocked* item | a link call, with an inward/outward inversion relative to the tracker's own metadata naming | **description links, written at both ends by hand** |
| `link_for_close` | a keyword in the body, declarative, on merge | an explicit transition; no closing keyword exists | a bracketed number in the title, and **never a hash**, which would autolink to an unrelated object |
| `comment` | one call | one call | **impossible** — no comment action; it goes into the description |
| `checklist_item_delete` | n/a | n/a | **impossible** — reword and tick instead |

Three of these differences each forced a property of the port, stated in
[`schema.md § 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port):

- Closing being declarative on one tracker (a keyword on merge), webhook-automated on another
  (where the procedure must *not* do it by hand) and absent on the third is why `link_for_close`
  and `advance_on_merge` are separate operations rather than one.
- `comment`, `checklist_item_delete`, `set_labels` atomically and `assign` each missing on at least
  one tracker is why a capability is queried with a stated fallback per absence — and the four are
  why § 3 lists operations the table above does not carry a row for. A failed gate, for example, is
  written into the description where comments are impossible.
- A project can bar source code, credentials, hosting details, file paths and branch names from a
  third-party tracker that holds someone else's material. That is why policy sits on the port beside
  capability — and why such a project's branch name goes in the run report instead.

Every impossibility in that table is a property of the tracker's interface rather than of the
project using it, which is the reason for
[`schema.md § 3 → Who declares a capability`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#who-declares-a-capability).
No comment action, no short-id field, no label at creation time — each of those is one tracker's API
and not one project's choice, and no configuration a project writes can reach any of them.

The four Trello cells are properties of the **interface** they were read through, not of the
tracker: under
[`schema.md § 3 → Who declares a capability`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#who-declares-a-capability),
measured against a live Trello through a different interface and read against the published
reference — the detail is [below](06-the-tracker-port-part-2.md#what-building-the-card-implementation-established) — three of the
four reproduce on that second interface and one does not: **comments exist**. None of the four is a
configuration a project writes, and a project cannot reach any of them either way; none may be read
as *this tracker cannot*. A difference between two projects on a single tracker cannot be a
capability difference at all. What projects differ in is which mechanism carries the type, the
estimate and the template, which is [a facet](09-the-work-item-facets-and-the-absent-case.md#the-work-item-facets-and-the-absent-case) and already has a home of its own.

### The operations with a table of their own

These operations joined § 3's list later, each because a role needed a reading or a write the
operations above do not give it: `read_comments`, `read_vocabulary`, `read_closing_list`,
`grouping_items`, `read_current_grouping`, `open_groupings`, `read_grouping_released`,
`link_relation`, `read_relations`, `create_label`, `close_item` and `write_body`. The table records
what each implementation in `plugins/mjolnir/scripts/adapters/` does. An absence is that
implementation's, declared in its module with the reason
([`schema.md § 3 → Who declares a capability`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#who-declares-a-capability)),
and § 3's stated fallback is what a role gets there.

| Operation | GitHub Issues | GitHub Projects | Jira | Trello |
|---|---|---|---|---|
| `read_comments` | every page, oldest first, through the issues path | the same path, a card being a view over an issue | offset pages held to the host's own total; a total that moved or an entry read twice is a failed read | the card's comment actions, which the host answers newest first, turned round and followed until a page comes back empty |
| `read_vocabulary` | statuses are open and closed, read without a call; labels and types are the repository's | statuses **unestablished**: which single-select column carries status is the project's statement, so every such column is published with its options; labels **unestablished**, a board spanning repositories | statuses read per issue type and flattened in order of first appearance; labels **unestablished**, a label being site-wide | statuses are the board's open lists in board order; types are **none**, a card having no type object |
| `read_closing_list` | the host's own closing list for the change, beside a scan of its title, body, commit messages and the merge call's text | the same reading on the same host | **absent**: no text in a change closes an item | **absent**: a merge closes no card |
| `grouping_items` | one milestone's issues in both states, without bodies, with the host's listing bound reported | the board read whole and matched on the card's grouping field; a milestone read off the repository and joined | one bounded query on the field § 4.8 names, across every state | **absent**: a board's lists are its statuses, so it holds no grouping |
| `read_current_grouping` | **absent**: a milestone carries no mark saying it is the open one, several staying open at once | **absent**: an iteration is current by its dates, not by a mark the board sets | the active sprints on every sprint board of the project, deduplicated; one is the answer, and none or several is answered with no value and every open sprint listed | **absent**: a board's lists are its statuses, so it holds no grouping |
| `open_groupings` | the open milestones by due date, ties by number; an undated one listed apart as unplaced | the same, for a grouping in the milestone; a field's option or a label is refused, carrying no order the board states | the project's unreleased, unarchived versions in the project's own version order, for a field holding versions; any other field refused | **absent**: a board's lists are its statuses, so it holds no grouping |
| `read_grouping_released` | the milestone the value names, released where its state is closed; a value no milestone answers to refused by name | the same, for a grouping in the milestone; a field's option or a label is the reading absent, carrying no mark | the version the value names, released where its `released` flag is set, archived or not; absent for a field holding no versions | **absent**: a board's lists are its statuses, so it holds no grouping |
| `link_relation` | **absent**: the host records a dependency and sub-issues, and no link type a project can name | **absent**, for the same host's reason | a link of the type `tracker.relations` maps, written with the inward/outward inversion `link_dependency` has | **absent**: no relation exists between two cards |
| `read_relations` | **absent**, with `link_relation` | **absent**, with `link_relation` | the links that arrive with the item; a type the project maps no name for comes back under `unnamed`, and the dependency's type never appears | **absent**, with `link_relation` |
| `create_label` | asked for by name first, the name quoted into the path, and created only on the host's `404`; a label already there is left with its colour | **absent**: a board spans repositories, so no one label set exists to add to | **absent**: a label is site-wide and exists once an item carries it | the board read again, and a label it lacks posted with no colour |
| `close_item` | the issue read first and closed with the reason `completed` only where it is open | the issue behind the card, the same way: a column never closes it | **absent**: the transition into the `terminal` status is the close | **absent**: a card's list is its status, and archiving it hides it |
| `write_body` | the issue read, its body compared with the one handed as read, edited in one call and read again | the issue behind the card, the same way | the stored document compared as text and written as a document, only where its text form reproduces it; **absent** for a description holding a table, a nested list or a mark inside a sentence | the description sent in the request's body rather than its address, and refused over 16384 characters before any call |

What the table states is the code, and this document records no live run of any of them. For
`write_body`, whose rule is
[`schema.md § 3 → A body is replaced only where it is still the one that was read`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#a-body-is-replaced-only-where-it-is-still-the-one-that-was-read),
that leaves unmeasured what each tracker does to a written body beyond line endings and trailing
whitespace, which its read-back reports as a failure, and whether a live Jira adds attributes to a
stored description, which would take the comment fallback. `link_relation` and `read_relations` in
particular were exercised only against the Jira suite's fake host: the link-type names a real site
uses, and which side of a link each item reads, are unmeasured. So is `read_current_grouping`
against a live board: the sprint field's schema and its custom type were read from a live field
catalogue, and the board and sprint listings only from the Jira suite's fake host. So is
`open_groupings`: the version listing and the milestone order were exercised on the suites' fake
hosts only, and so was `read_grouping_released`.

### What a blocked item needs, and what the item filed to unblock it can leave out

A blocked item whose one recorded blocker is closed passes the readiness gate, even where the
blocker never delivered everything the blocked item depends on.

| what can happen | what nothing read |
|---|---|
| the item filed to unblock another puts one of that item's needs out of scope, and the person is told it covers everything | the blocked item's own condition, which names the need |
| nobody asks about the exclusion | who stated it: a session, in its drafting agent's brief, rather than the person |
| the person asks again and again whether everything is covered, and a later session finds further needs | either item against the other |

The rule is
[`schema.md § 3 → What a blocked item needs`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts).
No key carries it. The wordings an exclusion is recognised by also match a sentence that describes
what a product leaves out, which a reading answers in one line and nobody is asked about.

### Reading a dependency back, per tracker, and the one tracker that cannot

This is the read half. The write half is that table's `link_dependency` row and
[the Jira reference section](06-the-tracker-port-part-2.md#what-building-the-issue-implementation-established).

§ 5 carries a blocker predicate in the shared library, and without a statement of **where a blocker
is recorded** a tracker that cannot be asked is indistinguishable from a tracker with nothing to
report. The rule is
[`schema.md § 3 → An edge is a relation`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it)
and the operations are `link_dependency` and `read_blockers`.

| Tracker | How a dependency reads back | Source |
|---|---|---|
| plain issues, and a board | one endpoint, read on the *blocked* item — the same one the write posts to, the board holding no relation of its own. **Every page**, under the same silent ceiling [the search rows](06-the-tracker-port-part-2.md#what-building-the-issue-implementation-established) record, and the client merges them only when the paging flag is passed. **The entries are issues and carry their own repository address**, which is the half a bare number loses: a relation is recordable across repositories and a board draws cards from more than one, so a blocker read as `#13` resolves against the wrong backlog and the wrong `#13` answers perfectly. **And the state word is not the whole state**: this host records *why* an item closed, so an item abandoned rather than finished is `closed` with a reason that says so — and § 5's bar is what the dependency produced | a live host |
| Jira | **no call of its own**: the links arrive with the item. The sense is read from which side an entry carries and never from the type's wording — the inversion [the reference section](06-the-tracker-port-part-2.md#what-building-the-issue-implementation-established) measured, where the write is the other chance to invert it — and each entry holds the project's own status word *and* the tracker's category behind it, with the blocker's own summary and address beside them. **And this is the tracker that cannot answer *why* a blocker closed**: a resolution is not in a link payload and the read makes no call, so a blocker abandoned and one finished arrive in the category that means neither. A reader here has the category and not what the dependency produced, which is the half § 5's bar is about | a live site, through a different interface |
| Trello | **absent.** There is no relation object to read, there being none to write either, so § 5's blocker predicate reports *unanswered* on this tracker. Never *no blockers*: a prose edge in two card descriptions is readable by a person and is not a verdict a gate may pass on | the published reference |

The absence is why the predicate's stated behaviour is *unanswered* rather than a pass —
[`schema.md § 5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)
is where that is stated. A gate that treated *cannot be asked* as *nothing to report* would start
every item on that tracker whose dependency had not landed, which is § 2's absence-of-signal rule
arriving at a readiness gate. Which implementations carry a capability is declared by implementing
it rather than listed anywhere.

**The measurement behind the ruling, taken in this repository's own backlog.** Sixty-eight
dependency edges were stated as prose in issue bodies while the configured readiness list carried
the blocker predicate with nothing to read; the host's dependency relations carried three of the
sixty-eight. The prose line and the relation were two statements of one fact. Some of those
sentences carried what a relation cannot express — that two items were decided together, or that
one sits below another in an order without blocking it — which is why the ruling separates the edge
from the reasoning about the edge rather than banning prose, and why its test is what a gate would
answer rather than what a sentence looks like.

Two project-local roles in this repository had written a tracker's own field name and endpoint path
into their prose, and the naming sweep was green over both — it forbids a tracker's *name* and these
are a level down from it, the tracker's vocabulary. That is its own check, recorded with the sweep
in
[`single-source-of-truth.md`](../single-source-of-truth/06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project).
