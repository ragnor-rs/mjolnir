## A tier that executed nothing, and the build that said so

The tier in question is the one whose dependency is **stood up** rather than deployed — a store the
subject talks to over its real protocol, created for the run. It is the only tier that can degrade
to nothing at all while reporting success, because the thing it needs is created by the run, so its
absence is a condition the runner handles and not a connection that fails.

The dependency arrives two ways, and the split decides who can answer the tier at all:

| how the dependency arrives | what the absence looks like |
|---|---|
| the **run** stands up its own container | the host answers only where its runner has a container daemon; locally, a missing daemon and a silent suite read alike |
| the **host** supplies a service beside the run | the local run skips silently, and the suite's own gate is one environment variable |

So «the host cannot run this tier» is false here, which is why this is not the unrunnable-tier axis
one tier down: the host usually *can*, and the defect is that it says so whether or not it did
([`schema.md § 16`](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)).

**What it costs.** Suites gated on a single environment variable abort as *skipped* without it while
the aggregate build still reports success — so a green build says nothing about the rules those
suites exist for. A workflow can supply a service beside the run and **fail the build when any suite
it names reports zero tests or any skip**. That rule is a list of names rather than a property of a
suite, so a gated suite missing from it is exactly as silent as having no service container.

**Why the count, and why it is not a coverage figure.** A dependency-gated suite's degradation is
*designed* to be quiet: skipping is the correct behaviour for a case whose dependency is absent, and
the defect is the aggregate reporting a pass. So what separates the two is arithmetic the run
already has — how many executed, how many skipped and what each skip wanted, against how many the
tree declares. The rule stops at one floor rather than becoming a percentage: a threshold
reddens on the count being wrong, which is a defect in the declaration rather than in the tier, and
a check that reddens on a figure nobody maintains is the check somebody turns off. What the rule is
therefore held to is the surface's
([`schema.md § 16`](../../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)).

**Why it generalises and the commands do not.** How many cases a tree holds and what a run printed
are each one project's command, written in that project's own runner; *did anything execute* is
neither, and asking it needs two numbers. So the facet states the commands and the floor, and the
procedure does the arithmetic — naming no runner, no task name and no report format, which is the
same boundary the local-check and unrunnable-tier facets sit on.

**Why it is a host check rather than a local one.** For the reason
[the register one](15-the-register-nothing-compared-to-the-suite.md#the-register-nothing-compared-to-the-suite) is: a command the host already runs is refused as a local check by
[`schema.md § 17`](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#a-local-check-the-host-already-runs-is-a-misconfiguration),
and this is the cheap half — two numbers — of a tier whose expensive half is the run itself. And
the honesty it adds is pointed at the **host's** verdict, where the four-valued rules already
landed stop: a job whose every step ran and whose suite executed zero cases satisfies all of their
preconditions and reads green.
