## The changes that never entered the loop, and the rule nobody had written

Every entry point on this surface assumed an item exists, and nothing said what a project does with
the changes that should never have one. What closed it is
[`schema.md § 30`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop).

A project can rule that a one-line correction to a documentation file is a change too small for a
pull request. A rule of that kind splits behavioural change — code, configuration defaults, prompts,
schema migrations — from documentation, comments, ignore files and typo or accuracy fixes, and a
test for a hard case is *could a reviewer disagree about correctness*.

Two things make that a configured fact, ruled in
[`schema.md § 30`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop).
A repository's history can already do it that way while no rule says so, and a session then follows
a generic branch-first instruction over it — a convention readable by a person and by nothing
shipped, the same shape `tree_dir` was extracted for. And the cost: a branch, the gate's jobs, a
merge commit and a branch deletion for a one-line fix, during which the document stays wrong.

This repository states `loop_exempt.classes: []`, and that is a measurement of its own history. At
c06fcba7 the integration branch held 120 commits. 113 were squash merges carrying a pull request
number, documentation changes, comment changes and one-line corrections among them, and the other 7
are older than the loop. A class here would state an exemption the history does not take. The
convention holds because this repository's prose is what every consuming project runs on: an edit
to it changes behaviour for all of them.

### The axis is what a change is, and not its size

A project can also send a release's tooling work — process scripts, measurement harnesses and
documentation — direct and unticketed, while every product change goes through the loop. Its gate
then cannot tell a deliberate bypass from a missed item —
[`schema.md § 30`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop)
— and the day log, the session summary and the hours breakdown all read commits.

The axis is neither size nor risk. Unticketed tooling work can be **larger** than the ticketed
product change beside it, so *under N lines* would exempt the wrong half. No key states a size and
the decision is handed no count —
[`schema.md § 30 → Why the axis is kind`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#why-the-axis-is-kind-and-never-size):
the reader takes the changed paths and a kind, so a change wholly inside a class answers the same
way at one line and at two hundred files. The signature holds the rule; the refused spellings only
catch the habit.

### Why both tests are kept

One test divides the question by the files a change touches, the other by whether a user sees the
result, and the two do not line up — where tooling lives beside product code, no path glob expresses
the second. So a class carries path globs, change kinds, or both, and where it states both they are
a **conjunction** —
[`schema.md § 30 → What a class is`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#what-a-class-is-and-the-conjunction-that-makes-it-one).

The case that argues for the whole facet is a change touching one exempt path and one that is not
(same section). It reads as documentation to every rule asking *does this change touch the docs*,
and waves the code through under cover of the documentation edit; the test is therefore *every*
changed path, never *any*.

A glob crosses a directory separator here, and the two-star form every other tool teaches is
**refused** rather than reinterpreted: one spelling read two ways.

### Who answers a case the paths cannot, and where the change then goes

A class decided by its kind leaves a question the changed paths cannot settle, and projects answer
it differently: a hard case may be put to a person, or never cost that round trip. So who answers is
configuration — [`schema.md § 30 → Who
decides`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#who-decides-a-case-the-paths-do-not-settle)
— asking is the default, and a class stating paths alone reaches neither arm.

Under a project that carries a kind-decided class, a change whose kind nobody has stated is
**unanswered**, not not-exempt; reading it as not-exempt silently drops the exemption the project
configured, which is why there are three verdicts.

A project may commit an exempt change to the integration branch, which `§ 10` already derives from
what the remote advertises as its default. Another may send a release's tooling work to that
release's branch. So the key exists for the second case and is null for the first, and it names a
branch, never a working directory —
[`schema.md § 30 → Where an exempt change goes`](../../plugins/mjolnir/config/schema/33-s30-the-changes-that-do-not-go-through-the.md#where-an-exempt-change-goes-and-the-one-role-it-runs):
an exempt change has no item, no claim and no tree cut for it.
