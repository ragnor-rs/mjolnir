## The boundary that was carved out six times

What the surface now states is at
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
the test for a candidate key, what a configured command or path carries, and four worked cases. This
section carries the measurement behind it, taken on this repository's own backlog.

Six work items stated the same boundary, each on whichever item needed it, while the surface stated
none of it. What each body held on 2026-10-21, when the statement was written and each of the six
reduced to a citation of it:

| the item | what it stated |
|---|---|
| #13 — the deploy role | hosts, services, secrets, build steps and tier selection stay local, and a project whose deploy is one script keeps that script, called from the skeleton |
| #24 — the branch model | worktree setup that installs dependencies, copies assets, allocates ports or names a container project is called from the shared procedure, never absorbed into it |
| #16 — the hooks | hook paths, event names and the shared library are extractable; what counts as the guarded resource is not |
| #60 — the unrunnable tiers | the commands stay project-local, and no tier taxonomy is imposed on adopters |
| #61 — the command root | the toolkit detects no manifest, infers no package manager and owns no build |
| #66 — the local check | no tool, task name or flag of any stack enters the toolkit |

The copies disagreed. #61 bars *detecting* a manifest, #66 bars a tool name entering the toolkit
*at all*, #60 bars a *taxonomy* imposed on adopters, and #13 bars *build steps* while keeping a
script path — so none of them answered whether a manifest name may appear in a role's text, or
whether a command flag may be buried in a `mirrors` string. Both are answered at
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls),
the second by ruling that the procedure matches nothing inside a command string, so the question is
where a fact is readable rather than which tokens are forbidden.

The rule was propagating by restatement-with-attribution. Two of the six cite #13 while rewording
it; three carry a body edited after the item collecting them was open; and a seventh home is
[#19](https://github.com/ragnor-rs/mjolnir/issues/19)'s sweep, stating the boundary in its own words
and crediting the collection. The edit record keeps timestamps and not diffs, so it cannot settle
whether a given sentence predates the collection; all six were filed inside one four-hour window,
two in the three minutes before the collection and one in the two minutes after. It does settle
that the restating did not stop while an item to collect it was open.

An adopter whose bring-up command, acceptance suite and environment restore are all local commands
finds a key for two of the three and nothing at all for the third, and nothing saying whether that
third is a missing facet or the boundary working as designed. An absence nobody can classify
invites an item per local command, which grows the surface in the one direction the boundary
exists to prevent — so the statement is a test a reader runs, with the cases worked in the open:
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).
