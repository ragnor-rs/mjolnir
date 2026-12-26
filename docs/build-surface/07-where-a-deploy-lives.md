## Where a deploy lives

[#13](https://github.com/ragnor-rs/mjolnir/issues/13) left the deploy script project-local and
expected a script. The shapes are three:

- **a script** — with the environment as a required argument, or with one target only; it may refuse
  a target by name rather than half-attempting it, and may build and create a service without
  starting it;
- **a workflow of the host's** — a job per environment, started by a dispatch with typed inputs or
  by a version-tag push and by nothing else, with a runbook for what the pipeline deliberately
  leaves out;
- **a hosted build configuration** — a file a hosted service executes, and no script at all.

**What each resolves against is a second axis, and it is not the code root.** A script that takes
the environment as an argument resolves against a **target** rather than a directory; a hosted build
takes what whoever triggers it supplies. A dispatch resolves against a ref, and its default can be
the wrong one: where the dispatch's `ref` input defaults to the branch production serves, publishing
the staging branch has to name it explicitly, and the branch may choose which image tag is
published, since one tag shared by two staging environments delivers a build to one nobody deployed
to. So a deploy facet that assumes a directory is wrong.

**So "a project whose deploy is one script keeps that script" does not describe every project.** One
whose deploy is a hosted configuration has no script to keep, and one whose deploy is a
workflow dispatch has the host's. Neither is a gap, by
[`schema § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
a dispatch and a configured pipeline are both reached by a command, which is what the boundary
already says configuration carries. What this rules out is an assumption of a **file**.

**The facet that reads this is
[`schema § 33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)**,
and this section is one of the two it rests on — this page is about what a project *builds and
deploys with*, and the carrier side about what a deploy *role* does
([the carrier side](../configuration-surface/36-what-a-deploy-role-has-to-do-and-what-its.md#what-a-deploy-role-has-to-do-and-what-its-targets-differ-in)).
The carrier side adds a third shape this page cannot see: a
target a project rules a *person* performs, which looks from the build side exactly like a tag push
nobody automated.
