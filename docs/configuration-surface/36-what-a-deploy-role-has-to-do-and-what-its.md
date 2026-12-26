## What a deploy role has to do, and what its targets differ in

A carrier that deploys may be named for the environment or the act, in no form of the word *deploy*,
and one project can have several. What reaching a target invokes differs in kind: the project's own
command; a hosted build configured by a file the service executes, with **no script in the
repository**; a dispatch with typed inputs; or a tag push **handed to a person**, with no dispatch
form at all. How long a carrier is says nothing about how irreversible its target is.

### The clauses of the deploy role

| the clause | how it stands |
|---|---|
| confirm intent and name the target | always |
| an explicit go, *for this deploy* | on a live target and on any dispatch; an earlier go does not carry |
| read-only preflight | always, except for a write that has to precede the gate, for a stated reason |
| verify, rather than reading the exit status | always |
| report what was rebuilt, and what failed with its log tail | always |
| hosts, services, secrets and build steps stay local | always |
| tier selection | ⛔ on the surface — [`§ 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) states which tiers a project has, what each needs, whether it is asked for, how its cases are selected and which targets refuse it; each tier's own **command** is what stays local |

The boundary clause is
[`schema.md § What the procedure models`](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).
Every host address, service name, credential path, image reference, container name, queue, health
endpoint and suite invocation is the project's own.

### What a target differs in, and why each difference is a key

«A project whose deploy is one script keeps that script» describes only some targets. Another has no
script in the repository — its deploy is a configuration a hosted service executes, or a run the
host makes — and a command can need others sourced before it. The build side says the same ([*Where
a deploy lives*](../build-surface/07-where-a-deploy-lives.md#where-a-deploy-lives)); the carrier side adds a third shape: a
target a project rules **a person performs**, a decision stated beside its reason (the act spends a
version for ever), not the absent case of a capability. Hence
[`schema.md § 33 → The three shapes a target is reached by`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by).

A go can be wanted on every target, staging environments included; a target that is free to run is
typically a stack the session is the only user of. So *not production* is not the test, and a key
naming what is live would be silent on the target nobody has thought about — the key is written in
the negative, as in
[`§ 21`](../../plugins/mjolnir/config/schema/24-s21-a-command-that-could-open-a-session-on-a.md#the-machines-named-are-the-ones-that-are-not-live),
at
[`§ 33 → Which target, and what makes one live`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live).
Liveness decides whether the ask is put at all, the only test
[`§ The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)
admits for one.
[`§ 29`](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go)'s
refusal stays unconditional beside it: it sits on the operation and reads no facet.

The go has to name something a gate can read back — the binding at
[`schema.md § 29 → A dispatch and a re-run are the only writes`](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go).
The question carries what the act turns on (the version, the flags, the target, the batch), and a
record can be written only when the answer names the version, with a guard refusing the act without
it. The act can be a tag push, not a dispatch, so the binding is a property of the act rather than
of the port.

A role normally writes nothing before the go. The exception is a run that asserts the released
commit is contained in a long-lived branch and refuses otherwise, with the version already spent:
that branch has to be advanced first. Moving the branch back is no repair, so the surface places the
write outside the preflight and asks for the window it opens to be named:
[`§ 33 → What runs before the target is confirmed`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-runs-before-the-target-is-confirmed-and-what-it-may-not-do).
The thing about to be invoked is established first, because it can be missing in ways the invocation
does not explain: a secrets file absent; or a workflow present on the dispatched ref and absent from
the host's own registry, which the host refuses with a message naming neither the ref nor the file.

The tracker write is stated in [`schema.md §
33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes).
A deploy that moves an item writes exactly one forward edge, and one project can write two different
ones from two targets — so the status a deploy advances to is a property of the target, which is the
second reason the facet is a list.

The role an item must already hold is derived: the status immediately before the advance in
[`§ 4.2`](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s
own order, including in a project whose ladder has no deployed status and whose target steps an item
straight from code landed to finished. A project whose batch is drawn from further back would make
it a key.

### The batch, and the two assemblies that lose an item

Advancing an item on its status alone moves a card whose code never reached the branch. A project
narrows the status list by a test of its own — owned commits on the integration branch, a fix
version with the commits verified in the log, a milestone, a commit list — so
[`schema.md § 33 → The batch`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)
makes the narrowing a command and states what it is asked, not how it answers.

A batch narrowed by a *range* rather than by membership loses items. A batch computed from *what
changed since the last deploy* answers no for an item whose code landed earlier, so an item that
stepped back out of a later role, its code in the branch for weeks, is in no batch and no batch
report. The visible symptom is a merged pull request in neither the list nor a later one. Hence the
rule at
[`§ 33 → The batch`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong),
and the limit beside it: nothing here checks the command, which is
[`§ 12`](../../plugins/mjolnir/config/schema/15-s12-ordering.md#12-ordering)'s position for its own.

### What the reading settles about the trigger that was left out

[`§ 32`](../../plugins/mjolnir/config/schema/35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)
leaves out a deploy that fails after the advance was already written. The state is unreachable by
construction where the advance is written after the deploy it advances on has been verified. A
project whose advance runs first would add it. That test is the one `claim_released` entered the set
on, the advance in its case being the procedure's own at the claim.

### What a deploy verifies

The invocation's own answer is not the delivery. A build a service reports successful can ship one
of two halves, because it is pointed at the wrong configuration. A container reported healthy can be
mid-load and refusing every request, its liveness check deliberately saying nothing about readiness.
A suite can exit zero having deselected the cases that needed material. Three failures, one shape,
which makes
[`§ 33 → What a deploy verifies`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-deploy-verifies-and-what-it-reports)
a rule rather than three cautions.

A command finishing is not a step finishing, where a command queues work and exits ahead of it; such
a step has a reading of its own to judge progress by. The report names what it could not establish —
every skipped scenario, every item left behind, every step still running, and what the deploy left
standing — which is
[`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s
rule with this role's own list under it.

Whether the target list is a project's or a code root's is
[`Which repository an act is in`](#which-repository-an-act-is-in-and-why-it-is-not-the-lists-own-axis),
and
[`Publishing a release`](37-publishing-a-release-the-two-writers-and.md#publishing-a-release-the-two-writers-and-the-precondition-that-holds-a-target)
settles which subset of a grouping a target advances.

### Which repository an act is in, and why it is not the list's own axis

The list is the project's and the repository is the entry's, at
[`§ 33 → Which repository a target's act happens in`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-repository-a-targets-act-happens-in)
against [`§ 1`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s
code roots. The two readings already here answer it.

What rules out nesting is the axis. Nothing requires a deploy to resolve against a directory
([*Where a deploy lives*](../build-surface/07-where-a-deploy-lives.md#where-a-deploy-lives)). A list keyed on the directory
would be keyed on an axis nothing shows targets dividing on, and every fact here is a target's, as
[`§
33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
states.

Nesting would also owe a second rule. `name` is the word a deploy is asked for by, so two roots'
lists would still have to hold their names apart across the project —
[`§ 1`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)'s rule for a command
root's name, for the same reason: one name answering in two places resolves into whichever
repository was read first.

Two repositories of one project can share nothing but the host kind — disjoint check sets, a
different number of long-lived branches each, and a deploy that takes a ref on one side and no ref
at all on the other. Where no skill on the route drives the second repository, its dispatch is by
hand: [ruling (26)](../divergences-and-rulings/04-4-the-rulings.md#4-the-rulings).

The key makes four references resolve per repository, each held in the table at
[`§ 33 → Which repository a target's act happens in`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-repository-a-targets-act-happens-in).
Reproduced on the shipped two-root example, which carries three targets:

| what was read | what it answered before | the probe |
|---|---|---|
| `workflow` | every root's check names at once | its first target names a workflow out of the first repository's checks and its second out of the second's, and each loaded against the union |
| `command_root` | every root's declarations at once | its third target names a command root the **first** repository declares; moved to the second, which declares none, it still loaded |
| `code_root_runs_nothing` | nothing | that first repository states it, and a command target with no root named loaded anyway |
| the repository a dispatch is made against | nothing | — |

Without the last row the deploying role could not run on such a project: its preflight resolves the
entry's command through the reader, and
[`§ 1`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root) states a
command root relative to one repository, so with two carrying the block the reader refuses a
project-level read rather than answering with the first. The value that resolves the call was in no
file this repository ships.

Two shipped examples each stated a
[`§ 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)
tier refused on a target name their own `deploy` did not carry. A tier refused on a word nothing
deploys to reads as refused somewhere and runs against every target, so that facet's entries are
resolved against § 33's own names.
