## Several checks behind one workflow name, and why a list of commands is refused

The host facet's simplest entry is one workflow and the one local command it mirrors. A project can
also keep a single workflow whose jobs mirror unrelated local commands — linters, test runs, a
document gate — and share a checkout and a build, so splitting them into a workflow each pays for
that many of each. Stated as one command, such a workflow costs every consumer the same loss: a
guard can only refuse or allow on *the workflow ran*, a precondition reading *a run exists for this
commit* reads green for a command whose job was filtered out of it, and a coverage verdict computed
per workflow reports a change covered on the strength of jobs that never ran for it.

A workflow to each check is the other arrangement. It costs one workflow file and one extra checkout
per check, which is cheap for two checks and not for a hundred, where the setups take machine time
on the scale of the testing itself and most checks test for a few seconds. Joining two commands with
`&&` in one `mirrors` does not avoid the cost either: a conjunction improvised inside one string is
the shape the facet already refuses for its triggers.

So a check may also be a named step of a job it shares
([`schema.md § 2 → Several checks in one job`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#several-checks-in-one-job-each-a-named-step)).
Several jobs in one workflow save nothing, since each job gets a machine of its own. What sharing a
job puts at risk is the result: a job has one, so every reader has to take the step's result
instead, and a check that was skipped in a green job must not read as passed.

A `mirrors` holding a *list* of commands is refused. Accepted, it would load clean with its meaning
stated in no section of the surface. A shape accepted that way works until somebody states the other
one, and the two then disagree about where a command's job and its filter live. The rule is at
[`schema.md § 2 → A workflow whose jobs mirror more than one command`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command),
which states the nested form, refuses the list, and rules what the collision argument behind the
workflow key does and does not reach.

No entry of this repository's own facet states `paths` for all of its events: its workflows filter
pull requests alone, by what each check watches. So the rule that a filter sits at the level the
workflow file states it at is held by the reader's own planted violations and by the example that
illustrates the form, and by no configuration this project runs on.

### A task runner's suite, one of its tasks, and a run against the project's own database

Three kinds of call are answered wrongly by a guard that only compares the call with a mirror. A
mirror joined with `&&` never matches itself where the call is cut at its separators and the mirror
is not. A call running one task of a mirrored task runner does not match the runner's whole suite
where the test is a prefix. And a run against a project's own test database matches a mirror it does
not duplicate.

The three answers sit where each fact belongs:

- **The compound is a matching rule and nothing a project states**, so it is the guard's, at
  [`schema.md § 18 → What may be guarded`](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down).
  This repository's own facet never joins commands with `&&`; the rule reaches a project that does.
- **Which tasks a suite covers is the project's fact**, and no derivation from a runner's name can
  supply it. So it is a list beside the `mirrors` it parts, at
  [`schema.md § 2 → A command that runs other commands`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-command-that-runs-other-commands-and-the-parts-its-run-answers-for).
  Its other consumer, `host_checks.py`, reads a part as the command, so a role is not told to run a
  part locally that the guard then refuses.
- **The database is the call's own fact.** A configuration names the variable and never its value,
  so `unguarded_when_set` sits with the guard's other keys rather than on the facet: the facet
  states what the host runs, and the variable states what this one call is.

The exemption reads only what the call itself sets. A variable exported in an earlier call is held
by the shell, and nothing in the call shows it; a guard reading the environment would exempt every
later call that never mentions the database. For the same reason an assignment counts only on the
mirrored command itself: one standing before another command in the same call reaches that command
and never the mirrored one.

### The same proceeding answer, on every call of a working session

The guard never proceeds silently, so a call it holds to nothing is told so. A session working in a
tree the host has not seen runs the same mirrored check many times, and an answer on every call
would be the same sentence each time, shown to the person rather than to the session.

The cadence is the guard's rule and nothing a project states, so it is at
[`schema.md § 18 → How often an answer that holds the call to nothing is said`](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#how-often-an-answer-that-holds-the-call-to-nothing-is-said):
said where it is first given and again where it changes, per session and per tree, with a refusal
never among the answers that go quiet. What is remembered is the last answer and not every answer,
because a tree that is edited, pushed and edited again has returned to an answer the person should
hear again. The remembering sits in the shared reader beside the once-per-session claim of § 19, as
a second name under the same per-session store.
