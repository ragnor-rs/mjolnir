## The facet against the workflow files it describes

`plugins/mjolnir/scripts/check_host_checks.py --self-test` runs in the `Host checks drift`
workflow, with no credential and no network. The rule is
[schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions).

Its subject is the rest of `.github/workflows/`, its own entry included: the *statement* of what
the host runs. It needs no run and asks the host nothing — the configuration and the files beside
it are the whole input — which is why it can be a host check at all.

What it holds: the **name** an entry is keyed on, the **triggers** that start the run, the **paths**
a run covers and in which of the two senses — each in both directions, because neither shows from
the other's output, and a rename is at once an entry naming a run the host does not make and a run
no entry names. And the **jobs** an entry names where it states that form, one way only: a job the
file defines and no member names is the ordinary case rather than drift ([schema §
2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command)).
The kind is **computed**: two statements of one fact, compared. Where the host's definitions are not
files a reader can open, the comparison is undeterminable whole and the run says so.

Where several checks share a job, its **steps** are compared as well, both ways
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#several-checks-in-one-job-each-a-named-step)): a stated step
the file does not have, a step that runs something after the first check and no entry states, a name
two steps carry, a check without the one condition that keeps an earlier failure from stopping it,
and one with `continue-on-error`, which would show its failure as a success. Each is planted.

Where a project selects its checks by what a change can break, the **change filter** is compared too
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)).
The file's filter under `pull_request` has to list what the entry's checks watch, with no file more
and none fewer, and a filter under any other event is red, since the run after a merge starts every
check. A filter left in a file whose lists filter nothing is red too. A step of a shared job may
then carry a second form of its condition, which names that check and no other. With the setting off
no filter is asked for, and the second form is refused.

Another dimension is not an entry's: each job's own `runs-on` and `timeout-minutes` and each
workflow's concurrency group, held to `host.runner`
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#where-the-hosts-jobs-run)). On this repository it
holds nothing, and the run says so: this project states no `host.runner`, so it has declared the
host kind's own default — which that section keeps off the surface — and there is no label, budget
or group for a file to be held to. A check that guessed the default would report drift on a
project that is correct, so the green side of that silence is a plant of its own below.

Nothing about the facet is read in this check's own file
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)).
The entries come from `config.defined_runs()`, every refusal § 2 carries living in that one walk, and
the parse of `<event>(<types>) -> <ref>` is `config.parse_trigger` — a second spelling of either
being the two-vocabularies defect this surface refuses one facet over, arriving as behaviour
instead of as text.

It takes the per-entry accessor and the consumer beside it the per-command one, both off the same
walk: an entry mirroring no local command yields no record per command and is still a run the host
makes, so a per-command view would hide the entries this check's second direction exists to find
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)).

Each of the three answers is planted, and so is the fourth reading:

- **Violations that must redden**: a rename read from each end, an entry naming no definition, a
  definition no entry names, a trigger each side states and the other does not, a type clause and a
  ref the file does not state, a path filter on each side alone, two spellings of one filter, an
  excluding filter on each side alone, one filter written in the two senses, two excluding filters
  spelled differently, a job no file defines, a top-level key named as a job, and other paths than
  the file's beside a bare `workflow_dispatch`. Where the checks are selected: a watched file the
  filter lacks, a filter on a file no check watches, a stated list the file does not filter on, a
  filter under a push, a filter left with the setting off or beside a check that states no list, a
  step whose condition names another check, and a step that waits to be
  selected with the setting off. And on the runner dimension, each on a planted
  statement the files were first put in agreement with: a job on another label, a job naming none,
  a job on another budget, a job with nothing bounding it, a workflow in another group, a group
  that cancels nothing in progress and so retires nothing, and a workflow with no group at all;
  and under `supersedes: {per: pull_request}`, a named group, a group per ref, a group per head
  branch, and the stated group cancelling nothing in progress.
- **Absences that must be reported and must *not* arrive as drift**: a host kind whose definitions
  are not files, a definition stating no name, one that is not valid YAML, one that could not be
  opened, an event block filtered on a key no pattern can state, one stating both senses of a path
  filter at once, one whose path key carries no glob, a workflow filtering its events in one sense
  each, a workflow filtering its events differently from one another — a filtered event beside a
  bare `workflow_dispatch` is not that — an entry stating no `triggers`, a
  trigger the grammar does not parse, a job filter the host kind carries nowhere, and — on the
  runner dimension — a label chosen when the run starts, a set of labels where the facet states
  one, a budget the host evaluates, a concurrency group it evaluates where the facet names a group,
  and a
  concurrency group the file states on a job rather than on the workflow — the host carries the key
  at both levels, and read at the workflow alone such a file would report a correct project wrong.
- **Subject readings**: nothing stated beside nothing defined, which is *no subject*; and an empty
  facet with definitions behind it, which is drift rather than a project standing down.
- **Exemptions that must stay green**, among them a trigger list and a type clause in an order no
  file is in, since both sides state sets; a definition's own job that no member names; two
  members naming one job; a runner stated with every job meeting it; a filtered `pull_request`
  beside a bare `workflow_dispatch`; a `pull_request` filtered on what its checks watch beside an
  unfiltered push; a shared job that selects its checks, and one that runs each check it could
  select; a group per pull request stated with every workflow in it, and
  that group with its expressions spaced otherwise; and **no runner stated while
  the files say whatever they like**, which is the arm this repository is in and the one a guessed
  default would redden
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#where-the-hosts-jobs-run)).

Two breaks redden that last exemption: the label comparison's *no statement* arm replaced by a
guessed `ubuntu-latest`, and the budget comparison's arm replaced by a guessed thirty minutes, which
reddens the suite's **baseline** too. The group arm alone is not covered by disabling, a plant that
states no supersession group having no group divergence to be found; it is the same guard and the
same three lines.

An absence plant asserts two things: that the dimension is reported, and that it does *not* arrive
in the problem list
([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)).
Three of them need the suspension rules to hold that second half. A definition whose name cannot be
read takes every entry keyed on it out of the name comparison, so the entry reads as naming nothing
unless the comparison stands down; and a workflow excluding a set of refs has the refs it *can*
state compared, so a correct entry is reported wrong unless the dimension is dropped. Each is drift
on the strength of what the check could not establish — the one outcome
[ruling 15](../divergences-and-rulings/11-4-the-rulings-part-8.md#where-a-ruling-stands-against-a-stated-counter-argument) rules
out.

The reader's cost is asserted, per the red-believable rule at [schema § The
loop](../../plugins/mjolnir/config/schema/03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable)
— a property no problem list can carry. An adversarial definition — a thousand refs under one event,
blank lines inside the block and left-margin keys after it — is read under an enforced wall clock
that fails the run, with its answer asserted beside it, since a reader can be fast and wrong. A
pattern that can backtrack exponentially is a gate that hangs the session it runs in rather than
reddening, and defeating the budget reddens the assertion.

The shape it guards against is a pattern whose repetition is not line-anchored — `\s` matching a
newline, so a blank line cannot be a repetition of its own and is glued to the line after it. Such a
pattern has no reachable stopping point at a left-margin line, and proves its failure by
partitioning the rest of the file, at a cost that multiplies with every line added to the block.

### What this check deliberately does not hold

- **Which side is wrong, and nothing is ever written**
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)).
  A check that repaired a facet would have to be believed about a repository's continuous
  integration, and one that repaired a workflow file would be editing what the host executes. The
  run names both statements and stops.
- **The command an entry mirrors.** The mapping from a run to the command it duplicates is
  configured and never inferred
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)), so comparing `mirrors` against a
  step's `run:` is the one dimension this check may not add. Every workflow file here says so in a
  comment beside the step, which is where that pair is held. For a check of a shared job this
  repository's own `tools/check_single_source.py` compares the two, since here they are one string.
- **Whether a workflow does what its name says.** The names, triggers, filters, job ids, runner
  labels, budgets and concurrency groups are compared, and the names and conditions of the steps
  several checks share; what a step runs is not compared.
- **Where the jobs run, on a project that states no runner.** The host kind's own default label
  is not on the configuration surface and is not in this check either
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#where-the-hosts-jobs-run)), so the dimension
  has no subject rather than a guessed one, and the run prints the absence in its own line.
- **A workflow the host runs from outside this directory.** A reusable workflow called from
  another repository, or one the host synthesises, is not a file here and is not in the subject.
- **Whether a trigger is one the host accepts.** The event vocabulary stays the host's
  ([schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)),
  so a pattern naming a webhook that is not a trigger is compared like any other and is refused by
  the host as the file loads, not here.
- **The order the entries are written in.** This project lists them in the order their files sort,
  and that is a property of the file rather than a rule of the surface — as is the habit of giving
  a workflow and its single job the same name. Neither is held.
