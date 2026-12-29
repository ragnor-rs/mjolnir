## One statement of the boundary, and why no work item restates it

What the surface states is at
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
the test for a candidate key, what a configured command or path carries, and four worked cases. This
section carries the reasons it is stated once and there.

Several subjects each need the boundary, and a work item about any of them can state it in the words
of its own case:

| the subject | what a statement in its own words says |
|---|---|
| the deploy role | hosts, services, secrets, build steps and tier selection stay local, and a project whose deploy is one script keeps that script, called from the skeleton |
| the branch model | worktree setup that installs dependencies, copies assets, allocates ports or names a container project is called from the shared procedure, never absorbed into it |
| the hooks | hook paths, event names and the shared library are extractable; what counts as the guarded resource is not |
| the unrunnable tiers | the commands stay project-local, and no tier taxonomy is imposed on adopters |
| the command root | the toolkit detects no manifest, infers no package manager and owns no build |
| the local check | no tool, task name or flag of any stack enters the toolkit |

Such copies disagree. One bars *detecting* a manifest, another bars a tool name entering the toolkit
*at all*, a third bars a *taxonomy* imposed on adopters, and a fourth bars *build steps* while
keeping a script path — so none of them answers whether a manifest name may appear in a role's text,
or whether a command flag may be buried in a `mirrors` string. Both are answered at
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls),
the second by ruling that the procedure matches nothing inside a command string, so the question is
where a fact is readable rather than which tokens are forbidden.

A copy that credits the statement it rewords is still a copy, free to disagree with it, and a place
that collects the copies does not stop the next one. So a work item cites the surface's statement
rather than restating it.

An adopter whose bring-up command, acceptance suite and environment restore are all local commands
finds a key for two of the three and nothing at all for the third. With nothing saying whether that
third is a missing facet or the boundary working as designed, an absence nobody can classify invites
an item per local command, which grows the surface in the one direction the boundary exists to
prevent — so the statement is a test a reader runs, with the cases worked in the open:
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).
