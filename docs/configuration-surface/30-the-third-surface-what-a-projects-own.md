## The third surface: what a project's own stores hold, and the classes the loop's share misses

[The memory facet](29-the-memory-store-is-derived-from-the.md#the-memory-store-is-derived-from-the-working-directory) says
where a project's memory store is; this section covers what is in one, together
with the project's own instructions file — the two stores a migration leaves standing when it
deletes a project's loop carriers and writes its configuration. The ruling is
[`schema.md § What a project already holds`](../../plugins/mjolnir/config/schema/66-what-a-project-already-holds-that-states.md#what-a-project-already-holds-that-states-the-loop-and-what-adopting-it-does-to-that).

As in [`build-surface.md`](../build-surface.md), these are living stores that move independently of
this repository, so what a store holds is re-read before it is used (see the last subsection).

### The instructions file, and the four ways it states a loop that has moved

An instructions file can carry the loop four times over:

- loop invocations in their **bare** form, `/<name>` with no namespace;
- the carrier directory, **by path**, naming the roles as the project's own files;
- the gating rule, in its own words — *refuses an issue with any open blocker* — which is
  [`schema.md § 5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s
  `no_open_blockers` restated;
- the status vocabulary and label conventions, as document bullets rather than as keys, which are
  [`schema.md § 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s
  ordered set and
  [`§ 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority)'s carrier and
  values.

The third makes this a second authority rather than a stale link. A path that no longer resolves is
discoverable; a gating rule stated in prose beside a configured one is two statements of a
predicate, and the prose copy is the one a session reads first — which is why the file is held as a
governed document
([`schema.md § What each store owes`](../../plugins/mjolnir/config/schema/66-what-a-project-already-holds-that-states.md#what-each-store-owes-and-why-the-two-are-mechanically-different)).
The first has a second reader: the day log's ritual list matches the bare form for ever while the
document is rewritten to the namespaced one —
[`schema.md § The invocation changes`](../../plugins/mjolnir/config/schema/66-what-a-project-already-holds-that-states.md#the-invocation-changes-and-the-two-surfaces-move-in-opposite-directions).

### The store, and where each kind of entry goes

Entries are classified against the homes that exist now, since a disposition is only sound against a
surface somebody can open. The three dispositions, and the rule that the subject is the whole store,
are
[`schema.md § Every ruling in those stores is classified`](../../plugins/mjolnir/config/schema/66-what-a-project-already-holds-that-states.md#every-ruling-in-those-stores-is-classified-and-the-subject-is-the-whole-store).
The kinds of entry a store can hold:

| the entry, by its content | class | disposition |
|---|---|---|
| work is not done until committed, pushed, reviewed, green and merged; *fixed locally* and *committed to a branch* are work in progress | the loop | **configuration**, whose entries are those states: [`§ 13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s ordered `done:` list |
| a manual pass on the running application is required before a merge, a green gate not being sufficient | the loop | **configuration**: a `done:` check whose `answered_by` is a person, same section |
| a class of change commits straight to the integration branch and skips the loop | the loop | **configuration**: [`§ 30`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop)'s `classes` and its destination |
| a reviewing tool's confidence cut hides real findings clustered under it | the loop | **promoted, already stated** — and more strictly: the reviewing role separates *real* from *firing*, makes a reproduction the score, and carries both into a delegation |
| finishing one item does not authorise starting the next | the loop | **promoted, already stated**: [`§ The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s route ends at the merge and claims nothing past it, and *an approval is per act* is [`§ 19`](../../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)'s |
| assert values, never key sets | review | **promoted**: [`§ What earns a test`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable) |
| a fixture thinner than the production shape tests the fixture | review | **promoted**: the same subsection |
| a message may claim a specific cause only where the layer below reported that cause | review | **promoted, already stated** for a role's own report — a precondition's failure is never folded into the conclusion ([`§ 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)) and a report names what it could not establish ([`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)) — and **deliberately local** for the artifact a project ships |
| an absolute in an acceptance condition becomes the thing measured against later | review | **promoted**: [`§ What an acceptance condition is written as`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-an-acceptance-condition-is-written-as) |
| a rule about how the product reports to its user | review | **deliberately local**: the same report rule as above, applied to a product's own output rather than a role's |
| structure that is already reported is read rather than asked for | review | **deliberately local** for a product: the same shape as *detect what is detectable, and read nothing twice* ([`§ What a project is asked`](../../plugins/mjolnir/config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into)) |
| a rule about one technology, such as an applied schema migration being immutable | technology | **deliberately local** |
| re-read the shared tracker's list immediately before filing, because other projects' sessions file into it | the toolkit | **promoted**: the filing role's window, in its duplicate check |
| which priority an item filed here carries | the toolkit | **configuration**, and already written: [`§ 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority)'s values and writer, in this repository's own file |
| a missing facet is its own item; a question inside an open one is an edit to that item | the toolkit | **promoted, already stated**: the filing role's **parent** relationship, whose default is a check item on the parent rather than a new item |
| this toolkit names no technology and no project | the toolkit | **promoted, already stated**: [`§ What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls), and the sweep that holds it |
| the project's build state, with a *resume here* heading | not a ruling | **configuration**: [`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context)'s artifact, living in the memory store instead of where that facet puts it |
| parked ideas nobody has scheduled, and *do not open an item for one unasked* | not a ruling, plus one | the queue is **deliberately local**; the rule in it is **already stated** — filing is entered by a person, by § The loop's own table |
| a product requirement | not a ruling | **deliberately local** |
| a credential written out in full | not a ruling | **deliberately local** — and ⚠️ the entry that makes the carrier's *neither committed nor ignored* a security property rather than a tidiness one |
| that the project's loop is being replaced by this toolkit, naming the carrier directory it deletes | not a ruling | ⚠️ **the entry whose premise the migration itself removes**, reported under [`§ 25`](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-standing-a-recalled-fact-is-reported-under)'s standing rather than rewritten into a claim |

### The fourth class, which a reading scoped to the loop does not surface at all

The toolkit rows above are rulings about the shared toolkit that a consumer's store can hold: how to
file into this backlog, what priority an item here carries, where a gap goes, and that nothing here
names a technology. Left where they are, they are read by that one project's sessions and by no
other's — the subject is the shared thing and the store is one consumer's.

### A disposition is re-taken and never cited

Both inputs move: the store is live, and so is the surface the dispositions name. A disposition
above is re-derived, not quoted, by whoever classifies the next store
([`schema.md § An artifact states what is true now`](../../plugins/mjolnir/config/schema/03-the-loop.md#an-artifact-states-what-is-true-now)).
The form — the three dispositions, and that a homeless ruling is named — is procedure, is on the
surface, and needs no re-deriving.

### What the forbidding kind cannot hold here, and why no entry is written for this repository

[`schema.md § 38`](../../plugins/mjolnir/config/schema/41-s38-the-documents-a-project-holds-to-a.md#38-the-documents-a-project-holds-to-a-checkable-property)'s
`forbidden` is what holds the instructions-file half in an adopting project. This repository writes
no such entry for itself. Swept over the 21 governed documents, a pattern for the bare form of every
loop name matches exactly one line — a statement in a role's own carrier that transcripts can carry
the namespaced and the bare form side by side, which is why the day log's ritual list reads both.
That document is correct, and a lexical ban cannot tell it from one naming a dead route; this is the
failure [the sweep for the role-resolution shortcut](32-the-role-to-person-map-and-why-it-is-a.md#the-shortcut-that-is-forbidden) also met: a
forbidding check about a rule is the one most likely to forbid the prose that states it. An adopting
project's documents have no reason to quote the form as evidence, so the entry is sound there and is
stated as that project's.
