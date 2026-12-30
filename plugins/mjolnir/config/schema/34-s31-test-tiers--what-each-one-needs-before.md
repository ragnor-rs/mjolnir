## 31. Test tiers — what each one needs before it can run at all

```yaml
test_tiers:
  carrier: list | none      # required; absent_reason
  tiers:                    # required_when: test_tiers.carrier = list
    - tier: integration
      needs: [dependency]
      stood_up_by: run
      started: automatic
      selects: "<the criterion this tier's cases are chosen by>"
      selection_held_by: "<the comparison that holds that criterion to the suite>"
      refused_on: ["<a target this tier is never run against>"]
      workflow: "<the host.checks entry whose run is this tier's verdict>"
      command: "<the checks_local entry whose exit status is this tier's verdict>"
      establish:            # one of this entry's own needs -> how it is read before a launch
        dependency: "<a preflight command whose exit status answers>"
                            # deploy: "<a target whose verify.identity command prints the commit it serves>"
      named:                # optional; how the tests an item names are run, § 55's
        cases: "<the glob a file this suite's cases live in matches>"
        command: "<runs exactly the node ids appended to it, printing § 16's report>"
      affected:             # optional; how the tests a change reaches are run locally
        command: "<runs the tests the told files reach, printing § 16's report>"
        command_root: "<the § 1 package root it runs in>"   # absent where it is the code root
      starts_copy: true     # optional, end_to_end only; its own command starts the running system
      smoke_scenarios: ["<a file, or file::id>"]  # optional, end_to_end only; a medium radius runs them
  full_suite_locally: false # default; true runs a covered suite whole on the session's machine
  remote_end_to_end: false  # default; true lets a change's end-to-end scenarios run remotely
  at_release:               # § 56's; a project that cuts releases states one of the first two
    full_suite: [{tier: "<a tier>"}, {workflow: "<a workflow>"}, {check: "<a check>"}, {command: "<a command>"}]
    no_tests: "<why there are none>"
    smoke: "<the tier a release runs first>"
    item_tests: false
  absent_reason: "…"        # required where the carrier is none
  revisit_when: "…"         # where a trigger for the absence exists
```

The vocabularies an entry draws on, stated once under the keys they belong to — the device
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) uses, for
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s reason: a member of a list
sits at no path a marker can reach.

```yaml
test_tiers:
    tier:        unit | integration | end_to_end | acceptance
    needs:       [dependency, deploy, credential, material, money]
    stood_up_by: run | host
    started:     automatic | asked
```

[§ 2](05-s2-code-host.md#2-code-host) states which verdicts the host's runs own and
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts) every verdict it does not, so
between them every verdict-producing command a project has is stated once. Neither says what a tier
needs before it can run at all, and § 13 names the gap: a check names what it asks about and never
its own preconditions. This section is that axis — the thing a check asks *about*, not another
check.

⛔ The failure it prevents is a tier that was never run reading as a tier that passed. A tier
wanting a deploy, a credential, indexed material or money reports nothing when it has none, and
nothing is read as green. Held by agreement alone, that line has no rail ([the reasons](../../../../docs/build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for)).

So the list is the suites that need something, not an inventory of every suite a project has. A
tier needing nothing is stated only where the project wants its criterion on the record, and a
project with no suite to state writes the absence this section ends with. ⛔ A reader of this facet
therefore never reads it as coverage: what is absent from the list is a suite with nothing to lack,
not a suite nobody wrote.

⛔ A gate is not a tier. The test is whether the run has a set of cases it *selects* — the set a
`selects` criterion is about, the set a partial run drops from, and the set that can go stale. A
gate holds a change's own files to a property and has no such set: its subject is the tree it runs
in. The two can look alike from the configuration, both being `host.checks` entries with a mirrored
command, so the test is what the command is *about*, not what runs it.

⚠️ Carrying planted violations does not make a gate a tier: a check asserting that it reddens on
each of its own plants **selects** none of them — they are written inline, and one that could not
run raises rather than dropping out. A run that *discovers* its cases is a tier, whatever it is
otherwise: a set read off a directory, a package walk or a naming convention is a selection, so a
case that stops matching leaves the run reporting a healthy count over a smaller set. That is the
property, not the subject — this surface's own repository states a `unit` entry for that reason.

⚠️ A gate that reads the host is still a gate: it needs a credential and a reachable host, so it
looks like a suite with a need, but it selects no cases. The distinction is safe because such a gate
already reports its own refusal, naming what it could not establish, by [§ 2](05-s2-code-host.md#2-code-host)'s
absence rule. A project whose gates did **not** refuse that way has a verdict that reads as green on
no evidence — § 2's defect to fix, not a tier to declare here.

### The four values are derived, so no adopter adopts a vocabulary

⛔ This surface imposes no tier taxonomy, and the four names below are not one. They are the
cross-product of two facets that already exist — this one's `needs`, and § 13's `answered_by` — so a
project that already calls its tiers these things states what it already has:

| tier | what it needs | what answers it |
|---|---|---|
| `unit` | nothing the build does not already start | a run |
| `integration` | a dependency stood up for the run, by the run or by the host | a run |
| `end_to_end` | a deployed system, driven through the interface a person uses | a run |
| `acceptance` | a deployed system **and a person looking at it** | a person |

⛔ The reader holds each entry to its own name, so the derivation is a rail: `unit` states no need,
`integration` states `dependency`, `end_to_end` and `acceptance` state `deploy`, and `acceptance`
additionally requires the project's `done:` list to carry a check answered by a person. That is the
whole of what the second column does: it is the derivation's other axis and not a value an entry
carries — there is no key here to write it in, which is why the column says *a run* and *a person*
rather than § 13's own `answered_by` words, which attach to a check and never to a tier.

⛔ An entry is a suite and the tier is its classification, so several entries may share a tier. A
project may run an end-to-end suite and a graded evaluation set — same tier, different needs, one
automatic and one asked for. A shared check asking *did this tier pass* reads every entry classified
under that tier, which lets the answer be *no answer* for one of them.

⛔ The entry's identity is its verdict source, and a source names one entry. Two entries naming one
workflow or one command is one run answering for two suites. A project wanting its tiers answered
apart states a source apart — § 2 admits a check per workflow and § 17 a verdict per command. ⛔ Two
sourceless entries under one tier are refused for the same reason: nothing distinguishes them. On
the person-judged tier a source is refused outright and the **criterion** is the discriminator, so
two such suites stating one `selects` are refused instead — the exemption is narrowed, not switched
off, since exempting the tier whole would admit two byte-identical entries.

A project's own word for a tier never enters. A project may call its browser suite *the acceptance
scenarios*, which is this surface's `end_to_end`; taking the project's word would file two different
tiers under the person-judged name.

### Why `host_runnable` is not one of the needs

```yaml
# procedure: host_runnable
```

⛔ It is refused wherever a configuration states it. *The host cannot run this tier* is not a
property of a tier: a project may have the **host** supply the dependency as a service or stand its
own up inside the run, so the same tier is host-runnable in one project and conditional in another
([the reasons](../../../../docs/build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for)).

⛔ What carries that split is `stood_up_by`, stated exactly where `needs` carries `dependency` —
refused anywhere else, since a tier with no dependency has nobody standing one up. Neither value
makes a tier unrunnable: § 16's arithmetic reads the same either way, that section having ruled that
it does not matter who stands the dependency up.

On an entry that names a source, the value describes that source's own run: a suite is identified
by its verdict source, so the run that source names is the run there is anything to say about. That
settles the case where a project's prose describes the dependency arriving two ways — a service
beside the host's run, a daemon for a local one.

⚠️ On an entry that names none it describes the tier's dependency and nothing about whose run
stands it up: a sourceless entry is legitimate, the person-judged tier has no other shape, and
nothing in this surface resolves the question for one — a reader wanting the answer reads the
project's own commands.

⛔ `needs: []` is a statement, not an unset key: a project whose unit tier needs nothing beyond its
own build says so, and a tier whose needs nobody wrote down reads identically otherwise. ⛔ A need
stated twice is refused, for the reason § 23's repeated third is: the list is a set of things to
lack, and a repeat would be printed twice in the report of what a suite could not get.

### What a tier states about its own cases, and what it costs to state nothing

⛔ `selects` is the criterion a tier's cases are chosen by, written on every entry. There are several
mechanisms and which one a project uses is its own call, so the facet states *that* a tier says how
its cases are chosen and never which mechanism ([the reasons](../../../../docs/build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for)). A count never stands alone: a
partially run tier reports which cases were dropped **and by what criterion**, and a number with no
criterion beside it reads as complete.

`selection_held_by` is the comparison that holds that criterion to the suite, and its absence is a
real configuration with a cost: the criterion is reported **unheld**, and a selection nobody holds
goes stale in both directions — a case nothing selects, and a selection naming a case that is gone
— while continuing to report as complete. ⛔ The absence is the key not being written, and a key
written blank is refused: a comparison named as nothing is not the same statement as no comparison.
§ 15 is such a comparison where a project's criterion is the register itself — a register held to
the case files on disk then holds the criterion. It is not one otherwise: a project selecting by a
marker its cases declare keeps a register this still compares, and nothing in that comparison
reaches the marker.

The counts themselves are § 16's: that facet states what a run declares, what it reports, and the
one floor it judges; what this one adds is the criterion beside the figures. `needs` is not a second
spelling of a `requires`, of which there are two: § 16's hangs on that facet and is a project's own
prose about what its cases want, and § 17's hangs on **one command** and is evaluated there before
that command's verdict counts. `needs` is the closed set above, which is what makes the four names
derivable. ⚠️ Nothing compares any of the three, stated rather than left to be
discovered: a project may write all of them, and a reader finding them inconsistent has found
something this surface does not hold.

⛔ The two facets are held to agreeing about one thing only. § 16 is the facet for a tier whose
dependency is stood up for the run, so a project stating `executed.carrier: command` and naming no
entry whose `needs` carries `dependency` has configured arithmetic over a tier it says it does not
have — refused, naming both keys. The converse is not refused: a project may state the tier and
leave the count unconfigured, which is § 16's own weaker form and is reported there.

### An opt-in tier is never started without being asked for

⛔ `started` is written on every entry but an `acceptance` one, and `asked` is the value that costs
something. A tier can cost real money a run against a budget that can be exhausted ([the reasons](../../../../docs/build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for))
— so a tier that starts itself spends without supervision. Why `acceptance` is excepted is the
verdict subsection's below.

⛔ An entry stating `asked` states a `command`, and the project carries a non-empty
[§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without) deny list — refused
otherwise, naming both keys. That facet's guard is the only mechanism on this surface that performs
an asking, and it reads commands: a suite marked opt-in on a project that denies nothing has
configured a preference that reads as supervision and is none. The asking is recorded where § 19
records it.

⚠️ Whether *this* command is the one that facet denies is not compared. A § 19 entry matches a
command **and its arguments**, so an entry here, which states one command, could only be held
against it by a second implementation of that matching, so what is held is that the rail exists; a
project whose deny list does not reach this command learns it from § 19's own refusal when the
command runs.

⛔ An entry whose verdict is a `workflow` states `automatic`. What starts a host run is the
workflow's own triggers (§ 2), not a key here, so on such an entry the value means *the workflow's
triggers decide*, whatever they are: § 2 admits a workflow that only ever starts on a dispatch,
which is asked for by a person and still states `automatic` here, because the rail § 19 supplies
reads commands rather than workflows.

### Which target a tier is refused against

⛔ `refused_on` is the targets a tier is never run against, and the refusal is an act, not a note.
The reasons can be unrelated to each other — a suite that writes to a real third-party account, and
an environment whose quota is the one that caps throughput — so the key carries a target and never a
reason's vocabulary ([the reasons](../../../../docs/build-surface/05-the-tiers-what-each-needs-and-which-are.md#the-tiers-what-each-needs-and-which-are-asked-for)).

The target vocabulary is not this facet's, and an entry here is **resolved** against it. The entity
a deploy aims at is [§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s, whose list is
the project's
([`Which repository a target's act happens in`](36-s33-the-deploy-targets-and-what-reaching-one.md#which-repository-a-targets-act-happens-in)) and
whose names answer one per target across it, so a name no target carries is refused here with the
names the project states. ⛔ Held to the list and never to a root of it: a tier is the project's
and a target names its own repository, so a tier refused on a target says nothing about which
repository either is in. A project stating `deploy: []` may refuse a tier on nothing.

The roles that launch a tier are the finishing one, for an item's end-to-end scenarios alone and
[before its change is opened](#the-end-to-end-scenarios-a-change-runs-before-it-is-opened),
the reviewing one
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)) and a release at its head
([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)), and the refusal is the launching
role's to perform — ⛔ on a reading, not on this list parsed again: the reader answers whether a
named target refuses a suite, so the role matches no target name of its own. That is why a tier's
record is printable rather than only validated.

### How a need is established before a suite is launched

⛔ A need with no way to establish it is a word, and the reviewing leg reports a need it cannot
establish as unestablished and launches nothing. With `deploy` obliged on every `end_to_end` entry
and nothing on this surface reading it, that tier was unlaunchable by construction, run by hand
outside the loop. `establish` is the way, stated per need, and keyed on the entry's own `needs`.

| need | what establishes it |
|---|---|
| `deploy` | the name of a § 33 target. The commit that target serves is read through [§ 41](44-s41-what-a-deployed-item-is-judged-against.md#identity-and-the-two-readings-of-a-deployed-commit-that-are-wrong)'s `identity`, and the need is established only where that commit **contains** the head read. An older commit is reported naming both commits. An `end_to_end` suite of a change is held more tightly, [below](#the-end-to-end-scenarios-a-change-runs-before-it-is-opened), and so is every suite of a release, by § 56 |
| every other need | a preflight command. Exit 0 establishes the need; any other exit reports it unestablished with the tail of what the command printed |

- **One definition of *the target serves this commit*.** The `deploy` row reuses § 41's `identity`
  rather than stating a second command, so a target named here is held to a `verify.identity`
  entry at load, and a project judging nothing on a target (`verify.carrier: none`) has no way to
  establish `deploy`. *Contains* rather than *equals*, because a target serving a commit past the
  head is serving what is released. A change's end-to-end scenarios are read at *equals*, since a
  later commit can hold another change's repair of what this one broke, and a release's are read the
  same way.
- **A preflight decides nothing but its own need.** It runs in the code root, with the environment
  the role already holds. A credential reaches it that way and never as an argument, by
  [§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary). One command named for several
  needs runs once in a pass.
- **The refusal comes first.** A suite the reading answers `refused` on the target asked about runs
  no preflight. A preflight is a step of a launch, and a refused suite has none.
- **`deploy` is read on the target asked about.** Where the reading names a target the suite is run
  against and `deploy` names another, the need is unestablished: a head served on one target says
  nothing about what the other serves.
- **A command § 19 says spends is not run here.** A preflight, or the `identity` command `deploy`
  reads, is run by the carrier rather than through the harness's tool, so § 19's guard never sees
  it. The carrier asks the same match instead, and a command it matches is not run and leaves its
  need unestablished.
- **Then every need, then [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)'s
  ask.** Only a suite with every need established reaches the ask on a `started: asked` entry, so
  the person is asked about a run that would measure something, and nothing paid starts on a
  preflight that failed.
- **A need with no entry is unestablished**, exactly as it is with no `establish` at all. The key
  is optional, and its absence is the configuration this subsection replaced. One exception, `money`,
  is [the subsection below](#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)'s for a
  change's scenarios and [§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#the-runs-and-the-launch-they-go-through)'s
  for a release's suites.

⛔ Refused at load: an empty mapping; a key naming a need the entry does not state; a value written
blank; a `deploy` naming a target nothing deploys to, a target `verify.identity` states no command
for, or a target the same entry is `refused_on`; and the key on the `acceptance` tier, which nothing
launches.

`plugins/mjolnir/scripts/needs.py` is the one carrier, and
`needs.py establish --tier <tier> --head <the change's head> [--against-target <target>]` is the
reading. It exits 0 where every suite of the tier is established, 1 where any is refused or short of
a need, and 3 where there is nothing to establish: the facet stated absent, no suite of that tier,
or the person-judged tier. ⚠️ 3 is not 0, and the reviewing leg never reads it as needs met.

### The tests a session runs on its own machine

⛔ **The unit tests a change affects run on the session's machine, and are green before the change
is opened.** The host runs nothing until a change exists for it. The host's own checks are unchanged
by it, and the merge still waits for them.

**Where the checks a push starts run here first**
([§ 18](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it),
`host.run_checks_locally`, on where nothing is stated), that pass runs the whole of a suite its
`workflow` mirrors, or names it as not run. The suite is then never run whole by this section too:
its affected command runs and is the quick answer before that pass, and a suite stating none reads
`run before the push` and runs nothing here. `full_suite_locally` decides nothing for such a suite.
The table holds where that setting is off, and for a suite no workflow mirrors.

| The suite states | `full_suite_locally` | What runs, and what [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)'s guard admits |
|---|---|---|
| `affected.command` | `false` | that command |
| `affected.command`, and a `workflow` that mirrors a command or a `command` | `true` | the whole suite runs, and the affected command is admitted too |
| `affected.command` and no whole command | `true` | the affected command, and the reply says there is no whole command to run |
| no `affected`, and a `workflow` that mirrors a command or a `command` | either | the whole suite. With the setting off the reply says that no affected-tests command is stated |
| none of these | either | nothing. The suite is reported as having no way to run locally, naming `affected.command`, and is never reported as passed |

The whole suite is the entry's own `command`, or every command its `workflow`'s `host.checks` entry
mirrors. A `command` two package roots state names neither of them, so that suite has no way to run
either.

Every `unit` suite is covered. An `integration` suite is covered where it states `affected`, and is
otherwise reported as not run. ⛔ The key is refused on the other two tiers, which need a deployed
system. ⛔ It is refused too where it runs a command a host check mirrors whole or as a part, alone,
joined to another, or with a redirection or an assignment beside it: the guard admits what this key
names, so the whole suite written here would run with the setting off.

**The command is told the change in its environment**, and reads the test files it runs from it:

| Variable | What it holds |
|---|---|
| `MJOLNIR_BASE` | the ref the change is measured against, `<remote>/<branch>` |
| `MJOLNIR_CHANGED_FILES` | the path of a file listing every path the change touches, one to a line, relative to the repository's top: committed, staged, edited and untracked, a deleted path, and both names of a renamed one |
| `MJOLNIR_RADIUS` | `small`, `medium` or `large`: how much the change can break, by [§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break). Set only where [§ 2's `selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them) holds and nothing is uncommitted, and `large` where every check runs. A command that is not told it chooses as it does without the setting |

A project whose runner takes a flag writes it: `--base "$MJOLNIR_BASE"`. ⛔ A command that cannot
tell what a file reaches runs everything it covers. Where the change reaches no test it exits 0 and
prints the line `affects no test`, alone on its line.

**What the commands run with is prepared first**, by [§ 2's
`local_environment`](05-s2-code-host.md#2-code-host) where the project states it: once in a run, and
only where a suite has a command to run. A preparation that fails starts none of them.

`plugins/mjolnir/scripts/local_tests.py` is the one carrier: `run` takes the change, runs each
covered suite and keeps the record, and `read` says whether the kept record holds for the tree now.
The record carries each command, its exit status, the commit and the count it executed, in
[§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)'s record store. Each suite reads as one of these:

| Reading | When |
|---|---|
| `passing` | it exited 0 and executed a case |
| `failing` | it exited otherwise, or did not finish |
| `executed nothing` | it exited 0 with a count of zero and did not say why: not a pass |
| `affects no test` | it exited 0 and printed that line, with no case executed: recorded in those words, and no failure |
| `count unread` | it exited 0, and what it printed is no answer in [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s form: no count, two of them, or a skip with no reason. Neither a pass nor a failure |
| `no way to run locally` | the last row of the first table |
| `run before the push` | the checks before a push run it whole, or name it as not run: neither a pass nor a failure here |
| `not established` | the change, a need or the command's root could not be read, what the commands run with could not be prepared, or the command is one the carrier does not start: an opt-in suite, one whose command root is reached through an `invoke` form, or a command [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without) says spends |

The finishing role runs it between the commit and the push. Which of these readings a change opens
over is [§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)'s. The implementing role may run it while it works. Neither act launches a
tier.

### The end-to-end scenarios a change runs before it is opened

⛔ **An item's end-to-end scenarios are run at its commit before its change is opened**, and what a
result does to the opening is [§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)'s. A scenario first run in review finds a broken feature on
a change that is already open. The finishing role runs them after the checks before a push. The
reviewing role reads the results at the change's head and runs again only what a fix put out of
date.

**What is owed.** The scenarios [the item's test
plan](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit)
names and the end-to-end tests
[§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them)
ties to its criteria. Where the register states `covers`
([§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)), the scenarios the
change reaches are owed too, and a touched file that reaches none is named. Where it does not, the
answer says so. ⛔ A planned scenario the commit does not contain is named, and nothing runs: a file
only in the working tree is not in the change. Each scenario runs in the one suite whose
`named.cases` holds it. An item with no test plan still owes the tied scenarios and the reached
ones. A project with no `end_to_end` suite, and a change owing none, are asked for nothing. Where the
project reads how much a change can break, more can be owed, by [the next
subsection](#how-many-scenarios-run-by-how-much-the-change-can-break).

**Where they run.** `test_tiers.remote_end_to_end` is the one setting, and it is `false` where
nothing is stated.

| The setting | What a result is read from |
|---|---|
| `false` | a run on the session's machine, against a copy of the product started from the item's tree at its commit. No host run is read or asked for, and no deployed target is used |
| `true` | for a suite stating a `workflow`, the host's run of it; for one whose `establish.deploy` names a target other than the copy, a run against that target; for any other, the machine as above |

**The copy** is started by the target
[§ 53](56-s53-the-running-change-a-persons.md#53-the-running-change-a-persons-verification-is-handed-with)
names under `try_it.target`, and a command naming `{address:<service>}` is handed that copy's
address. A suite whose own command starts the running system states `starts_copy: true` instead.
⛔ With neither, the scenarios did not run: that is a stop naming both keys, and never a pass. ⛔ The
tree is the item's, clean and at its commit. A tree of another item, one with uncommitted changes
and a kept result whose copy came from another tree or commit are each refused, and so is a run
that changed the tree. The command is the suite's `named.command` with each scenario after it, or
its whole `command` where it states no `named`.

⛔ **A run elsewhere counts only at exactly this commit.** A host run counts where it ran at the
commit, passed, came back with its whole log, and printed one readable
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
count above zero. A missing run is not a pass, and nor is one at another commit or one whose count
is absent, printed twice or cut off. A run a pull request started is not read: it checks out a
merge with the base, not the commit. A target counts where it serves exactly the commit, read
before a run made here and after it, and after a workflow that names the target under
`establish.deploy`.

⛔ **A run that skipped a case, or executed fewer cases than the scenarios it was given, is no pass
for any of them**, here or on the host: it does not say which one did not run.

**What starts the host's run is read before the push**, from the workflow's `triggers`:

- a push of the branch starts it: the branch is pushed, and the run is read before the change is
  opened;
- it is started by hand: the person is asked each time, by
  [§ 29](32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations), once the branch is
  pushed. Nobody is asked where a run of the commit exists;
- ⛔ only a pull request starts it: it cannot run before the change is opened, so the change is not
  opened. The two ways on are a push or a manual trigger on the workflow, or running the suite
  locally with the setting off. Opening a draft is not one: a draft is an open change;
- its triggers cannot be read: a stop of its own, naming that.

⛔ **A target that is live, or that the suite lists under `refused_on`, is used under neither
value**, and nothing is started against it.

**A suite that costs money is asked about before it runs.** It costs where its `needs` hold
`money`, it is `started: asked`, or [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
matches its command or the command that starts its copy. The target, the copy and every need are
read first, so nobody is asked about a run that cannot start. The one question names the suite and
every scenario. It is put by that
section's guard on the call that runs them; for a workflow started by hand it is the question about
the start, with the cost in it. `money` with no `establish` entry is met by the person's go. ⛔ A
refusal is kept as *did not run*, never as a pass, and the change is not opened, except for [the
scenarios its radius added](#how-many-scenarios-run-by-how-much-the-change-can-break). It holds at that
commit until a later go names the same start, and a run of the commit the person starts on the host
themselves is read over it.

⛔ **A scenario that fails or executes nothing sends the work back to the implementing role, and
nothing is opened.** The code is what changes. A scenario changes only by [the
rule on a written
scenario](50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go),
and this run decides nothing about it.

**A result is kept per commit** in
[§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)'s record store, with
where it was made. The same commit, clean tree and configuration read the kept result, a failure
too, and nothing runs again. A run that did not start or did not finish is no result. § 55, § 48
and § 49 read this record, so no role runs the scenarios a second time to show them. A criterion
a scenario shows is read in [§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#what-a-reading-is)'s
bundle by `read --scenario <each one>`, which prints how many of them passed as § 16's count.

`plugins/mjolnir/scripts/scenarios.py` is the one carrier: `plan` says what is owed, `run` runs what
has no result at this commit, `read` starts nothing, and `path` names the record. Where several
suites answer, the first of 7, 2, 1, 6, 5, 4, 0 is the exit:

| Exit | What it says |
|---|---|
| 0 | every owed scenario passed at this commit |
| 1 | a planned or a smoke scenario is missing from the commit, or one failed or executed nothing. For `read`: one has no pass at this commit |
| 2 | the configuration, the tree, the record or the host could not be read, or a host run has no result |
| 3 | nothing is owed, and why |
| 4 | what runs here passed, and a host run waits for the push |
| 5 | the person is asked, the question printed |
| 6 | a stop, for the printed reason |
| 7 | the branch conflicts with its base, so a suite was ended or not begun, by [§ 2](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does). It has no result |

A change that carries two items runs each one's scenarios on the one branch: `run --item <the
second> --carried-by <the item the branch is cut for>`.

### How many scenarios run, by how much the change can break

Where a project states `levels.radius.mode: read`, the change's
[radius](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)
decides how many end-to-end scenarios are owed before its change is opened. A project that reads no
radius owes what the subsection above states, and its output says nothing of one.

| Radius | What is owed |
|---|---|
| `small` | the planned, the tied and the reached scenarios, as above |
| `medium` | those, and the smoke set: every scenario the suites state under `smoke_scenarios` |
| `large` | every scenario of every `end_to_end` suite |

- **The radius is the largest reading kept for the item**, and `run` first takes one at `diff` over
  the commit, where none is kept for it, and keeps it. ⛔ A radius that could not be read is never
  small.
- ⛔ **A changed file no scenario is recorded as covering moves the change one row up**, and to
  `large` where the smoke set adds nothing to what is owed. The answer names the file. With no
  `covers` column, every changed file is such a file. Three are not: one under
  `levels.radius.uncounted`, the register itself, and the file of a scenario that is owed. On a
  change already `large` the file is named and moves nothing.
- **`smoke_scenarios` names files or `file::id` scenarios of its own suite.** ⛔ A suite with none
  stated on a medium change is named as having no smoke set, and is never read as passed. One the
  commit does not contain is missing, as a planned one is.
  ⛔ They run on a change before it is opened, and are neither the smoke tier a release runs first
  ([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases))
  nor the smoke test run on a deployed target
  ([§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-smoke-test-on-a-deployed-target)).
- **A suite's scenarios are listed from the files its `named.cases` matches**, leaving out a Python
  file that states no scenario. The one suite of a project is listed from the `suite` and `cases` of
  [§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded) where it states no
  `named.cases`. ⛔ A large change with a suite that can be listed neither way is a stop naming the
  key.
- **A suite holding only scenarios the radius added runs last**, and is not started after a
  scenario that failed.

**What did not run is counted, with its reason**, in the answer, in the change's `Evidence` section
and at the merge ask: a small change names how many scenarios its radius left out. A file whose
scenarios no reader here can list counts as a file. No test is reported as passed that did not run.

**The question about a paid run names four things**: the suite, what it costs, what the change can
break, and every scenario. A go names the scenarios and the radius it was given for, so one given
for another set or another radius starts nothing. A start by hand is asked about and answered the
same way.

**A no to the scenarios the radius added is recorded, and each is reported as not run, declined by
the person.** The planned, tied and reached ones stay owed and are asked for on their own.

- It counts for a suite that costs money or a workflow started by hand. ⛔ A suite that is neither
  takes no refusal, and its scenarios stay owed.
- It holds at that commit only. A later go that names the declined scenarios, or a run the person
  starts on the host, is read over it.
- A go for the change's own scenarios on a workflow started by hand starts it whole. ⛔ The declined
  ones still count as not run, and the question says so.
- ⛔ A no to a paid workflow a push starts is a no to all of its scenarios, since that push would run
  them whole: nothing is opened.
- The change can be opened, and [the merge is asked of the
  person](52-s49-a-merge-a-projects-policy-admits-and-the.md#the-end-to-end-reading-and-when-a-reading-does-not-apply)
  whatever the policy states, with each declined scenario named.

The answer of `plan`, `run` and `read` carries `reply`: the radius with its reasons, each file that
widened the run, a missing smoke set, and what was left out or declined. A role copies those lines.

⚠️ **What it does not hold**: that a smoke set is a good one, or that a file recorded as covered is
exercised by the scenario its row names.

### Where a tier's verdict comes from, and the tier that has none

⛔ A tier names the verdict that already exists and never a second spelling of it. `workflow` is
a `host.checks` entry's own workflow name and `command` is a `checks_local` entry's own command,
each held to resolving to an entry that is there — so there is exactly one spelling of every command
a project runs. The command comparison is § 17's own.

⛔ Both written on one entry is refused: *did this tier pass* would have two answers.

⚠️ A `command` names a command and not the directory it runs in.
[§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root) makes one command name a verdict in one package root and
work in another, and § 17's entries carry a `command_root` for that — so where a project states one
command text in two of them, this reference resolves to the text and does not say which entry it
meant. The reference is still held to a command some entry states, so the limit costs a tier whose
*root* is unestablished on such a project, never a tier whose verdict comes from somewhere nobody
configured. A role that needs the root reports it unestablished, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish); what would close it is this key naming the
root beside the command.

⛔ Neither written is a real configuration: the entry reports no answer, and is never green. That is
the one arm of this facet that must not weaken — a suite whose verdict nothing produces is the
unrunnable tier this section is about. Unanswered and failed are different verdicts, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish), and folding the first into the second would
redden a project for a tier it had honestly declared.

⛔ On `acceptance` both keys are refused, and so is `started`. That tier's answerer is a person by
the derivation above, so a machine verdict read for it is the failure § 13 calls
**indistinguishable from success** — a check only a person can answer, answered by reasoning about
it; what starts a person looking is that section's record. The machine readings before that person
is reached are taken by
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)'s role,
which reads what the launches before it reported and carries no suite and no launcher of its
own. (§ 13's *check somebody turns off* names the opposite mistake:
a machine reading handed to a person.) The sourceless shape is the only one `acceptance` has, and
the no-answer rule above is **not** what it means: the tier is answered, by § 13, and reporting it
as unanswered would be wrong.

**`carrier: none` is the stated absence, and it is what a project writes when no suite of its own
can fail to run** — because every tier needs only what the build already starts, or because there is
no tier at all. No suite is named, nothing is asked about what a tier lacked, and a release still
owes the full suite or the reason there is none ([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)). ⛔ A `tiers` list
written beside it is refused with the key named. A reader reports it as unavailable, so a role that
would have asked which tiers could not run says what the project decided instead.
