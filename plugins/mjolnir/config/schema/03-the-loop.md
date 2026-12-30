## The loop

File a work item · gate it into committed work · start it · implement it · finish it · review it ·
deploy · accept a deployed item · check a deploy and fix it until no defect is left ·
cut a release · close out a batch · log the day ·
keep the session's books · restore a session's context ·
summarise a session for a reader outside the build · bill a period's hours as line items ·
break a given total of hours down over the work a period shipped. Two utilities travel beside the
loop without being part of it.

Closing out a batch was admitted on what the route already reads, by
[§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)'s test: the starting
role reads [§ 12](15-s12-ordering.md#12-ordering)'s ordering to decide which item to offer, and no other leg of the
route produces one. A route that consumes an ordering and never maintains it reads a stale answer
first — an item that landed an hour ago still placed, an item filed since placed nowhere — and
silently, because an ordering with a landed item in it answers exactly like one without. Its
subject is the backlog, not an item: it is reached when a batch has landed rather than when any one
change has, so no item's own leg hands to it and
[the table below](#what-carries-the-item-forward-and-where-it-stops-to-ask) gains no row.

**The list is the statement and carries no count** — not in this heading, not on the front page,
and not in a document beside it, for the reason the axes list below states for itself.

Keeping the session's books and restoring its context are one pair: bookkeeping persists what
happened at a boundary and
[§ 24](27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from) restores it at the start of the
next pass. They are a pair, not one role with two modes, because what each may do is opposite — one
writes and the other is read-only — and a role free to do both would be free to restore by
deciding.

The last three are three roles, not one: a session's prose summary, a billing period's line items
with an hourly-rate conversion, and a narrative distribution of a total of hours that arrives on
the invocation. Who reads each is
[§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)'s,
stated there as three artifact keys with three audiences. They are three roles rather than one with
three modes for the reason the pair above is a pair. **The hours-breakdown role may not measure the
period it reports on**: the total is given to it, and a role free to measure one would be free to
replace a figure [§ 9](12-s9-day-log.md#9-day-log) produced with one of its own. **The billing role is the only one
of the three that converts hours to money**, so a project that wants the narrative does not thereby
configure a rate. Where the billing role prices deliverables rather than days, it reads the
hours-breakdown role's lines and never the history behind them
([§ 37](40-s37-the-projects-a-billing-period-is.md#the-two-item-shapes-and-where-a-deliverable-line-comes-from)), so neither role takes the
other's half. **Each is reconciled on its own**, no copy of one being merged with a copy of
another.

A project maps a subset — an absent role is a legitimate configuration, not a partial install,
down to a single role. Each role's carrier (skill, command or hook) is §7's
axis.

Gating is a role of its own, not a step of filing or of starting: it owns the date (§4.5) and the
estimate (§4.3), and starting never re-runs it — re-gating recomputes a commitment somebody may
already have been given.

**The gate refuses its own second run on the date it would write, never on the state the item
sits in.** The two come apart for an item moved into the committed set by hand: it carries no date,
so a starting gate that reads one refuses it as ungated, while a gate keyed on the state would
refuse it as gated already — leaving it in the one state no role on the route accepts. The date is
the only thing the refusal protects.

**Finishing and reviewing interleave, and the division between them and a hook is stated here**,
because each of the three reads it. Finishing is entered twice, and which leg enters each pass is
the subsection below. The reviewing role conducts the review, drives the change's own plan, fixes
what it finds and drives the host's runs to an answer; the finishing role commits, pushes and opens
the change, and later merges it, moves the item and releases the tree. **A finishing pass that
meets an open change does not open a second one**, and one that meets a red does not fix it — it
hands the red to the reviewing leg, or, on a head that leg has already returned green on, back to
the implementing leg within the bound on returns below.

**Procedure produces a record and enforcement reads it.** A role that assumes it owns the gate
fights the hooks; a role that assumes a hook will stop it skips the record the hook reads. So the
reviewing role **records** — the verdicts, and the answer to every ask it makes — and
**never merges and never waives**; a hook (§7) is what refuses an act on the strength of that
record, and the record is written whether or not one is installed.

**Launching a change's test tiers is the reviewing leg's, with two launches beside it: the first
finishing pass runs the item's end-to-end scenarios before the change is opened
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)),
and a release launches the project's full suite at the head it releases
([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)).**
No role on this list launches one anywhere else. The reviewing leg reads the scenarios' results and
runs again only what a fix put out of date. A scenario that fails before the change is opened
sends the work back to the implementing leg as a failed local check does. It is none of the counted
returns below, there being no change yet.
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)
states what each tier needs before it can run at all, and the launch is the act over that list. What
the act comprises and which suites it is owed for are the role's own — the first because the
report's form is procedure, the second because it is a question about what the project's own build
already runs. The deploy role reads which tiers ran out of what its invocation delivered and
launches none, by that role's own statement. The launch is an arm of a leg, not a leg of its own:
what it may do is what the reviewing role may do — run a command in a tree, record a verdict, merge
nothing. The tests a session runs on its own machine before a change is opened
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine))
are no such launch: they answer earlier than the host can, and replace no verdict of it. So the leg
table is unchanged, and **a project mapping no reviewing role loses the launch with that leg** (the
absent-reviewing-role bullet below).

Nor is the smoke test of a deployed target a launch of a change's tiers. Inside a run of
[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-smoke-test-on-a-deployed-target)
each round starts the one command the project states for that target, against the target and on no
change. Outside one nothing starts it. It is neither a suite's `smoke_scenarios`
([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break))
nor the smoke tier of a release
([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)).

**The surface's axes are independent:** the work-item tracker (§3), the code host (§2), the code
root (§1), each role's carrier (§7), language/register/audience per artifact (§8), and the branch
model (§10). The list is the statement; it carries no count, because a count restated elsewhere
drifts the moment an axis is added. The reasons each is independent are in
[`docs/configuration-surface.md`](../../../../docs/configuration-surface/03-the-axes-and-why-each-is-independent.md#the-axes-and-why-each-is-independent).

### What carries the item forward, and where it stops to ask

**Each leg below is entered by the leg before it**, and a person naming the next role is not what
the route runs on. A role that waits to be asked is skipped whenever nobody asks, and a skipped
role reads exactly like one that ran — the change lands either way, and what is lost is every
check the skipped role owns, as measured on this repository
([the reasons](../../../../docs/configuration-surface/01-gating-is-a-role-of-its-own.md#the-loop-does-not-continue-itself)).

| leg | entered by | on |
|---|---|---|
| the starting role | a person, or the ordering (§ 12) | an item the project makes available |
| the work itself | the starting role, as its last act | the tree cut and entered |
| the first finishing pass | the session holding the item | the work **handed over**, below |
| the reviewing role | the first finishing pass | a change open with no review recorded at its head |
| the work itself, again | the leg that read a criterion failing | a **return**, within the bound below |
| the second finishing pass | the reviewing role | the review recorded at the change's head |

On an item [§ 7 routes to the person](10-s7-carrier.md#an-item-routed-to-the-person), the
person does the work by hand, enters the first finishing pass, and receives every return.

The table runs from a started item to a merged change and claims nothing outside that. Filing,
gating and whatever follows a merge are entered by a person. So is closing out a batch: it is
entered on a set of landings rather than one, so a row here would run it once per merge — a pass
over the whole backlog per item landed. Its own invocation names when it is reached, and nobody
reaching it costs the stale ordering stated above.

Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left),
which a person starts by typing its name, that run enters the accepting, filing, starting and
deploying roles itself, once for each step it reaches. Outside one each is entered as this section
says, and no leg of the table enters that run.

Which changes enter the first leg at all is
[§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop)'s
configured fact: a change in a class it states enters none of these legs, and with no class stated
every change enters all of them. A role carried by a hook is entered by its event (§7's invocation
rule), and the leg before it hands over by producing the record the hook reads.

Where a project's `orchestration.item` is `subagents` or `workflow`, the legs from the work itself
to the merge ask are entered by a pipeline the session holding the claim runs
([§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it)), and that pipeline is
the entering this table states: a leg stops at its hand-over and the pipeline enters the next. The
legs, their records and the merge ask are unchanged.

**A failed reading returns the work to the implementing leg, and the returns are bounded per goal.**
A **return** is the work sent back to the implementing leg, on the same item and in the same tree,
with the criteria read failing as where it starts. Three readings make one. The first is a criterion
read failing at the change's head by a critic outside the reviewing pass, one that reports and fixes
nothing; a finding read inside the reviewing pass, a delegated reader's included, is not this
reading, since that pass fixes what it finds under §2's cap. The second is a red met by a finishing
pass on a head the reviewing leg has already returned green on. The third is the goal arm of the
`Stop` hook: a session stopping in an item's tree while the item's criteria ledger holds a criterion
`stated`, `failing` or `stale`, or while § 46's metric is short, is handed back with what is open
and its latest evidence as where the next iteration starts — read from the ledger and the metric and
never from the reply, so a reply calling the work finished is handed back all the same. Where the
goal cannot be read, the hook reports that and hands nothing back. ⛔ **While a goal is open, a
question for the person is asked through the harness's own question tool**, which waits for the
answer without ending the turn, so no stop is taken and no return is spent; a question written into
a reply instead ends the turn, and is handed back and counted like any other stop. ⛔ **A stop taken
while an agent the session dispatched is still running spends no return either**: the hook reads
the session's transcript as
[§ 10](13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched) does, but for every agent
type and not only one holding a shell, and where it names an agent it hands nothing back, reports
the goal open with the agents named, and leaves the session to be resumed by each one's completion
notification — since a turn whose only possible act is waiting on its own agents cannot move the
goal, and counting it would bound waiting rather than attempts. An agent that will never notify,
one an earlier process of a resumed session took with it, holds every stop in that report until it
is stopped with the harness's own stop for it, which the report names; each such stop still reaches
the person as a report. A transcript that could not be read
is counted like any other stop, and the hand-back says it could not be read. **The bound
counts returns, the
project's `goal.budget` per goal and § 46's default where it states none**
([§ 45](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)) — the goal being
the item's stated acceptance condition, with § 46's metric beside it where the project states
one, so an item stating no condition and no metric has no goal and no return is made for it —
and the reading that would spend one more than the budget is a **stop for the person**,
naming the head, the criteria still failing and the returns already spent. That default is §2's
own cap carried across rather than a measured figure. The hook says that stop **once**: where the
budget is first read spent, and again only where what is open changes — a criterion's reading
moving, the metric's verdict moving, or the goal met or handed back again under a raised budget
and then spent once more — since a stop that hands nothing back asks nothing, and repeated on every
later reply it is noise on answers about other things. It names each open criterion by identifier
and reading alone; the text and the recorded evidence are `ledger.py read`'s. **The count is kept
in the item's
criteria ledger** ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)'s iteration
count), a record of the item's own kept outside every tree and every session — not [§
22](25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made)'s read ledger, which is per session —
and never in a session or per head: a count kept in a session starts again in the next one, and a
count kept per head starts again at every push, so either way a route hands itself a fresh cap every
time and is unbounded while every individual pass stays within its own. ⛔ **A count that could not
be read is never zero**: where the item carries no criteria ledger or it could not be read, no
return is made, and a red met by a finishing pass on a head the reviewing leg returned green on is a
stop for the person naming both. This bound is separate from §2's, which counts the fix cycles
*inside* one reviewing pass and is unchanged by it.

⛔ **The same hook holds the starting role to entering the work, and that hand-back is no return.**
A turn that took a claim on an item and entered its tree, and then entered no next leg and reached
none of the stops the starting role's step 7 states, is handed back once, read from the turn's
tool calls and never from the reply, an unmapped implementing leg reading as entered by a file
written. It is none of the three readings above, so it spends nothing of `goal.budget`; its bound
is the one hand-back per turn it shares with the reply's own check. Its reading and its limits are
[the single-source
record's](../../../../docs/single-source-of-truth/15-the-reply-defers-nothing-held-in-the.md#the-entry-arm-read-from-the-turns-tool-calls-never-from-the-reply).

**What follows a return is the route from the hand-over again**: the implementing leg hands over on
the whole condition, the first finishing pass pushes to the same change, and the reviewing role is
entered on the new head, which carries no review of its own.

Two states are stated here, because several legs read them: the one the implementing leg hands
over on, and the one that ends the returns and that a merge the project's setting admits acts on.
**The first is the session's own reading and the second is never.**

**Handed over** means: **the implementing session reads the item's own stated acceptance condition
as answered in the tree, and nothing it raised waits on a person but a decision carried to the
merge ask.** What that condition is written as is [below](#what-an-acceptance-condition-is-written-as).
It is not the diff looking finished: an item whose condition nobody can answer yet has not reached
it, and the session says so. Where the item states no such condition, which §4.4
makes a legitimate configuration, that is reported as unavailable rather than skipped and the state
is held against the item's stated outcome instead. This is the one reading on the route the session
gives about its own work, which the surface refuses for a `done:` check by name (§13). It is
admissible because **what it licenses is a change being opened, and nothing being merged unasked
and no return being ended** — this leg opens none itself.

**Implemented** means: **every criterion of the item's stated acceptance condition passes at the
change's head, as read by the gate and by the critics** — the gate being the host's runs at that
head ([§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is),
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)), and a critic
being a reader that did not write the work: a delegated reviewing pass, or whatever reader a project
carries beside the reviewing role. The reviewing role's own read is a critic's only where the
session carrying it is not the one that wrote the work, which on a route one session carries end to
end it is not. A criterion that no reader but the writing session read is **unanswered**, never
passing ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)). A criterion read failing is fixed
inside the reviewing pass, or is a return, or — past the bound, or with no count to read — is a stop
for the person. An item stating no acceptance condition is never implemented: the state is a
reading of criteria, and an outcome is not one.

**This is the state that ends the returns, and the only one a merge the project's setting admits
acts on** — so neither the end of the returns nor a merge nobody was asked about rests on the
session's reading of its own work. Agents grading their own output skew positive, and the
self-reading was admissible only while it merged nothing
([the reasons](../../../../docs/configuration-surface/01-gating-is-a-role-of-its-own.md#three-statements-a-verified-loop-meets-and-what-keeps-the-reason-each-one-gives)).
**An asked merge is not held to it**: the person decides on what the merge ask discloses, exactly as
below, and a project stating no merge setting has its merge asked whether or not its change has
reached this state. Nor is a merge made on [an approval the person gave in
advance](#an-approval-the-person-gives-in-advance): the person chose it, and what is still asked
under it is stated there. In a project mapping no reviewing role and carrying no other critic, the
gate is the only reader, which is a reason to map one rather than a reason to trust the gate
further.

**A leg whose role a project does not map, stated per leg:**

- **An absent implementing role does not skip its leg**: there is work to be done either way, so
  the session the starting role hands to does it in that same pass and the first finishing pass is
  entered on the same state. What an absent role costs is the leg's own text — the discipline it
  reads, the boundary it is held to and the asks it does not make — so the session is held to this
  section and to
  [§ What earns a test](#what-earns-a-test-and-what-makes-its-red-believable) directly.
- **An absent reviewing role skips that leg**, and the first finishing pass continues into the
  second. **What it never skips is the record that leg writes** — what was read, at what depth,
  and who ran the plan. The finishing role answers those about its own pass, records them, and
  **says in the merge ask that this project maps no reviewing leg**. No question changes hands: the
  ask was already the finishing role's. Neither half is a `done:` check a project could configure —
  §13 refuses both, because a check an adopter answers is either a route's own thoroughness turned
  down by configuration or a merge licensed by it. The skipped leg also takes its launch: beyond
  the end-to-end scenarios run before the change is opened, such a project has its § 31 suites
  answered, for a change, by whatever its own build runs and by nothing else (a release's runs at
  its head being § 56's) —
  **named in the merge ask beside the missing leg**, since a suite nobody launched is a suite
  nothing reports.
- **An absent finishing role is where the route ends**, not a leg to hand past: nothing else opens
  a change, so handed-over work stops there. The starting role says so in its reply.
- **An absent closing-out role leaves [§ 12](15-s12-ordering.md#12-ordering)'s ordering to whatever else a project
  keeps it with**, a legitimate configuration: nothing else here writes an ordering. The starting
  role does not thereby stop reading it — it reads what § 12's command prints either way — so such
  a project accepts that the answer may be stale with nothing reporting that it is.
- An unmapped role is not the same thing as a mis-mapped one, and `carriers` carries no statement
  of its own keys — so a role nobody mapped and a key somebody misspelled read alike. **No leg
  treats that reading as authority to skip a question**, by the first bullet.

**The route stops to ask where an act is the person's, and asks rather than deciding** — in the
form [*Nothing is deferred*](#nothing-is-deferred) fixes. This section adds exactly one, the last
act before the irreversible one:

- **Whether the merge happens now**, asked by the finishing role once everything that would have
  stopped the merge is established and before the merge itself. Later is an answer, not a failure:
  the change stays open, the item stays where it is, and the reply says which. Two things may stand
  in this ask's place, each under a record the guard holds: a project's merge setting,
  [below](#the-merge-ask-is-the-default), and
  [an approval the person gives in advance](#an-approval-the-person-gives-in-advance).
  The ask names the change by its address on the host, by
  [the rule below](#the-ask-names-the-change-by-its-address-on-the-host). Where the project has the
  person check the change before it merges, this one ask carries that check too, by
  [§ 7](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does).

**A stop is not an ask.** A readiness gate that refused, a predicate nothing could answer, a claim
another session holds — each of those halts the route and reports, and none of them is a question
the route had the standing to decide for itself.

Other sections add asks of their own, each held to the same test — a spend the person pays for
([§ 19 → What an approval is per](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)),
a dispatch that does not happen without their go
([§ 29 → A dispatch and a re-run are the only writes](32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go)),
a judgement on the host that is theirs to record because this route holds the credential that would
otherwise clear its own finding. **None of those is a question about how thoroughly this route
works before it reaches the person's act.**

One ask is a project's to add, and it passes the same test only because the project states that it
does: **the go on an item's approach before the implementing leg's first edit**
([§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)). Where a project states it, the
approach is part of what its person signs off, so the act is theirs. Where a project does not, the
approach is the route's own business like every other question above, and nothing is asked. It is
not the merge setting below, and stating either one leaves the other as it was.

**Every question narrower than that one is answered by the role that needs it, and recorded.**
Measured on this repository: a route that also asked how deep the reading goes, who runs the plan,
and whether anybody intends to read the diff put a person's own merge authorization behind three
further keys — and the pass holding one of those answers tried to derive another from it, which is
the shape of a fabricated attestation. The reviewing leg reads at its own standing depth and runs
the plan itself, and records both, because the merge ask is required to disclose what was and was
not read. It does not stop for a person first.

**The test of whether something may be asked is whether the act is the person's**, and not
whether their answer would be useful. The merge is theirs. How thoroughly this route works before
reaching it is the route's own business.

**Silence may narrow the work and never license an act.** An ask does not always reach a person,
and this one would license something irreversible: silence is not a yes, nothing happens, the
change stays open and the reply says so. That is not the deferral the section below forbids —
nothing is noted for later. The same rule governs the answers a role gives itself: those narrow
what the role does rather than licensing anything, so the role proceeds at its fullest and records
the answer it gave.

**The person's answer to the merge ask is recorded rather than reported** — a record in a reply is
one the next leg cannot read.

#### The merge ask is the default

**The ask is the default, and the only behaviour a project that states no merge setting gets.**
The setting is `merge.mode`, declared in
[§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps); a project stating
none has every merge put to the person exactly as this section describes, unless
[the person approved it in advance](#an-approval-the-person-gives-in-advance), and nothing else on
the route reads its absence. What a stated `auto_when_proven` reads, and the record it writes, are
[§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)'s. What the setting may admit
in the ask's place is narrow, and it passes the test above for the reason § 43's go
does — the project states it, so the delegation is the person's own act:

- **Only a change that is implemented at its head**, by the state above. A merge resting on the
  session's reading of its own work, or on how thoroughly the route says it worked, is admitted by
  no value of the setting.
- **Only under a record the guard holds.** A merge the setting admits is held to a recorded
  approval as an asked one is ([§ 7 → What a hook refuses](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)),
  so the guard reads a record either way, and the record names the setting rather than a person.
  What that record carries and what writes it are § 7's to state; ⛔ **a merge whose record § 7 does
  not state is not admitted**, and is asked. This is why the setting is not `waive_review`, which
  would merge on no record at all.
- **Anything the setting does not admit is asked**, as though no setting were stated: a change
  outside what it admits falls back to this section's ask, never to a refusal and never to a merge.

The case against any such setting is the reason §6 gives for authorship — a project able to turn the
ask off has a loop that merges unasked. That reason binds the shape rather than forbidding the key:
the default asks, a project that states nothing cannot reach a merge without the person's word, at
the ask or [in advance](#an-approval-the-person-gives-in-advance), and what a stated setting merges
unasked is only what the gate and the critics have already read passing at the head, under a record
the guard holds. The reason forbids the key only where no such reading exists for the act, which is
why [§
35](38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)'s
go on a live write keeps none: nothing read at a head stands to a write on a live store as
*implemented* stands to a merge.

#### An approval the person gives in advance

**A person may approve a session's merges once, in their own words, before the changes exist, and
the session then merges without asking.** No setting turns it on. With no such words every merge is
asked, by the subsection above. `merge_ahead.py` reads the words, and at each merge writes the
record [§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) states.

| | |
|---|---|
| What the words say | That merging is approved, and that it is approved in advance or without being asked: *i approve merge. don't ask me*. *Yes*, *merge it* and *i approve merge* say only the first, and answer for one change. So does an option picked in a merge question |
| Whose words they are | The person's, typed in this session, read from the harness's own record of it. ⛔ Never a summary, a pasted or quoted text, a message from another session, or the session's own account. A record that cannot be read is no approval, and the merge is asked |
| What they cover | Every change this session merges, several for one item and ones not opened yet included. Words that name a change or an item cover that one. They cover merges alone: a release, a deploy, a publication, a spend, and every other act that is the person's are still asked |
| What each merge needs | Every check the host reports at the commit being merged has finished and none has failed, whether or not the words say so. Whatever withdraws the merge ask holds the merge too. Until then the session fixes and waits, and asks nothing |
| What is still asked, with the reason | A change with a criterion of its item read as failing. One that misses a performance target, leaves one unread or loosens one. One carrying [a design decision nobody settled](#a-design-question-is-asked-before-the-first-edit-and-never-after-it), or a [choice a role took](#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked) that the review found to be the person's. One whose record cannot be written. One that the project has a person check before it merges: *don't ask me* does not say that anybody made that check |
| What ends them | The session's end. The person saying that they want to be asked, that nothing merges, or that the work stops. An answer that picks one change where the wider choice stood beside it, or that declines a merge. ⛔ Shortening the conversation does not end them, and a conversation resumed is the same session |

- **Wording that leaves it open is never guessed.** The next merge is asked as ever, with one more
  option: merge this one, and do not ask again in this session. Picking it is the same approval. A
  condition other than green checks is such wording. So are words that say what else is meant, such
  as merging two files, a limit described without a number, and the prompt of a session started
  without a person at it.
- **The approval is answered where it is typed.** Whichever role is running, its next reply says in
  one or two lines what the words cover, what they need and when they end, as `merge_ahead.py read`
  prints it. After each merge the reply says that it rests on them, and carries the facts the
  question would have carried, the design decisions among them.
- **A project's `auto_when_proven` is tried first.** What it does not admit, this approval may, and
  the reply names what was not proven. Under
  [`person_on_host`](#a-merge-a-person-makes-on-the-host) no session merges, whatever was approved.

#### A merge a person makes on the host

**Under `merge.mode: person_on_host` the merge is the person's act on the code host's own interface,
and no session performs it.** The setting is declared in
[§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps). The ask above is not
put, because there is nothing for a session to do with a yes. What the route still owes the person
is everything before the merge, and the cleanup after it.

- **The finishing role carries the change up to the merge and waits for it there.** Green runs, the
  reviewing leg's record and every `done:` check standing before `merged`
  ([§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)) are read as
  under `ask`. Then the reply names the change by its address on the host, under the rule below,
  as **waiting on the person's merge**. That is a wait, not a question: the merge question is
  not asked and nothing is recorded.
- ⛔ **The open session notices the merge itself, and the person types nothing.** Once the change
  is named as waiting, the finishing role runs
  [§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)'s
  `await_merge`, within the bound and the request budget that section states, so that its end
  re-enters the session as the same pass, by
  [*A go is asked for in the pass, and a wait is waited out*](#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).
  A change it reports merged is read back, and what the merge releases happens then, in that
  session. A change closed unmerged, one still open at the bound, and a wait that was throttled,
  failed or stopped each release nothing. The reply says which it was, and the wait is not started
  again by itself.
- ⛔ **The guard refuses every merge a session attempts**, by every route
  [§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) holds: the client's merge subcommand, a
  write to the merge endpoint, and a local merge into a held branch. The refusal names this
  setting. No record allows such a merge, including a person's `approved` and a merge policy's,
  and neither does `unrecorded_merge: prompt`. A setting that lets the person merge must not
  leave a route by which the session merges instead.
- **What the merge releases happens once the host reports the change merged.** That is read from
  the host's record of a merged change for the branch, and never inferred from the branch's
  content. The carriers that read it are the finishing role, as its wait ends or entered again on
  the change, and the sweep on the event that opens a session
  ([§ 10](13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed)). Each, in this order:
  1. the item moves. The finishing role moves it at its step 9, as after any merge. The sweep moves
     nothing itself: the item moves by the merge's own closing reference, as after any merge made
     outside a session, and an item that needs an advance gets it from the finishing role entered
     again;
  2. where [`stop_on_merge`](13-s10-branch-model.md#the-resource-a-merged-changes-tree-holds) is on, what the merged
     branch's tree holds is stopped, under that subsection's rules;
  3. the tree is removed, under § 10's pruning rules unchanged — the landed reading, the oracle,
     the occupancy reading and the caller's own tree;
  4. the shared checkout is brought up to the merge, by
     [*The shared checkout after a merge*](#the-shared-checkout-after-a-merge).
- **A change that is closed unmerged, or not yet merged, releases nothing**: no stop and no
  fast-forward, on either carrier, and a host record that could not be read is reported
  unestablished rather than read as merged. The finishing role removes no tree for it and reports
  it as still waiting, or as closed. The sweep's removal is § 10's alone, unchanged by this
  setting, so a branch whose work has not reached the base keeps its tree.
- **A merge ask answered that the person merges on the host runs the same wait**, whatever
  `merge.mode` states. The answer is recorded as *later*, with the words as given, and the session
  makes no merge call. Once the host reports the change merged, the item moves, what the tree holds
  is stopped where `stop_on_merge` is on, the tree is released, and the shared checkout is brought
  up to the merge.
- **Nothing else here is read under `ask`, `auto_when_proven` or an unstated key.** The route is the
  one this section states above, and the guard and the sweep behave exactly as they do without this
  subsection.

#### The ask is put through the question tool, with its options

⛔ **The merge ask is put through the harness's own question tool, never as a question the reply
ends on**, whatever a harness instruction says about where a question goes. The reply above it
carries the facts, and the question carries the change and at least two options, each saying what it
costs, the recommended one marked: merge now, and leave it open, with any act that would strengthen
the change first, such as the base merged in and the runs taken again. Where the harness offers no
question tool, the reply asks it with the same options written out. Measured on this toolkit: a
merge asked as the last line of a reply was sent back by the person for carrying no options.

#### The shared checkout after a merge

**Once the host reports a change merged, the shared checkout's copy of the change's base branch is
fast-forwarded to that branch on the remote, whoever merged it and whatever `merge.mode` holds.** A
session opened in the shared checkout reads its rules and its configuration from there, so a
checkout left behind hands the next session the old ones.

- **Two carriers do it.** The finishing role does, after the tree's release and before the landing's
  artifact, whether or not the release succeeded. The sweep on the event that opens a session does,
  after the trees, for each base a landed tree's branch landed on
  ([§ 10](13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed)). A list-only sweep does
  not.
- ⛔ **It never moves a shared checkout that holds work.** It is made only where the shared checkout
  has the base branch checked out and its status is empty, tracked and untracked alike, and only as
  a fast-forward. A shared checkout standing on another branch, one with local changes, and one
  whose base carries commits the remote's does not are each left untouched, and the report says
  which and why.
- **A fetch or a read that fails moves nothing** and is reported unestablished, under
  [§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish), never as a checkout
  left alone because it holds work.
- **A change the host does not report merged moves nothing**: one still open, one closed unmerged,
  and one whose record could not be read.
- **It answers for the checkout alone.** A checkout that was not moved leaves the landing, the
  item's move and the tree's release as they were read, and none of them is reported failed for it.
- **A local merge into a held branch needs none of this**: it moved that branch in the checkout it
  was made in.

#### The ask names the change by its address on the host

**The merge ask carries the change's full address on the host — the URL of its page, whole — in
the question's own text.** The same holds for every `done:` check a person answers
([§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)) that the
finishing role puts to them, before the merge or after it. A question may reach the person as a
dialog with nothing of the reply around it, so an address given earlier in the reply is not in the
ask. An ask naming its change only as `owner/repo#number` and a head commit leaves the person
nothing in front of them that opens the change.

⛔ **The address is the host's statement, read through the port and never composed.** It is the
`url` [§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)'s `merge_state` hands back for the
change. A URL assembled from the slug and the number names a page whether or not the host serves one
there, and an ask carrying it reads as one the host confirmed. Where `merge_state` is unavailable or
came back with no `url`, the ask says the address is **unread** and names the change by its number.
It does not fill one in: § 2's rule that absence of signal is not an answer.

#### A go is asked for in the pass, and a wait is waited out

**Where a leg needs a go only the person can give, the role asks for it in the same pass, through
the harness's question tool, and acts on the answer in that pass.** The gos are the ones the
sections above and below already make the person's — a spend
([§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs)), a dispatch
([§ 29](32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go)), an agent dispatched on a model
family above the session's ([§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)), a command a guard holds —
and this adds none. The question states what the act spends and what it unblocks, beside
[*Nothing is deferred*](#nothing-is-deferred)'s form, since a go asked without either is a go
given blind. A role that asks for a run, is told yes, then ends its turn on a wait and names the
command for the person to run themselves has not used the go it was given.

⛔ **Where this subsection has a role ask or wait, the pass does not end by naming a command for
the person to run instead.** It ends that way in two cases, and the reply says which it is:

- **The person declined**, or the ask reached nobody — silence is not a yes, by the rule above.
- **A guard refused the call although the go was given.** The refusal is reported as it came back,
  with what it names as unblocking it
  ([§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)), and is not argued with.

**An act the configuration gives to the person is not a go, and nothing here reaches it.** A deploy
target a person runs by hand, a live write a person applies and a plan that could not be run where
the role stands are each handed over by their own sections, as before.

**Where a guard puts the call to the person itself, that prompt is the question and the role
composes no second one.** A project stating `approval: per_invocation` has the harness ask at the
call, and the prompt waits for the answer without ending the turn, as the question tool does. So
the role says what the call spends and what it unblocks, makes the call in the same pass, and acts
on what comes back. The question tool carries every go no guard asks for.

**Where no answer inside a session releases the call, what is asked is whether the person runs it
now.** That is a project stating `approval: denied`. The question names the command, and on the
person's word that it ran the role reads what the run produced and carries on in the same pass.
Their decline is the first case above.

**Where a leg is waiting on an exclusive resource another tree holds, or on room for one more holder
of it, the pass waits and resumes by itself.** The role runs the wait the refusal names ([§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)),
for as long as the resource's own bound on a wait allows and no longer, and makes the held call when
the place is free. A wait that outlasts one call is run so that its end re-enters the session, and
the pass it re-enters is the same pass. A reply written while it waits carries the resource and the
holder in the brackets of the position statement's `Current step` line ([§ 8](11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else)) and hands the person
nothing to run. A wait that ran out, a resource stating no wait and a wait § 7 stopped at its first
reading are each a refusal naming the holders or the room that was missing, never a call made again;
the last puts freeing a holder to the person.

**A go already given covers the act it was asked for across the wait**, so nothing is asked a
second time when the resource frees. It is asked again only where it no longer covers the act: the
command, its scope or what it spends changed, or the session the go was given in has ended and
another one holds the item.

### Nothing is deferred

**This is the first rule, and every other statement on this surface yields to it.** Where it
meets another rule of the procedure, a value a project configured, or a convenience a role would
otherwise take, it wins. It binds every artifact a role produces rather than the work item alone:
the reply in the session, the item body, the pull request, a review comment, a document, and any
file the change adds a line to.
Precedence is stated because procedure alone did not carry it: the rule read as one section among
fourteen to anything choosing between them.

**A work item is delivered whole.** A role that reaches a question it cannot answer **asks**,
and waits for the answer. It does not note the question, pick a default and carry on, and it does
not hand the question forward as a follow-up item for the same work. ⛔ One kind of choice is the
exception, and it is the only one: a choice that passes the test of
[its own section](#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked) is taken by the role,
recorded and listed. Where in the route a design
question is put is [the next section](#a-design-question-is-asked-before-the-first-edit-and-never-after-it)'s:
before the first edit, and after it only through the merge ask, which no merge passes unanswered.

**The asking form is stated, so that asking costs less than deferring:** the question, the options,
what each one costs, and which the role recommends. A question with no options is the role handing
its own work back. A design question also carries the option rejecting every proposal, by
[its own section](#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).

**No change merges with an open item against it** — not a review finding, not a still-open list
in a pull request body, not a `TODO` marker, not a paragraph of known costs. A pull request that
cannot state that every item raised against it is resolved is not ready.

**That statement is read back, never asserted.** The items are counted where they were raised —
the pull request body, and every thread on the change the host can report as unresolved — and a
gate refuses the merge while any one of them stands, naming it. A reviewer noticing is not the
mechanism.

So a finding goes where its resolution can be read back. Where the host distinguishes a
resolvable thread from a plain comment, a finding is posted as the first: a comment nothing can
mark resolved is an item no gate can see, and an item no gate can see reads as resolved.

**It reaches a role's own reply, not only its work item.** Work a reply names and the turn does
not do is this rule's cheapest violation — no commit, no body, no thread, so every gate after it is
green over work that was named once in a session and never again. *The next reply will hold* is the
smallest form of it.

**The correction is the work, never the text.** A finding against a reply is answered by doing
what the reply named, in the same turn, under the current branch, pull request and item — or by
asking the one question that blocks it, in this section's form and where the next section puts
it. ⛔ Where the session's item has landed, the work was found under it and is still its: the item
was not delivered whole, so it is reopened, taken again through the starting role, and the work is
done there. Only a session that has neither held nor landed an item files the work as a new one and
starts it, and no session does it with no item, claim or tree. The reply itself is not rewritten
and no span of it is replaced: the sentence that named the work stands, and what comes back is what
the work did. A check that asked for the parked span and its replacement got the cheapest compliant
answer — deleting the sentence naming the parked work, with no work item moved. **So no rule here
bounds the length of a correction**, because no correction here is prose; the figures are recorded
beside the check that holds this.

**There is no exception for separate work.** Work a role finds while an item is in hand, or after
it landed in the same session, is done in that item, and before the merge where it has not landed:
a review finding, a dormant defect, a gap in a neighbouring path, whatever outcome it could be
argued to belong to. A role does not file it as an item of its own: an item filed out of a pass is
the same deferral with a number on it. The test this section once carried, whether the item's
acceptance check passes without the work, admitted exactly the dormant findings, which are the ones
nobody returns to — measured on #639, where a reproduced review finding was being filed under it.
Where the work needs a decision, the one question that blocks it is asked where the next section
puts it, and filing is not an answer to that question. An item a person asks to have filed is the
filing role's request and not a role's own, and nothing here stops it: the person asks by **typing
the request**, as a prompt or as their own answer in a question, or by picking it on the one
question the tracker port composes over what they typed. ⛔ Their pick from a role's own option is
not that request, since the role wrote the words. The one exception is a finding of [§
61](68-s61-the-review-of-what-mjolnir-recorded.md#what-each-cause-leads-to)'s review: it is put
only where the session holds no item and landed none, so there is no item to do the work under. The
gate on the change reads the body and its threads for work handed to another item, and refuses the
merge over it.

**A failure whose remedy is a change to a file the repository holds is found work**, whatever it
looks like where it shows: a pinned dependency that cannot reach a local service reads exactly like
the environment failure § 2 keeps outside the diff, and its fix is one line in a build file. An
override set on each command — a variable, a flag, a path — is a way around the failure and never
its remedy, so a role that carries on under one has parked the fix, and so has a reply that offers
the reader the fix it routed around (#709).

**So found work is read back with the condition.** The hand-over is not reached while any of it is
unfixed, and the role's reply names what was found beside the condition and fixed — the finishing
role's with the commit — and never found work left undone, under any heading or in any mood: a
*still open* list, a remedy offered to the reader in the conditional, and a *could not be
established* line carrying a fix the role could make are each this rule's violation.

**What the item's own stack left on the machine is the session's to clear, never the person's.** A
volume or an image that a stack stood up for the item leaves behind is removed before the landing is
reported, or named with the reason it stays: the project states that it is kept, the person asked
to keep it, another tree uses it, or whose it is could not be told. The reply neither tells the
person to delete it nor asks whether to. Where the project states
[what a stopped stack leaves](13-s10-branch-model.md#what-a-stopped-stack-leaves) the release does
it; where it states nothing, the role that stood the stack up does, over that stack's own things and
no others.

The relation is claimed where it holds and not as a formality. Where the tracker records
dependencies, a genuine blocker is recorded as one rather than as a prose line; but an item every
consumer can be built *tolerating* is not a blocker, and filing it as one stops work that nothing
is waiting on. Tolerating versus requiring is the test, and it is answered against each consumer's
own acceptance check.

Procedure rather than configuration, and there is no setting that turns it off, for the reason § 6
gives for authorship: a defect a project can configure away is a defect the toolkit ships. Surfacing
a gap *reads* as diligence, so a role that writes a thorough known-costs section scores better with
a reader than one that stops and asks, and that version of the defect is the one that survives
review.

### What holds found work to its item

**Three mechanisms hold *There is no exception for separate work*, one at each route the work was
found leaving by** — a create made mid-item, a question offering to file, and a hand-back over a
landed item. Each reads the item the session holds or
has landed off the claims it took
([§ 10](13-s10-branch-model.md#the-session-holding-a-claim)), so the item is still known once its
tree and its claim are gone.

| the mechanism | what it does while the session holds an item, or after it landed one |
|---|---|
| the tracker port's `create_item` — `port.py` | refuses the create, naming the item and saying the work belongs to it; on a typed message that does not plainly ask for a filing, files nothing and prints a question for the person, naming every title of the request and the tracker |
| the question hook — `named_work.py` | refuses a question with an option offering to file the work as an item, a follow-up or a separate change, or to leave it undone; an option that does the work under the item passes |
| the `Stop` hook — `check_reply_defers_nothing.py` | hands a reply naming work not done back to the item: held, under its own branch and tree; landed, by reopening it on [§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s `work_added_under_a_finished_item` and taking it again, or, where the project rules no such edge, by asking the person to reopen it. After a landing it also hands back a reply that tells the person to delete what the item's stack left, or asks whether to, for the removal and with nothing reopened |

**What admits a filing is the person's own request, quoted.** The role passes the words as they
were typed, `create_item`'s `--asked`, or in quotation marks in the question's text, and the words
are held to the session's transcript: they stand in a prompt, or in an answer typed into a question,
that the harness marks as the person's. **The whole message decides: one that speaks of filing and
does not refuse it is a request**, however it is worded, and so is the filing role typed as a slash
command. ⛔ Not such a request: an option picked in a question, the port's own question below apart,
a skill's or a hook's text, a pasted block beside the person's own words, and a message or a brief
from another agent.

| the message | what it is |
|---|---|
| says `file`, `filed` or `filing` as a word of its own and not as a noun (*the file a.py*, *the config file*), or has a verb that makes an item with its noun (*raise a bug for this*) | a request |
| says it, and refuses it in the same clause: *do not file it*, *do not commit, push or file anything*, *hold off on filing it*, *I didn't ask you to file it*; or asks it and answers no, *File it? No*. *Do not forget to file it* and *you did not file it* refuse nothing | calls the filing off, where it says nothing else of filing; where it does, *don't file two, file one*, the person is asked |
| says yes, or which ones, straight after a reply whose one question asked whether to file: *yes*, *go ahead*, *all three* | a request. It is none with another message or a tool call between, where it names another way, *do it here*, or where the reply also asked something else or offered a choice, *fix it or file it?* |
| is a bare stop, *never mind*, *no* | calls the filing off, unless it answers a question about something else, such as the merge, or names other work, *stop the dev server* |
| says nothing of filing | none: quoted, the person is asked |

**A request stands until the person calls the filing off.** The same words admit every create of one
request, whichever repository it is filed in, and a message about other work ends nothing. After it
is called off only what they type later is read. The port prints the words beside the issue, with
`asked_about`, the message they stand in or the end of the reply they followed, so the person sees
what each issue was filed on. No list of wordings is widened for a request that was missed: such
lists refused plain requests at every attempt (#896, #904, #908, #990).

**Any other message is put to the person, in one question for every title of the request.**
`create_item` files nothing, exits 5 and prints `question`: the question tool's whole input,
carrying each title, the tracker, the person's own message and two options, file or do not. The
other titles of the request are named on that create, `--also-title`. The role puts the question
exactly as printed, alone in its call, and runs the same command again, which reads the answer from
the session's transcript. The question hook admits it in its exact form alone, over words the person
typed; one changed in any part is read as a role's own menu.

**What the answer covers is every title listed, on that tracker, and nothing else**, until the
person calls the filing off, so a create that failed at the host runs again on it. Another title or
another tracker is another question. A no, or the question dismissed, holds for each title listed,
and then only what they type later is read. **An answer typed in their own words counts as well as
a pick**: one opening on `file it`, or saying yes, files the titles listed; one saying no files
nothing; any other admits nothing by itself, is acted on first, and its words can be passed as the
request for what they name. A dialog that closed with nobody answering is put again. An answer
counts only where the harness's record marks it as the person's, since a hook can supply one too:
after one it does not mark, the same words are refused, `file it` typed as a prompt being what
files there. `asked_answer` prints what they picked or typed.

⛔ **One request is admitted by the text and not by the words**: a bug of Mjolnir's, asked for in a
session opened on another project. The whole issue is kept as a draft, `leads.py draft`, and that
session files it only on the person's pick of `File it` under exactly that text, an item held or
not. Every other text for Mjolnir's tracker is refused there ([§
14](17-s14-what-a-role-holds-and-what-may-cross-the.md#no-figure-and-no-description-of-another-project-leaves-its-machine)).
The question hook admits that question too in its exact form alone.

⛔ **And one is admitted by the start of a run.** Inside a run of
[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item),
the skill's name as the person typed it admits the one work item its defects are fixed under, with
`create_item --deploy-check <run>`, once a round closed with a defect. A second one is refused, and
while the run is open every other create needs the person's own words, an item held or not. Outside
one the start of that skill admits nothing.

**A refusal over the words opens on what is wrong with them**, then says how they are passed, and
the item last. A yes is no leave for a role to offer a filing: work found under an item is still
done there.

**Where something cannot be read, the filing is what waits.** With an item held or landed and the
transcript unreadable, the create is refused, saying so, and so it is where the record of what the
session took cannot be read. A call with no readable session is refused from a tree whose claim a
session holds, an unreadable identity being never the holder, and admitted elsewhere. A session
that took no item is asked for nothing.

⚠️ What they do not reach: a message that only mentions filing, *sessions like to file an issue too
early*. The check does not tell it from a request, so a remark that is quoted files, and it is the
filing role that quotes a message only where it asks. Nor whether the quoted request is about the
work being filed, which that role holds too and what is printed leaves to whoever reads the answer;
a session raising the question over a message that asks for nothing, the person seeing their own
words in it and saying no; the body filed under a title they were shown; a request in a language
other than English, which is asked about; a harness that does not mark who answered, where only a
typed request admits; an item held in another clone than the one the call stands in, where the
transcript naming that clone cannot be read; an option worded in none of the forms the hook reads;
and a create through an MCP tracker tool.

### A design question is asked before the first edit, and never after it

**The person is asked about an item's design before the implementing leg writes its first edit,
and not again until the merge ask.** Before that edit the questions are the design stage's
([§ 47](50-s47-an-items-research-and-the-read-only.md#the-design-stage-and-its-order)), the go on the
approach where a project asks for one
([§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)),
and the contract stage's questions about the item's own wording, which run before any writer does.
A pass that stops in the middle of a fix to ask what the product should do has put the question
where the person can no longer weigh it with the design.

⛔ **From the first edit to the merge ask, no leg puts a design question to the person** through
the harness's question tool or in a reply — the implementing leg, a return, and a reviewing pass
fixing a finding alike. A decision that arises in that span takes one of three routes, tried in
this order:

- **Taken and listed.** Where it passes the test of
  [the section on a choice that is easy to undo](#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked),
  the role takes the option it recommends and records it, and the merge ask names it as taken.
- **Settled by the role.** Where the item's acceptance wording or the behaviour the code already
  has supports one reading, the role takes that reading. The reply and the change's body state the
  choice, the other readings and why this one, and the merge ask names it, so the person decides
  the merge on it. Under [an approval given in advance](#an-approval-the-person-gives-in-advance)
  the reply after the merge names it.
- **Carried to the merge ask.** Where none of these settles it, the decision is the person's and
  the role picks no side. The leg ends without asking, handing over with the decision named, and the
  change is opened with it stated in its body. A ledger criterion it governs stands uncovered with
  the decision as its reason
  ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)),
  so no return is spent on it. The merge ask puts it beside the merge, and neither an approval given
  in advance nor a merge policy admits such a change in the ask's place
  ([§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)).
  An answer choosing a side is a return to the implementing leg on that side, and nothing merges
  before the answer.

A decision the person gives in that span unasked, against a finding the QA critic's refused pass
counted or a dormant one its confirmed pass keeps, takes none of the routes: it is recorded against
that finding (§ 48 → The QA critic's pass), so the finding is kept as answered rather than chased,
and the merge ask names it.

A decision that could be foreseen from the item is not left for any of these routes: the design
stage is where it is raised. This section adds no setting, and a project stating nothing is held to
it.

The asks other sections own are not design questions and are unchanged by it: a spend, a dispatch's
go, a model family above the session's, a command a guard holds
([above](#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out)), the go on a changed plan where a
project asks for one on the approach (§ 43), the go on a changed test plan or scenario ([§
47](50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go)),
and a stop for the person at a spent return budget, at the QA critic's pass cap, or at a dormant
finding of its pass whose fix needs their decision (§ 48). The two
goes are the ones among them that are design questions by [the next
section](#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
The first is the approach ask again, put where it is because the plan it answers changed. The second
is asked at once because work done on a plan or a scenario known to be wrong is work thrown away.

### A choice that is easy to undo is taken and listed, never asked

**A role that would put a design question first holds the choice to four lines.** Where all four
hold, the role takes the option it recommends, records the choice and carries on. The person reads
the choice in the change and in the merge ask, and may overturn it there. Where a line fails, where
the role cannot answer one, or where it has no option to recommend, the choice is the person's and
is asked or carried as
[the section above](#a-design-question-is-asked-before-the-first-edit-and-never-after-it) states.

| line | what is written for it | what a reader holds it against |
|---|---|---|
| **No kept subject** | for each of behaviour, public text, spending and a release: what a person using or reading the product would meet differently under another option, or `nothing` | the diff: a command, a message, a setting's name, a default, a text people outside the project read, money spent, a tag or a published version |
| **Nothing decides it already** | what was read for an answer, and what in it speaks against the option, or `nothing` | the item's acceptance check, the project's rulings and practices, and what the person already answered or rejected |
| **A small undo** | the files another option changes, and whether the rest of the plan stands | the implementation plan: another option that writes other steps again is not small |
| **A whole undo** | the act that undoes it, and what stays behind afterwards, or `nothing` | the change: a published name, a migrated record or a sent message stays behind |

- **It covers every question a role has about the design**: one the planner has, one a role meets
  before the first edit, and one it meets after it.
- **The choice is recorded before the work rests on it**, by `research.py choice`: the option taken
  and why, every other option with its cost, and the four answers. An empty part is refused, naming
  it. An answer that says anything but that the line holds keeps nothing, and the command answers
  that the choice is the person's.
- **It is listed and named.** The change's body carries every recorded choice in a section of its
  own (§ 48), and the merge ask names each one. Where a policy, or
  [an approval given in advance](#an-approval-the-person-gives-in-advance), merges in the ask's
  place, the reply that reports the landing lists them ([§
  49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)).
- ⛔ **It is a role's choice and never the person's answer.** No carrier records it as one, and no
  critic is told that the person decided it.
- **The review holds each one to the four lines again** at the head it reads. One that fails is the
  person's decision, and the change's body and the merge ask show it as that. No role drops or
  replaces it, and the landing command refuses the merge until their answer is kept.
- **The person overturns one by picking another option.** Before the merge, nothing merges: the
  work is done again with that option, and a review reads it as done that way. After the
  merge, the item is taken again.

⛔ **What another rule gives the person is still asked**: the merge by its own setting, a split, a
fit or an open question in the filing role, since an item's text is public, a change to the item's
outcome or acceptance check or to a kept test plan, the go on the approach where a project asks for
one, and every permission. Where a project states a setting that asks for more, what it asks is the
person's decision and is not listed as a role's. This section adds no setting, and a project
stating nothing is held to it.

### A design question carries an option rejecting every proposal, and a closed question none

**A question put to the person is one of two kinds, and its kind decides whether it carries an
option rejecting the whole set.** Every option a role composes is the role's own proposal, so a
person who finds none of them right would otherwise pick one anyway, or type a direction into the
question tool's free-text answer and do the role's search for it.

- **A design question** offers the role's own proposals on architecture, implementation or
  product. ⛔ **It always carries one option rejecting every proposal**, listed last, once, and
  worded for its question. That option is never the recommendation. Choosing it is an answer: the
  role takes none of the rejected options and runs
  [§ 47's deeper round](50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected),
  the web reader among its readers, which ends in the question put again or an honest dead end.
  Its cost is stated like any other
  option's: that further round before the decision, and what it spends. ⛔ Its description says
  that choosing it **sends web searches about the item off the machine**, since that round
  dispatches the web reader: the choice is the person's ask for one, which § 47 requires.
- **A closed question** offers a fixed set that no further search could add to, and carries no such
  option: the merge ask, a take-over, a claim, a yes-or-no question, the
  asks [the section above](#a-design-question-is-asked-before-the-first-edit-and-never-after-it)
  names as not design questions, which leaves out § 43's go on a changed plan and § 47's on a
  changed test plan or scenario, the gate's three outcomes, the filing role's duplicate gate,
  [what covers a blocked item's
  need](06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts),
  and setup's menus, each the closed set of values a key admits.

**The kind is declared in the question's `header`.** A design question's `header` opens with
`Design`, and a question whose `header` does not is closed. The harness shows the `header` as a
chip of at most 12 characters, so a design question spends six of them on its kind and keeps the
rest for a topic. The `header` was chosen over the two other forms the tool's input allows: a fixed
option label cannot tell a design question missing its option from a closed question, and a record
written before asking is a second file a reader must match to the question, and can miss. A design
question put without the `header` reads as closed, which a reader of the options cannot catch, so
each role's text also names the kind of every question it puts. The carriers that print a closed
question are unchanged.

**The tool's option limit holds**: a design question offers at most three proposals beside the
rejection. ⛔ The rejection is always a listed option, and is never left to the tool's free-text
answer, which reads as a direction the person supplied.

**The rejection is the last option whose label opens with the word `None`**, in any case, the rest
of the label worded for its question: *None of these: look further*. The label's opening word is
the mark, as the `header`'s is the kind's, so a reader tells the rejection from a fourth proposal
without reading its wording. `scripts/named_work.py` holds this before the question is put: the
hook on the question tool refuses a question whose `header` opens with `Design` and whose last
option's label does not open with `None`, naming the question. A question whose kind it cannot read
is admitted, never guessed from its wording, since a question can be asked again.

[§ 43](46-s43-the-persons-go-on-the-approach-before.md#the-ask-and-what-it-carries)'s approach ask
offers one plan, first and again on a changed plan, and its decline is the rejection option on that
ask, worded as one; it adds no answer and no record value. It is one of the two rejections that
start no further round: a decline ends the pass with the claim and the tree kept, by § 43, so its
description states that, and carries no off-machine note, since nothing it starts searches. The
other is the rejection of a [change to the test plan or a
scenario](50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go):
what stands is still held, and the session proposes another change or none. This section adds no
setting, and a project stating nothing is held to it.

### A question that can end the work is put alone, and before the rest

**A question with an option after which the work is not done goes in a call of its own**, before
any question that has a subject only if the work goes on. Such an option ends, releases, declines
or leaves the work, or files nothing. Put beside a question about how to do the work, it has the
person settle details their other answer discards.

- **An answer that ends the work** ⇒ no question about that work is put.
- **An answer that carries it on** ⇒ the remaining questions are put in the same pass. They may
  share a call only where none depends on another's answer.

Where a role puts its questions in the reply rather than through the question tool, the reply asks
the ending one alone, in the same order.

**It reaches every ask with such an option**, whichever kind
[the section above](#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none)
makes it: releasing or keeping a claim, a take-over, the finding of
[§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s
built check, [§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)'s
go on the approach, the filing role's duplicate, fit, built, contract and exemption asks, setup's
offers to write or apply what it prepared, an offer to file a type baseline's burn-down, the gate's
three outcomes, [something an item is done through and the code
lacks](06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts),
the go of a deploy, of its live data step or of a release, a question an agent or a
leg hands back to the session, and any other stop whose options include not doing the work. ⛔ The
rejection a design question carries is not such an option: it starts a further round and ends
nothing, except on § 43's ask, whose decline does end the pass.

The merge ask and the checks a person answers before it are outside this rule, since no answer to
them ends the work: what may share a question there is
[§ 7](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does)'s alone.

**An ending question is declared in its `header`, which ends with `go?`**: `Claim: go?`,
`Built: go?`. The mark stands at the end because a design question's stands at the start, so one
`header` carries both, as § 43's `Design: go?` does, inside the tool's 12 characters.
`scripts/named_work.py` refuses a call that puts a question so marked beside any other, naming it.
⛔ It reads the mark and never the wording: an ending question put without the mark is admitted,
since a false match would refuse a live question, so each role's text names the mark where it puts
one. The enforcement suite reddens on a sentence of a shipped skill, reference, agent or script
that joins an ending question to one depending on it. This section adds no setting.

### An artifact states what is true now

**No artifact a role writes carries a record of the pass that wrote it unless the person running
the role asks for one.** An artifact states its current content, and a stale line is **replaced**
rather than annotated beside its replacement. What the pass itself did — which figure it moved,
what it found wrong, which document it brought current — goes in the reply
([§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)), which is read once and kept nowhere.

**Four shapes carry the rule, named so that a gate can hold them**: a dated record of a pass, a
figure stated beside a former value, a clause whose subject is the pass before this one, and a
per-pass paragraph appended where the line it corrects should have been overwritten.

**The exception is an ask.** Where the person running the role asks for history, it is written
where they ask for it. The default is off, and **a role never decides on its own that a record of
its own run is worth keeping**.

A landed record an entry carries as its content is none of those shapes. The test is whether the
line states something still true — this item landed as that commit, these are the figures now —
or states what a pass did to the document.

**An artifact the procedure exists to produce is content, not annotation.** Where a role's whole
output is an account of work — § 9's day log is a day's, and § 13's record of who answered a check
is a pass's — that account **is** the artifact somebody asked for by mapping the role, and the
rule above bites on what such a file accumulates *beside* its own content rather than on the
content itself.

**It is not an invariant over the past.** Existing artifacts stand as they are, by the carve-out
§ 6 makes for commit history and [§ 8](11-s8-language-register-audience--per-artifact.md#prose-line-width) makes for prose that predates a width: a
document comes under this rule where somebody is editing it anyway. Nothing here licenses a sweep
that rewrites every document, which is why a gate holding this reads the lines a change **adds**.
A project may hold a set of its documents to the rule whole, old lines included, and its gate then
reads every line of them.

[§ 3](06-s3-tracker-port.md#a-duplicate-is-folded-into-the-item-never-a-second-item-filed)'s default applies this to a
work item's body: `rewrite` keeps nothing of what the body stated earlier. Its `append` mode is not
an exception to this rule. The dated section it adds carries the new material, which is content,
and the pass that wrote it is recorded in the comment beside it, never in the body.

Procedure rather than configuration, and **no key on this surface turns it off** — the placement
authorship has under § 6 and the reply's register under § 8. The cost
was measured where the habit was: the ordering document this repository then planned with had
grown seven dated revalidation paragraphs, 70 of its 469 lines, every figure in them stale and
every standing fact in them already argued in a row of the table.

```yaml
# procedure: audit_trail
```

**`audit_trail` is the key this surface will never declare.** A rule that is procedure everywhere
is the rule an adopting project is likeliest to reach for a switch on, and a key accepted in silence
is the rule gone with nothing refusing it.

### A comment in code is written where somebody asked for it or a tool reads it

**A role adds a comment to code only where somebody asked for it or a tool reads it.** A docstring
is a comment here.

| a new comment | what a role does |
|---|---|
| asked for by the person, by the item, or by a practice the project states ([§ 59](65-s59-the-practices-a-projects-software-is.md#59-the-practices-a-projects-software-is-written-to-collected-looked-up-and-read-against)) | writes it |
| read by a tool: a lint or type pragma, a licence header, a docstring that generates documentation or a program's help | writes it |
| anything else | does not write it |
| a record of the pass, or of what the code used to be | does not write it, unless the person asked for history ([above](#an-artifact-states-what-is-true-now)) |

- What the comment would have explained goes into a clearer name, or into the body of the change.
- A comment a tool reads is known by the marker that tool documents, and only where the project
  uses the tool.
- A project asks through § 59: a document under `practices.sources`, an entry in
  `practices.record`, or, where it names no source, a rule its own lint or CI configuration
  enforces. A practice a lookup found asks for nothing, and none that asks for comments is written
  into the record from a lookup.
- Existing comments stay, and no role sweeps them. One the change makes false is corrected or
  removed in that change by the role making it.
- The implementing role reads its own added lines against this before it hands over, and the
  reviewing role reads the change for it. Each names the line and reports the comment as
  unrequested, and neither judges its wording, since no check here judges prose
  ([§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)).
- A comment on a line the change did not add is no finding of this reading, and a line only moved
  or indented again is not added. A missing comment is a finding only where the person, the item
  or a stated practice asked for it.
- Every agent handed code to write is given this section whole in its brief, with what was asked
  for.

It covers comments in code, and not comments on an item or a change. No key on this surface
carries it.

### A figure computed from the repository's own files is read when wanted, never kept

**No artifact, generated or written by hand, carries a present-tense figure computed from another
file of the same repository** — a file's size, its line count, a count of its sections. Such a
figure moves with every edit to the file it is computed from, so it is rewritten into every change
touching that file, and two changes in flight conflict on it, or it is left stale. Where the
figure is wanted it is read from its source at that moment: a part's size is
[`surface.py`](14-s11-session-context.md#a-citation-of-this-surface-is-read-through-its-reader)'s
answer, never a line of the index.

Three figures are not this. A **recorded measurement**, dated, states what was
true when it was taken. A **configured limit**, such as § 38's size ceilings, does not
follow a file's edits. A **figure a carrier prints** is read the moment it is wanted.

The surface's index is the measured case: each entry carried its part's size, so every change to
the surface rewrote it.

### What an acceptance condition is written as

**An acceptance condition states the failure being prevented, never an absolute.** An absolute —
*every*, *all*, *never*, or a wording read as one of them — is wider than the failure somebody
wanted gone, and nothing in the sentence says which part of it was meant.

The wording outlives the reasoning that produced it and becomes what a later measurement is taken
against. Measured: a condition asked that a listing return the entries *other* than the dominant
one, which reads as *all of them*; the goal was that one entry cannot crowd out the rest. The
change that landed capped each entry's share, so only some of the others could ever show — and a
session that measured the wording called the merged change defective and proposed undoing the cap.
The condition was wrong and the code was right: a strict wording looks like the safer one to write,
and what it produces is correct work reported as failing its own criterion.

**It is not a licence to read a condition down.** A leg that finds the wording and the failure
apart says so and asks, by [*Nothing is deferred*](#nothing-is-deferred), and the session holding
the item rewrites it, after the person's answer where the outcome or a criterion changes. A reader
who decided alone that an unmet condition meant something narrower would be the same defect pointed
the other way.

⛔ **Each criterion can be answered when the change is merged, or on a deploy target, and none needs
later sessions or later merges.** Where somebody asks for a figure over those, the criterion says
what the change has to do. The merge closes the item. An item that already asks for such a figure
is closed by its merge too, and the merge ask, or the reply where none is put, says that the figure
is not read. A criterion on a deploy target is held by
[§ 41](44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge).
A review of the records compares its own figures and holds no item open
([§ 61](68-s61-the-review-of-what-mjolnir-recorded.md#whether-a-fix-worked)).

**Anything else the item states wrongly is corrected on the item too**, so that the plan, the
tests, the review and the person deciding the merge read one text. A correction of fact — a path, a
name, what the code does today, a figure — is written without a question and named in the reply.
Either kind is written before the implementation plan. ⛔ A run that cannot reach a person stops at
a correction that needs an answer, and never answers for them. An item with nothing to correct is
not written to and raises no question. The record that holds this is
[§ 47](50-s47-an-items-research-and-the-read-only.md#a-correction-to-the-items-own-text)'s.

The form is stated and the wording is not. No heading, language or template text comes from here,
the heading half being [§ 4.4](07-s4-work-item-facets.md#44-template)'s. Whether a sentence is *present*, and whether anybody
can answer it yet, are other rules' questions; so is how much of a condition a check can decide,
since a condition answered half by a machine and half by a person is phrased under this rule
whichever half reads it.

Nothing decides this rule. Whether a sentence names a failure or an absolute is a reading and not a
computation: the same word is an absolute in one condition and the failure itself in another — *no
credential is written to the log* is both strict and exactly what is being prevented. So no
`readiness:` predicate and no `done:` check is answered out of it, and no gate refuses an item by
it. What it binds is whoever writes an item and whoever reads one.

Procedure, and no key on this surface carries it: a project supplies no value for it, by the test
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) states.
It stands here rather than in a role's text because several legs read the one sentence.

### What earns a test, and what makes its red believable

**The tier this binds is the one a project's ordinary build runs, and nothing else** — no process
the build did not start, no dependency the run has to stand up. So a stand-in for a dependency is
not a cheaper test in this tier; it is a missing one in the tier past it, and the tiers past it
have a discipline this does not state. The values the tier axis takes and the two facets they
derive from are [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s, and what a
local verdict proves is [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s —
neither restated here, because two vocabularies for one tier is what
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check) already refuses
one list over.

Nothing below refuses a change. No `readiness:` predicate and no `done:` check is answered out of
it, no gate fails a change for carrying no test, and a project that states no testing discipline of
its own behaves exactly as it does today. What it binds is whoever writes a test: the implementing
leg [above](#what-carries-the-item-forward-and-where-it-stops-to-ask) — its role where a project
maps one, and the session itself where none is mapped — and the reviewing role reading a diff that
adds one.

**A test is a ceiling and not a floor.** It earns its place by covering a decision — a branch, an
ordering, a parse, a boundary — that is expensive to reach from end to end, and one that re-asserts
wiring is bloat: it slows the suite, it is rewritten every time the wiring moves, and it teaches a
reader to distrust a red. What a project's cases cover is the **intended extent** rather than a
menu with gaps to fill in, so a decision nobody made is not a case somebody owes.

**Where the project has an end-to-end suite, a unit test is for critical logic only.** Critical
logic is a decision the paragraph above already admits, where getting it wrong loses or exposes
data, moves money, changes who may do what, or cannot be undone. Everything else that can be
observed is shown by a scenario, and [the item's test
plan](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit)
says which. A project with no such suite has no such limit.

**A unit test tests an independent piece of code, so a change runs the tests of what it touches and
not the tests of code it leaves alone.** How far past the changed files it goes follows how much the
change can break ([§
57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)): their
own tests, then the tests of the code that uses them, then all. A document or a configuration file a
test reads is an input of it like code, so a change to one runs that test. The full set still runs
after a merge and before a release. A project turns this on by
[§ 2's `selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them);
where it states none, every change runs every check.

**Fakes over mocks, and the seam a fake stands at is named rather than assumed.** A mock asserts
the call its author expected, so it reddens when the call moves and stays green when the behaviour
does; a fake answers as the thing it replaces and fails on the second. A default nothing can be
substituted at is advice the code refuses, so the seam is half the rule. **Mocking a store proves
nothing**, so a test that needs a store runs against a real one — and a store the run has to stand
up belongs to the tier past this one.

**A test is proved to bite.** The violation is written first and the red confirmed, because an
assertion written before its break tends to match only the break its author imagined. **The undo
for a deliberate break is a copy of the file**, never version control's own checkout of it: that
cannot tell the break from any other uncommitted edit to the same file and takes both, and against
a file nothing tracks it does nothing at all — so the break survives into the tree with every check
green. Confirming the red is not the whole of it: a break the assertion reddens on by another route
leaves the test believed and unexercised, as measured on this repository's own checks
([the reasons](../../../../docs/single-source-of-truth/52-a-check-that-carries-the-mode-is-asserted.md#a-check-that-carries-the-mode-is-asserted-to-redden-on-a-violation)).
The same rule for the checks a document role ships is #28's.

**A test is read off what was asked for, never off the implementation it is about to judge.**
What an assertion is derived from is the item's own acceptance statement, the interface the caller
wants, the behaviour somebody described — and a test derived from the code instead asserts the
behaviour that code **has**. The failure is error propagation, measured on a model writer: where
the implementation is already wrong, the fault is copied into the assertion, after which the two
agree and the defect is masked, so the suite reddens on nothing it was written to catch
([the reading](../../../../docs/test-first-for-a-model-writer/04-what-the-model-writer-evidence-says.md#what-the-test-was-conditioned-on-moves-a-great-deal)).
An assertion weakened until it passes fails this rule too: a case that prints what the code
returned, or that asserts only that a call came back, has been derived from the run rather than
from what was wanted, and the same reading measures that shape as the majority of what a model
writer produces unprompted.

**The ordering is not the rule, and a session is free to write the test second.** *Write the test
first* is one way of guaranteeing the test was not derived from the implementation, not the
guarantee: a writer that already holds the implementation it intends — the ordinary state of a
session that has read the code before writing anything — satisfies the sequence and has lost the
only thing the sequence stood in for. Isolating the sequence as such moves nothing on either
writer, while isolating what the test was conditioned on moves a great deal
([the reading](../../../../docs/test-first-for-a-model-writer/04-what-the-model-writer-evidence-says.md#what-the-model-writer-evidence-says)).
This and *proved to bite* above are two rules — that one plants a violation against a test that
already exists and confirms the red, this one says where the test's content came from, and either
can hold with the other broken.

That paragraph speaks of unit tests. The one exception is an end-to-end scenario, which is [written
and recorded before the implementation's first
edit](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit),
by the person's decision rather than by anything the reading above supports.

What this does not reach: a red whose cause is a stub or an absent import rather than an absent
behaviour is the rule above's, and where a project states a floor it is also [§
16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s
— a red's cause cannot be read off where the test came from. A test weakened, re-aimed or deleted in
the same change that reddens it is a later act than the one this governs. What the item's test plan
names, and an end-to-end scenario, are held by [§
47](50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go).
A unit test's code that no longer checks what its line says is a reviewer's finding with no
mechanism behind it. The **design** claim usually made for writing the test first — that wanting to
call something that is not there is what exposes a bad interface — rests on an experience a model
writer does not have, is unmeasured for one, and is not what this rules on ([the
gaps](../../../../docs/test-first-for-a-model-writer/06-what-no-source-answers-for-a-model-writer.md#what-no-source-answers-for-a-model-writer)).
Where an item keeps no ledger, nothing decides this rule: no check reads where a test's text came
from, the one record of what a session has already read is [§
22](25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made)'s
and is kept for deduplication, and the reader named at the top of this subsection is frequently the
session that wrote the test. Where an item keeps one, the test each criterion is read by is written
in a context holding no reading tool and confirmed by a critic that did not write it, which [§
44](47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)
states.

**Assert values, never key sets.** A parity check written over key sets passes on the very defect
it exists to catch: two structures whose keys agree and whose values do not. **A fixture thinner
than the production shape tests the fixture** — a case whose input carries only the fields the code
under test reads answers about a record nothing produces, and the fields it leaves out are where
the defect is.

**What stays project-local**, by
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls):
**a coverage figure**, **the naming a case file carries**, **the layout cases sit in**, and **the
suffix that marks a tier**. Each is a real decision and none of them generalises
([the reasons](../../../../docs/configuration-surface/14-the-unit-tier-and-why-its-rules-are-on-the.md#the-unit-tier-and-why-its-rules-are-on-the-surface)).
The suffix is also a tier boundary, so a project leaving it unwritten has a tier nothing downstream
can see and its own build cannot run unaided.

**Procedure, and no key on this surface carries any of it.** Nothing above is a value a project
supplies for a role to read and decide what to do next, by the test
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) states;
the rules are read by the two legs named at the top of this subsection. What a project *does*
configure about its tiers is
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s and
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s. A project may still hold
rules of its own, which are additions to this rather than a second statement of it — and the form
the rest of that store is classified under is #40's.
