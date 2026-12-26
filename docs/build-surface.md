# Why the build half of the surface says so little

Every rule and flow is stated in
[`../plugins/mjolnir/config/schema.md`](../plugins/mjolnir/config/schema.md). This document is the
build-half counterpart of [`configuration-surface.md`](configuration-surface.md), which gives the
reasons for the process axes: this one gives the reasons for what the surface says, and does not
say, about how a project **builds, checks and deploys**. Each decision names the schema section or
the work item it bears on, and none names or describes another project. A preference, where two
options are honest, is labelled where it stands.

Three facets touch this axis: the local verdict and its conditions, the command root, and the tiers
a host cannot run.

## A verdict is a command, a root, and a condition

A verdict is an entry point's exit status, together with the directory it ran in and what had to
hold for it to count. The root is a value of its own because each of these can be true of a project:

- every command runs at the code root and takes paths as arguments;
- a build runs at the code root while one package root holds a suite of its own, reached by setting
  a working directory;
- the code root carries no manifest at all, so no command is valid there and each package root has
  its own;
- the code is in several repositories nested under a checkout that holds none of it, each with its
  own host, checks and verdict set;
- the root is a directory **inside a running container**.

**A command root is not a code root**, which is
[`schema § 1 → A command root is not a code root`](../plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root).
With two package roots, the same command name can be **present in both and mean different things** —
a fixer in one root and a pure check in the other — and the test runner can be in one root with the
type checker and the style linter in the other.

**"The code root" is a question the repository collection answers before a command root can.** Where
a project carries more than one code repository, the whole loop runs against several hosts, disjoint
check sets and several branch models. The collection sits below the branch-model and `host.checks`
axes rather than above them. Nested repositories with no outer repository at all are the shape a
single path cannot state even once. What answers all of it on the surface is
[`schema § 1 → A project's code is not always one repository`](../plugins/mjolnir/config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository),
whose named roots carry the path, the host with its checks, and the branch model per repository.

**A root can be no directory of any checkout.** Where lint targets and a local runner reach their
tools through a container exec, the directory they pass is a path inside the image, and the
container is identified by a name read out of an environment file rather than written down. A
command root stated as a `path` relative to the code root cannot state this one. What answers it on
the surface is the same section's second field — the form a command in that root is run through,
with the command's place inside it stated — and `path` being absent where the form reaches the root.

**The root can decide the verdict rather than merely locate it.** A linter run from a subdirectory
may not reproduce the pull request's finding, where the host's own invocation — from the repository
root, with the configuration passed explicitly — does. A local pass obtained the other way is not
the same claim, so the root an entry states is the one that produces the verdict anybody reads, not
merely a root the command will run in — a rule addressed to whoever writes the configuration,
nothing here telling the two roots apart mechanically.

**One command name can be a verdict in one root and work in the other.** `npm run lint` may be
`eslint --fix` in one package root and a pure check in the other, and telling the two apart needs a
path heuristic more fragile than the duplicate run it would prevent. A facet that
states a command per root without stating whether that command *judges* or *changes* the tree
cannot express this, and
[`schema § 13`](../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
is where the distinction matters, because a `done:` check reads a verdict.

## What a pass does not prove: six shapes

[#66](https://github.com/ragnor-rs/mjolnir/issues/66) named two of these; the facet they were
written into is
[`schema § 17`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts).
The shapes are:

| the shape | how it happens | what defeats it |
|---|---|---|
| a **replay** — the build reports work it did not do | the build cache is switched on in a properties file and nothing in the stated gating command defeats it; a flag whose subject is the build *daemon* does not | not a flag: the cache and the incremental state, each named |
| a **suite that never ran** — its dependency was absent and skipping is correct | suites gated on an environment variable nobody set, [covered in the sibling document](configuration-surface.md#a-tier-that-executed-nothing-and-the-build-that-said-so) rather than here | the executed count, which is [`schema § 16`](../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran) |
| the **wrong root** | only the host's invocation reproduces the finding | the root, as above |
| the **wrong tree** | a constant container name sends every exec to whichever stack holds that name — the linters then report on another branch and exit zero | [`schema § 10 → Which tree a verdict belongs to`](../plugins/mjolnir/config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to) |
| a command that **repairs what it judges** | the command carries `--fix` or `--write`, or a host workflow runs the rewriting form and reports the diff | nothing in the facet today |
| a **deploy** that replays | a named volume over the content directory is seeded from the image only while it is empty, so a deploy pulls a new image and serves the old code | emptying the volume — a state to destroy, not a form of a command |

A form of the command cannot be what defeats staleness. Two staleness defeats
are not forms of anything: a volume that has to be removed first, and a
generated source tree that has to be rebuilt before the type checker is believable. A string naming
a flag expresses neither. What the facet says instead is
[`schema § 17 → What a pass does not prove`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#what-a-pass-does-not-prove-and-the-command-that-defeats-a-stale-one):
`invalidate` is a **command**, absent where nothing can go stale.

None of that changes what the procedure may know, by
[`schema § What the procedure models`](../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
each of these is a command or a state the project names, and the procedure runs it and reads an exit
status.

## Preconditions a command does not check itself

Eight classes. The key already exists for one tier —
[`schema § 16`](../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
declares `requires:` and states its form once — and
[`schema § 17`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
reads the same field for a local verdict, where a precondition is one a consumer evaluates. So what
each class **is** decides whether that description holds:

| what the command needs and does not check | example | can a consumer evaluate it |
|---|---|---|
| a container daemon | suites that stand their own store up — [the split the sibling document states](configuration-surface.md#a-tier-that-executed-nothing-and-the-build-that-said-so) | yes; a comment in a host workflow states it to nobody who runs the command |
| a **running container**, not merely a daemon | lint targets and a local runner that exec into the app container | yes |
| a tool on PATH for an unrelated module | an aggregate test task that needs npm present even for a change that touches only the JVM side | yes |
| a generated source tree | a message catalogue compiled in the step before the type check | yes |
| an environment file | an image build step that copies the example into place first | yes |
| an environment variable read at collection | a gate on some suites, or a suite's own refusal to run anywhere but one target | yes |
| a credential | a user-account session, a model credential, a password for a staging site | only as presence, never as validity |
| a browser on the machine | an acceptance run that is deliberately not a container target | yes |

**A missing precondition is a third value.** A runner records a check whose tool is absent as a skip
with a status of its own — *a check could not be run, which is not a pass* — and a gate one of whose
assertions was skipped, because the tree it reads is not in the checkout, does not call the run a
clean pass. That is
[`schema § 11 → A report names what it could not establish`](../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish),
and it is the behaviour
[`schema § 17`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
asks of an unmet `requires:`.

**No precondition here is a version.** Every one of the eight classes is a
presence, a state or a credential. Where a version *is* a precondition nothing checks — an image
that fails to pin one tool against another's major version — it is a defect rather than a fact a
role reads: it is read by an image build, never by a role.

## Whether the host's verdict covers this code

A probe answers this before a local check runs. It can refuse the command through a hook, or answer
through a script a role reads, or do both — the script answering the question and the hook acting on
the answer. What such a probe has to tell apart is six conditions:

| the condition | why it is needed |
|---|---|
| an empty check list is **no answer** rather than a pass | it is usually a conflict; and a pending run exits non-zero from the host's own client, so reading that status throws the answer away in the state the question was asked for. It is [`schema § 2`](../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s *absence of signal is not an answer* |
| the run must be for **this commit** | a run for another commit says nothing about this one |
| nothing the change touches is **uncommitted** | the host has never seen those edits |
| the run **executed steps** | a run that started no step proves nothing |
| the mapping is on the **workflow name** and never the job name | two workflows can call their job the same thing — which is § 2's rule |
| a **path-filtered** workflow is read as one | "the pull request has some live check" says nothing about the command in hand |

So the facet is a union to state once, and the four-valued answer [`schema §
2`](../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
carries is one of its inputs, beside the commit, the uncommitted edits and the executed steps.

What to do on uncertainty is not settled by the conditions: run the checks anyway, stand aside with
the reason named, or fail open, because a needless local build costs minutes and blocking the only
available check risks shipping unchecked code. So the facet carries the conditions and
the project carries what to do when one cannot be established.

One further condition is not about the commit at all. Code checks may run only on a pull request
whose base is a release branch — so for an ordinary change into the main line the host runs next to
nothing, and the local verdict is the only verdict there is. The condition is the **base branch**,
which is a property of the change rather than of the command, and [`schema § 2 → What a trigger
states`](../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)
carries the event, the types of it and the ref already; what reads it is [`schema § 17 → Whether the
host's verdict covers this
change`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change),
whose `counts_when` is stated in that same form.

One guard acts on the answer, reading the union above.
[`schema § 18`](../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)
states that act, and it takes four conditions as its own: a run exists for this commit, it
mirrors *this command* by the workflow's name, it saw this code, and it is
operational. It does not take the conclusion, which
[`schema § 2`](../plugins/mjolnir/config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
carries as its fourth precondition. Read through the client's exit status, the conclusion makes the
guard a no-op while the host runs and a blocker once it has finished, that client exiting non-zero
while runs are pending *and* when one has failed. A run that failed has spent the time and answered;
what releases the call afterwards is the edit that follows, which leaves the tree carrying something
the host has not seen.

The four answers are: the run covers this change, it does not, the pull request is conflicted, and
it cannot be determined. *The pull request is conflicted* produces zero runs and reads exactly like
*no run exists* while having the opposite remedy. The facet keeps the two apart rather than folding
the conflict into the absence.

**Who answers the operational question is a choice, and the facet carries both answers.** A project
may own a probe its own tooling already runs, and then there is one implementation of *can the host
run these jobs* and the hook is not a second one; or the guard reads the host. The split is between
one condition and three: whether a run exists, mirrors this
command and saw this code are per-commit facts a project-level
probe cannot answer, so those stay with the guard and only the operational one is delegated, which
is what `operational_when` states.

**What populates the exemption list is one rule.** Only a command producing a verdict and changing
nothing may be refused, and three kinds fail that test: the fixing variants of a project's own
checks, one command that is a fix in one package and a pure check in another, and paid suites the
host never runs at all. The second of those is why the list is configuration rather than a heuristic
— telling the two apart needs a path heuristic more fragile than the duplicate run it would prevent,
which is [`schema § 18 → What may be
guarded`](../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down)'s
own argument. The same subsection states a named override with the user saying why: a fail-open
guard whose evidence is wrong once is a guard somebody deletes, and a deleted guard holds nothing
afterwards.

## The tiers, what each needs, and which are asked for

[#60](https://github.com/ragnor-rs/mjolnir/issues/60) offers five needs as a vocabulary —
host-runnable, a deploy, a credential, material, money. **A deploy** is a target that has to be
running; **a credential** is an account, a session or a password; **material** is what a case is
asked about, and a case whose subject is absent from it answers indistinguishably from a broken
path; **money** is a paid model or service.

[`schema § 31`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)
differs from the item as filed on the retired need, on what an
entry is, on where a verdict comes from, and on what is asked for. Each has a heading below; the
rules are stated in the schema.

What a tier can need, and why it is asked for or refused:

| a suite | what it can need | why it may be asked for rather than automatic | why it may be refused outright |
|---|---|---|---|
| unit, or a project's suites over its **own checkers** | nothing | — | — |
| integration against a store | a store the host supplies as a service, or a container daemon so the run can stand its own up | — | — |
| end to end, driven through a browser, an account or a bot | a running site or a deployed stack, a browser on the machine, a credential, and material a case can be asked about — an argument of the run and never configuration, since a stored one rots into a silent skip | the run takes the target under test as a required argument, or no workflow runs it | it writes to a real account or to production |
| an evaluation or a live-model harness | a deployed stack, a model credential, indexed material | it spends money against a finite budget | the target's quota is the one that caps throughput |
| a manual checklist | a person | a person performs it | — |

### The first difference: `host_runnable` was never a property of a tier

The first of the five needs is refused by name ([`§ 31 → Why host_runnable is not one of the
needs`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#why-host_runnable-is-not-one-of-the-needs)).
A store may be one **the host supplies as a service**, or a container daemon may be there so the
**run** can stand its own up. That is one tier whose dependency arrives two ways, so *the host
cannot run this tier* is false for the first and conditional for the second — and a need spelled
`host_runnable` encodes a binary that does not hold.

So the facet carries `dependency` as the need and `stood_up_by` as who supplies it, and refuses the
retired word by name, because it is the spelling an adopter reading #60 would write — the item
offers it in its own list of five.

### The second difference: the four names are a cross-product, not a taxonomy

#60 refuses «a tier taxonomy imposed on adopters», and the four names everyone already uses survive
that refusal only because they are **derivable**: what a suite depends on is one axis and
[`schema § 13`](../plugins/mjolnir/config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
`answered_by` is the other —
[`§ 31 → The four values are derived`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-four-values-are-derived-so-no-adopter-adopts-a-vocabulary)
states the rule and holds each entry to its own name.

The entry is a *suite* rather than a tier. A project can have two suites of one tier that differ in
both needs and starting; keyed on the tier, it could state only one of them. So the entry is a
suite, its identity is its verdict source, and several entries may share a tier.

The tier word is never the project's
([`§ 31 → The four values are derived`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-four-values-are-derived-so-no-adopter-adopts-a-vocabulary)).
A browser-driven suite that nobody judges may be called «the acceptance scenarios», and it is this
surface's `end_to_end`; taking the project's word for it files two different tiers under the
person-judged name.

### The third difference: where a tier's verdict comes from

#60's own comment leaves one question open and asks for it to be settled inside the item: does a
tier carry a configured *name → (invocation, command root)* entry, or does the toolkit call an
opaque project-supplied entry point and read its exit status?

It is neither: both answers add a second spelling of a command this surface already states once. A
project states its verdict-producing commands in the two places [`schema §
2`](../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s `checks` and [`schema §
17`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s
`checks_local` already model, and needs no third. What the facet does with that is [`§ 31 → Where a
tier's verdict comes
from`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#where-a-tiers-verdict-comes-from-and-the-tier-that-has-none)'s.

The same subsection states the sourceless entry's reading, which keeps the absence rule the item's
comment says must not weaken. One tier has no source by construction, the person-judged one: a
machine verdict read for it is the failure § 13 calls indistinguishable from success, a different
mistake from that section's *check somebody turns off*. A person-judged tier can also be a practice
no file mentions, so its absence from a project's files does not show it is absent.

### The fourth difference: what is asked for, and what is refused outright

A suite is asked for rather than automatic for different reasons: money, an argument the run refuses
to default, no workflow that runs it, or a deliberate omission. So *opt-in* is a property a project
states rather than one derivable from a cost, which is why the facet carries the key instead of
reading a price.

The rail that performs an asking already exists and reads commands, which is
[`schema § 19`](../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
— so the facet states that a suite is opt-in and leaves the asking there:
[`§ 31 → An opt-in tier is never started without being asked for`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#an-opt-in-tier-is-never-started-without-being-asked-for).
It does not compare the two: a single runner may invoke cheap suites and a paid tier alike,
which is what makes a § 19 entry match arguments as well as a command — so a tier's one command
could not be held against that list without a second implementation of the matching.

A suite is refused outright for unrelated reasons: writing to a real third-party
account, or a quota that caps throughput. The refusal is an act and the
target vocabulary is somebody else's —
[`§ 31 → Which target a tier is refused against`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#which-target-a-tier-is-refused-against)
holds an entry to being a name and nothing more, because what a deploy target *is* on this surface
is #63's and that item disagrees with itself.

The facet also states how a tier is *selected*, which is
[`§ 31 → What a tier states about its own cases`](../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#what-a-tier-states-about-its-own-cases-and-what-it-costs-to-state-nothing)'s.
Three mechanisms:

- **by marker** — a case declares a marker for what it reaches, and the host selects
  the complement; a case that grows a dependency on the world drops out by declaring a marker, and a
  list of file names would go stale silently in both directions.
- **by a named list** — the run asserts, suite by suite, that each named one produced a report with
  tests and no skips. What that costs is
  [stated in the sibling document](configuration-surface.md#a-tier-that-executed-nothing-and-the-build-that-said-so),
  and is not restated here.
- **by what the run found** — the run skips the cases whose dependency is absent and
  **lists them rather than counting them as passed**, or drops the cases that need material when the
  index has not caught up, selected by the marker each carries rather than by name.

So a partial run reports in two forms — skipped-and-listed, and dropped-by-criterion — and
the floor that catches the third case is already surface at
[`schema § 16`](../plugins/mjolnir/config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran).
A preference, labelled: of the three selection mechanisms, marker and named list are both honest
and the choice between them is a project's, so nothing here recommends one. Of the three, a named
list can go stale without saying so — a suite added and not named drops out — and that is the fact
the same subsection is built on.

**A project with checkers and no product tests is not a project with no tier.** Its instructions may
say it has no automated tests while suites hold each of its own checkers to the violation it must
redden on, and the surface would read those suites as absent if it took the prose's word. What
follows from having no suite that could fail a bad release — a manual release trigger, say — is the
project's to state. A coverage rule is a check over the **diff** rather than over a run: a change in
behaviour with no scenario and no register entry fails it. Where it is a host check, a local runner
that mirrors it matters, because a check the host already runs is refused as a `done:` entry. That is
[`schema § 15`](../plugins/mjolnir/config/schema/18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded).

## What is pinned, and where

A project pins its tools in many places: a build tool in its wrapper's properties file or nowhere, a
language runtime in a toolchain declaration, a runtime-version file, a host workflow's setup step or
an image, a linter in a manifest, a lockfile or the workflow that installs it, and its dependencies
in a lockfile or not at all.

What each choice costs is the project's to weigh. A build whose dependencies are not locked is
reproducible to the versions its manifests name and no further. An unpinned linter reddens the build
on a day nobody changed any code, which teaches people that red means "try again". The host's own
actions can be pinned by digest rather than by tag, because a tag is mutable and an action can be
compromised.

One runtime can also be stated **twice with two different values**, by two workflows in one
repository. That case does not defeat the non-goal ruling below. Nothing
reads either value to decide what to do next, so the disagreement is invisible to every role and is
the project's own to settle inside the commands it already runs; a key would record the
disagreement without resolving it.

**Where a version string lives is a different question, and the answers have two ends.** A project
may carry a declared list of release files — some of them patterns, one a kind the release step
knows how to write, one marked optional — which is
[#36](https://github.com/ragnor-rs/mjolnir/issues/36)'s subject. Or the code is the
artifact, an image is a build product, and a deployment is identified by the commit it was built
from. The two are not in conflict — they are the two ends of #36's axis.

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
[`schema § What the procedure models`](../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
a dispatch and a configured pipeline are both reached by a command, which is what the boundary
already says configuration carries. What this rules out is an assumption of a **file**.

**The facet that reads this is
[`schema § 33`](../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)**,
and this section is one of the two it rests on — this page is about what a project *builds and
deploys with*, and the carrier side about what a deploy *role* does
([the carrier side](configuration-surface.md#what-a-deploy-role-has-to-do-and-what-its-targets-differ-in)).
The carrier side adds a third shape this page cannot see: a
target a project rules a *person* performs, which looks from the build side exactly like a tag push
nobody automated.

## The toolchain version is a non-goal, and the boundary is where that is stated

Does a runtime or toolchain version belong on the surface? Run the boundary's own test — does any
role read it to decide what to do next — against everything a project pins:

- a build-tool version is read by the wrapper the project ships;
- a language runtime is read by the build's toolchain declaration, the host workflow's setup step,
  or the image;
- a linter version is read by the command that installs it, inside the mirrored command;
- a release file's version string is read by the project's own release step, which is #36's.

No role reads any of them, and the preconditions a command does not check for itself are
presences, states and credentials rather than versions — so a version is not a `requires:` entry
either. It is a non-goal, stated at
[`schema § What the procedure models`](../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
with the other facts a project's own command reads, and no key is owed for it.

The argument for the opposite answer is a triple. Three parts of the surface separately know which
tools a project builds and tests with —
the capacity probe at
[`schema § 10 → Exclusive resources`](../plugins/mjolnir/config/schema/13-s10-branch-model.md#exclusive-resources), the
spend guard's argument shape at
[`schema § 19`](../plugins/mjolnir/config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
and the deploy script (#13) — which reads like three copies of
one fact and therefore like a reason to declare the toolchain once. None of the three is derivable
from a toolchain name:

- the capacity rule is not *the build tool* but **busy daemons plus leases too young to have
  registered one, held to a cap** — a sum rather than a maximum, because a build started outside the
  loop holds a daemon with no lease while one just launched holds a lease with no daemon yet, and
  reading it as a maximum lets one more through than the cap allows;
- the spend rule is one **argument shape** of a runner that may also run cheap suites,
  so the tool name does not separate the paid call from the free one;
- the deploy script is hosts, services and secrets, none of which a toolchain states.

A declared toolchain would therefore be a fourth statement beside three irreducible ones — a copy to
keep in sync. So each of the three stays where it is, and nothing in the toolkit branches on what a
probe is probing:
[`schema § 7 → A lease on an exclusive resource`](../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
is where that is stated for the one of the three this surface carries a key for.

## What this does not add

- **No new axis.** Every decision above lands on a facet that exists or on an open item for one.
- **No facet per stack.** That a tool or manifest name may not appear in a carrier's text is
  [`schema § What the procedure models`](../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s
  already, which also says the classes live in #19's sweep rather than on the surface; the sweep's
  stack class is in force, and nothing here asks for another ruling about it.
- **No second ordered list.** The conditions under which a verdict counts are one facet's five keys
  ([`schema § 17`](../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)),
  not a predicate list beside
  [`schema § 5`](../plugins/mjolnir/config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list).
- **The commands stay project-local.** Command sets from different stacks have nothing in common
  but their shape, which is the reason for that boundary.
