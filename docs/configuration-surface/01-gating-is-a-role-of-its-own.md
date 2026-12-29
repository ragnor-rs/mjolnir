## Gating is a role of its own

The loop's statement is
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop). Among the roles
it carries, gating is a role rather than a variant of filing. Intake splits into *write the item*
and *gate it into committed work*, and the gate owns the due date and the estimate. Folded a little
into filing and a little into starting, the work belongs to neither place, and neither sets a date.
Starting never re-runs the gate — which is what the schema's no-re-gating rule says.

**What the date needed, and what it does not state.** The estimate already had a facet and the date
had none, so the role that owns both could state where one of them goes and not the other;
[`schema.md § 4.5`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#45-due-date) is that
carrier, and it is deliberately narrow. It says where a date is written and not what the date is: a
date can be derived from an item's priority through a table, and the table is each project's own, so
a facet absorbing the arithmetic would generalise one habit. Priority has a carrier of its own
([`§ 4.6`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#46-priority), and
[why it has one](09-the-work-item-facets-and-the-absent-case.md#the-work-item-facets-and-the-absent-case)), and the
division holds: the derivation stays the project's.

**Why the gate's own checks are not a third ordered list.** The readiness gate and what counts as
done are configured lists because projects answer them differently: what makes an item ready to
start is a project's own
([the readiness gate](07-what-is-an-ordered-list-of-named-checks.md#the-readiness-gate)), and the
statements of done cannot be configured as each other
([`schema.md §
13`](../../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)).
Nothing yet shows projects answering the gating checks differently. What it checks is the facets the
surface already states — the type against the template, the estimate against its own rungs, the
dependencies, what policy bars from an item — plus two judgements no key can carry: whether an
acceptance condition is answerable without asking anyone, and whether the body leaves a question
open where a decision belongs. The one genuinely per-project input, what bar a dependency has to
have reached, is already [`schema.md §
5`](../../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s
rule.

### The role that restores a session

The role that **restores** a session's context is the counterpart of the one that persists it. It is
easy to name and leave unwritten: people invoke it by a phrase, and nothing says what it reads.
Whether it is work is settled by the time log, which excludes the turn a session is loaded with as
the tooling's own upkeep, exactly as it excludes the save this role mirrors;
[`schema.md § 24`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)
changes nothing about that.

| | |
|---|---|
| **Why it is a role** | Unwritten, it is performed from memory and differently every time. Its failure mode is quiet — a sweep that misses the unpushed commits, reports a cold environment as warm, or restates a stale recollection as current produces a confident and wrong picture of where the work is, which the next hour is then spent acting on |
| **Why its readings are procedure rather than configuration** | The parts of the role it mirrors are configuration because projects differ on them — [the section on that role](28-the-bookkeeping-role-and-the-two-keys-that.md#the-bookkeeping-role-and-the-two-keys-that-came-out-of-it) says which. Nothing yet shows them differing here, so a key stating which readings run would be a project's licence to switch one off — and a reading switched off reads exactly like a reading that found nothing, which is this role's whole failure mode |
| **What that leaves weaker than the other roles** | The list of readings was derived from performing the role, so it is one performer's habit written down and held by a carrier. It is likelier than its siblings to be missing a reading, and the place that shows up is a report that was confidently complete |

### The loop does not continue itself

Measured on this repository from the harness's own session records and the integration branch's
history, over a window stated closed because a day still running is a figure that grows after it is
written — 2026-10-19 UTC, 00:00 to 20:23: **sixteen changes landed, the finishing role was invoked
six times, and the reviewing role three.** Eight sessions invoked the starting role and five of
those went on to invoke the finishing one. One session is the clean instance — it implemented item
[#8](https://github.com/ragnor-rs/mjolnir/issues/8), landed it as `b9e8fd7` through pull request
[#147](https://github.com/ragnor-rs/mjolnir/pull/147), wrote its bookkeeping and asked what was
next, with the finishing role neither invoked nor its procedure read. What that session had of that
role: its frontmatter, read eight lines at a time while the session was authoring another role's
frontmatter,
and eight scattered body lines returned by a `grep` across every skill. No read ever named the file,
and no invocation preamble for it was ever injected.

What the figures are evidence for is not that the roles are wrong but that **nothing carried the
item between them.** Each role's description was keyed on being asked; the route was stated in prose
that named no mechanism; and the leg from handed-over work to an open change belonged to no role in
the pattern above, implementing being absent from the list this section's own opening cites. A
session that had just finished the work therefore had nothing instructing it to continue, and every
role it skipped was skipped silently.

A count of invocations is a floor, and it errs against this argument. It reads the harness's record
of a *carrier* being invoked, so a session that opened
a role's file and followed it by hand counts here as a skip, and a session's record can be pruned
with the tree it worked in — observed within this same day. Both inflate how often the route looks
uncarried. What neither touches is the landings, which are the integration branch's own history, nor
the instance above, where what the session read is itself on the record.

The route is stated, with each leg and what enters it, in
[`schema.md § The loop → What carries the item forward`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask).

### Three rulings a verified loop could not pass, and what each one kept

A loop in which a failed reading sends the work back to the implementing leg, and a setting under
which a proven change merges without the ask, met three statements of § The loop. Each was read for
the reason it gives, and each reason was found to bind a property rather than the sentence that
carried it.

| the statement | the reason it gives | what was measured | what keeps the reason |
|---|---|---|---|
| a red reaches the reviewing leg once per head | a route free to enter a fresh pass per red hands itself a fresh cap every time | read off the surface: the property is *no fresh cap*, and a count per head starts again at every push, so the same argument rules out a count per head as soon as a fix is pushed. Externally, an evaluator loop that returns work to its generator took 5 to 15 rounds to converge ([Anthropic, *Harness design for long-running apps*](https://www.anthropic.com/engineering/harness-design-long-running-apps)), so one round per head forbids the loop outright | a budget of returns per goal, kept in the item's criteria ledger outside every session and head; an unread count never reads as zero, so with no ledger the stop stands. The default budget of three is § 2's cap carried across, not a figure measured here, and it stops below the cited range on purpose: past the budget, the loop stops for the person rather than continuing, and a project may state another budget through `goal.budget` |
| *implemented* is the session's own answer about its work | what the self-answer licenses is a change being opened and nothing being merged | read off the surface: the admission rests on that licence alone, and both a loop that ends on the reading and a merge that acts on it remove it. Externally, agents grading their own work skew positive (same source) | the session's reading is kept as *handed over*, licensing only the opening of a change; *implemented* is the criteria passing at the head, read by the gate and by critics that did not write the work, and it ends the returns and gates a merge nobody was asked about. An asked merge is not held to it |
| the ask is not configuration | a project able to turn the ask off has a loop that merges unasked | the person ruled on 2026-11-30 that a merge setting exists and that the ask is its default. | the ask is the default and all a project stating nothing gets; a stated setting admits only an implemented change, under a record the guard reads. A person's own approval in advance, typed in the session, is their act and no setting (ruling 107) |

What this does not establish: the 5-to-15 figure and the self-grading skew are external and were not
reproduced on this repository, and no loop that returns work has been run here.
