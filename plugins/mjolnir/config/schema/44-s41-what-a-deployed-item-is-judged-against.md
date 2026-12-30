## 41. What a deployed item is judged against, and the readings a person is handed

```yaml
verify:
  carrier: list | none             # required; absent_reason
  identity:                        # required_when: verify.carrier = list
    staging: "<the command printing the commit this target serves>"
  baseline:
    ref: "<the ref the comparison calls before>"  # required_when: verify.carrier = list
    harness: "<durable; never a temp directory>"  # required_when: verify.carrier = list
  breakpoints: []                  # required_when: verify.carrier = list
  browser:                         # default: {}
    staging:
      launch: "<the command that drives a browser and writes one screenshot>"
      origin: "<the origin the readings are taken on>"
      allowed: "<the command printing the origins the target itself allows>"
      gate:
        credential: "<the variable the gate's credential is read from>"
  smoke:                           # default: {}
    staging:
      command: "<the command that shows the target works at all>"
      credentials: ["<a variable the command reads>"]
  rounds: 3                        # default: 3
  absent_reason: "…"               # required where the carrier is none
  revisit_when: "…"
```

[§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer) maps a status to the `accepted` role and
gives it `writer: orderer`;
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target) refuses a release
while any item in its publishing set is short of that role. So the state is read by a release and
written by nobody the procedure can ask as. Between the deploy that puts code on a target and the
release that ships it, somebody other than the session that built the thing looks at it
on the target and judges it against the item's own criteria. ⛔ **This facet is what that stage
reads, and the role it configures records readings rather than the verdict.**

It states no host, no service, no recipient, no credential, no breakpoint *name* and no stack —
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column read
against this role, exactly as § 33 reads it against the deploying one.

### Its own role, and the two grounds that rule it apart from the reviewing one

This is a role of [§ The loop](03-the-loop.md#the-loop)'s and not an arm of the reviewing one, on two grounds,
each a thing the reviewing role does that this one may not:

| the reviewing role | this role |
|---|---|
| writes the record a merge is refused on, and drives the change's own plan | ⛔ **writes no status at all**, the one it is about being `orderer`'s by § 4.2 — but for the close a last held reading writes, below |
| fixes what it finds, under the same work item | ⛔ **fixes nothing**, a failing criterion stepping the item back instead |

Neither ground is about when the two run. A reviewing pass that happened to run against a deployed
target would still be refused the status and would still fix what it found.

Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)
this role is entered by that run, once for each item, and both grounds hold there: it writes no
status, fixes nothing and files nothing, and hands its record to the run, which has the defects
fixed under one work item. Outside one it is entered as below, and what it does is what this section
states.

It is entered by a person, as filing and gating are: § The loop's leg table runs from a started item
to a merged change and claims nothing after it, and what this role needs — a target already serving
the commit, and somebody's attention for the residue — exists on nobody's schedule but theirs. A
role entered by a person is a role skipped whenever nobody asks, and what the skip loses here is
read by § 33's precondition: the release stops, naming every item short of the role.

### What the criteria are read from, and the four buckets one falls in

The criteria are the item's own, by [§ 4.4](07-s4-work-item-facets.md#44-template)'s `acceptance` section, and ⛔ **they are
read per criterion before any instrument is chosen.** The criteria decide which tiers are needed;
the available tiers never decide which criteria get read.

⛔ **Where the item keeps a criteria ledger
([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)), the criteria are the
ledger's, named by its ids.** The ledger is the list the readings before the merge were taken
against, and a second list read off the item's body could disagree with it. The record therefore
carries the ledger's wording and the evidence bundle's reading
([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#48-the-qa-reading-and-the-evidence-bundle-a-person-is-handed)) beside each reading taken
on the target, so the two line up criterion by criterion. A criterion the readings name and the
ledger does not hold is refused. A ledger criterion the record carries no reading for is reported
by id and wording, and holds the item: a record silent about one of the item's criteria reads as one
that covered it. A ledger that is kept and cannot be read is a refusal, never a record taken as
though none were kept. The reading from before the merge is the bundle's own derivation, the one
the change's section was rendered from, so a criterion the ledger stands uncovered reads uncovered
on both. The ledger is read in the repository the item's work is in, which on a project with
several code roots ([§ 4.7](07-s4-work-item-facets.md#47-code-root)) may not be the one the target's act is in.

| the bucket | what the record carries |
|---|---|
| measurable on the target | the reading, and the target it was taken on |
| measurable only elsewhere | the environment, **and why the target could not be it** |
| not measurable until a later target | the criterion stays held on the item, by the next subsection, and ⛔ **the item is still accepted** |
| no referent at all | ⛔ **unanswerable, naming whose it is to supply** |

⛔ **The third bucket does not split the item.** § 33's precondition refuses to carry an unaccepted
item, and a criterion that cannot be met until that release runs would deadlock the gate against
itself. A criterion left on an accepted item is a promise nothing answers for, so one that is
genuinely wrong for the target is rewritten before the move — which is [§ An artifact states what is
true now](03-the-loop.md#an-artifact-states-what-is-true-now) rather than a licence to drop it.

⛔ **The fourth holds the item whatever the measurable half says**, and it is reported rather than
resolved: a criterion naming a state no design source ever drew is somebody's to supply, and
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish) makes naming them the report's job.

### `identity`, and the two readings of a deployed commit that are wrong

`identity` is a mapping from a target's own `name` to the command that prints the commit that target
serves, and the names are § 33's. A key naming no target is refused with the names the project
states — [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#which-target-a-tier-is-refused-against)'s resolution against the same list — and
this facet carries no target vocabulary of its own. A target with no entry is one no pass may be
taken against, reported by the role and not refused by the reader.

⛔ **The command reads a file inside the running target.** Two readings that look like the answer are
refused by the rule rather than by a key
([the reasons](../../../../docs/configuration-surface/46-the-stage-between-a-deploy-and-a-release.md#the-two-wrong-readings-of-a-deployed-commit-and-why-neither-is-a-key)):

- **An artefact's digest is not the commit.** A reproducible build yields the same artefact from a
  different commit, so an identical digest is no evidence that a deploy is current.
- **The integration branch is not the target.** It runs ahead of every target routinely, so a
  reading taken off the branch accepts code nobody deployed.

An earlier note is not the reading either: two notes written the same afternoon can disagree, which
is why this is a command run in the pass rather than a value the configuration states.

⛔ **A reading taken before the commit the target serves cannot accept the item that commit
changed.** The carrier asserts it: a reading whose own stamp precedes the commit's
is refused, naming both, because it is a measurement of code the target was not yet running.

The project carrying `verify.carrier: list` and `deploy: []` is refused with both keys named: there
is no target for `identity` to be keyed on. The converse is not refused: a project may deploy and
have somebody accept by hand, which is this facet's own `none`.

### `baseline`, and what the comparison is for

`baseline.ref` is the side the comparison calls *before* and `baseline.harness` is the durable path
both sides are built under. The comparison answers what the change did to every page nobody wrote a
scenario for. ⛔ **The harness is never a temporary directory** — a comparison whose two sides are
gone cannot be re-read when somebody disputes it.

Content parity is measured, not assumed. Two copies differing only in the code under judgement is
the instrument; two copies differing also in their data is a diff nobody can attribute, so the pair
of counts is a reading the record carries and not a precondition the role asserts.

A component with no standing instance is provisioned, not skipped, and the provisioning run carries
its own pair: a checksum of the subject's data before and after, and that no fixture was left. A
fixture existing on one side only is a fixture and not a comparison, and the record says which it is
— capturing a new component on the baseline side photographs an absence.

### `breakpoints`, and why it is surface rather than a list the role is handed

`breakpoints` is the widths a handover may name, and a width it does not carry may not be named. It
is surface by [§ 36](39-s36-a-skill-that-is-no-leg-of-the-loop-and.md#36-a-skill-that-is-no-leg-of-the-loop-and-why-none-is-carried-here)'s test — a
role reads it to decide what to hand over.

The values are widths and never names; a project writing a name is refused with the rule named. `[]`
is the statement that no width may be named.

A width no drawing covers is unspecified rather than wrong, and the gap is reported: this key states
which widths a handover may be *about* and says nothing about what any of them should show.

### `browser`, and how a screenshot reaches a gated target

`browser` maps a target's own `name` to the instrument a screenshot reading on that target is taken
with. The names are § 33's and must be ones `identity` judges on, since a reading on a target no
pass may be taken against reads nothing. What makes a reading on a deployed target work is a set of
facts about the target, not about the change: which hostname is an allowed origin, how the gate in
front of it is answered, how a browser is started at all. Stated once, those facts are not
rediscovered by trial on every pass.

| key | what it states |
|---|---|
| `launch` | the whole command that drives a browser and writes one screenshot, run in the repository the target's act is in |
| `origin` | the origin every reading on the target is taken on: `http://` or `https://`, a host and an optional port, with no userinfo, path, query or fragment |
| `allowed` | the command printing the origins the target itself allows, one per line, read off the running target's own configuration |
| `gate.credential` | where the target has a gate, the **name** of the environment variable its credential is read from |

**The command is handed the reading it is to take through its environment**, never through its
arguments: `MJOLNIR_ORIGIN`, `MJOLNIR_WIDTH`, `MJOLNIR_OUT` (the file to write the screenshot to)
and, where a gate is stated, `MJOLNIR_GATE_CREDENTIAL`, which carries the variable's name. How the
gate is answered is the command's own: a gate can hang a browser library's built-in credentials and
answer only to a header sent on the frontend origin, which is a fact the project writes into its
command once. A reading is one width. Its file and what the command printed are kept under
`baseline.harness`, which is durable by the rule above.

⛔ **The credential is named and never valued.** § 28 states that a credential is not a private
value to move out of the tracked file, and § 14 holds every credential out of every configured
value. So `gate.credential` is a variable name. A value carrying a credential's shape anywhere in
this block is refused, and so is a header, basic-auth or URL credential written into `launch` or
`allowed` as anything but a `$` reference to a variable. A name that `environment.inherits` does
not list is refused too. ⚠️ A literal written anywhere else, with no shape and no flag around it,
is a string like any other, and no reader can tell it apart. A variable the gate
names and the shell does not hold stops the pass before any reading is taken. That is a
precondition, not a defect in the subject.

⛔ **An origin the target does not allow is refused before any reading is taken.** The `allowed`
command runs first, and the stated origin has to be one of the lines it printed. A target answers
a disallowed origin with a page that looks broken: requests refused across origins, and sign-in
buttons that do nothing. A reading taken there is about the origin, not the change. A command that
prints nothing leaves the allowed set unestablished, and that stops the pass too.

⛔ **A target with no instrument stated has no browser reading, and the record says so.** That is not
a pass: the record carries `browser.instrument: null` and the sentence saying no screenshot was
taken. Where an instrument is stated, the record holds each reading against it. A reading taken with
another command or on another origin is refused, as is a width `breakpoints` does not carry. So is a
reading whose command exited nonzero, and one naming a file that is not a screenshot kept under the
baseline's readings. A width it does carry with no reading holds the item. Each reading carries the
instrument and the origin beside it, with its date held to the commit the target serves by the same
arithmetic as every other reading.

### `smoke` and `rounds`, and what a check of a deploy reads

[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)'s
run reads both keys, and the accepting role reads neither.

`smoke` maps a target's own `name` to the short test that shows, right after a deploy, whether the
product works there at all. The names are ones `identity` judges on. A target with no entry has no
smoke test, which the run reports as not run and never as passed.

| key | what it states |
|---|---|
| `command` | the whole command, run in the repository the target's act is in |
| `credentials` | the **names** of the environment variables the command needs, each one `environment.inherits` lists |

⛔ **The command changes nothing on the target.** It is stated per target because a test fit for one
target may write to another, and a live target is only ever given the test stated for it. The
command prints how many cases it ran, in the form
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
states: `executed <n>`, once. A count of zero, and output with no count, are each a test that did
not run. ⚠️ Nothing here can tell that a command writes nothing: that is the project's to hold.

It is neither [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s
smoke scenarios, which a change runs before it is opened, nor
[§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)'s
smoke tier, which a release runs first at its own head.

`rounds` is how many rounds a run takes before it stops with defects left and asks the person.

### What the role records, and what it may not record

⛔ **Every criterion carries a reading, the environment it came from, the instrument and a date**,
and that record is content rather than an account of a pass — the carve-out [§ An artifact states
what is true now](03-the-loop.md#an-artifact-states-what-is-true-now) makes for an artifact the procedure exists
to produce. A negative reading expires with the copy it came from, so an absence names the copy and
its date.

⛔ **What the role may not record is the verdict.** The readings are what is true now and are this
role's; *who judged it and when* is provenance, and the only thing carrying it is the status move
itself — which § 4.2 gives to `orderer` and this role never asks as. A pass writing a person's
judgement on their behalf has fabricated an attestation, which is refused wherever it is reachable
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)).

So the role says plainly that the move waits on that person's word, and the carrier asserts the
refusal. § 4.2 closes the set an ask may be *made* as to the procedure and the deploy, and this
status's configured writer is neither — so an ask naming `procedure` is refused against the
configured writer, and one naming `orderer` is refused before the configuration is read at all, as a
claim to be somebody. There is therefore no writer this role could ask as, and the record carries a
standing and no status word. ⛔ Nor does it hand the go
[§ 4.2](07-s4-work-item-facets.md#a-status-workflow-that-differs-by-item-type) moves an `orderer`
status on: that go records an answer the person gave, and the answer this role would record is the
judgement it may not give.

⛔ **Residue — a defect the pass found that belongs to no item — is named in the report in one line
and is not filed.** Opening an item is the person's call. This is no exception to
[§ Nothing is deferred](03-the-loop.md#nothing-is-deferred): that rule has work found done in the change in hand,
and this role holds no change — it judges a deployment — so there is nothing to do the work in and
nothing is filed out of a pass.
Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#what-is-a-defect-and-what-is-not)
the same line is a defect of no item, fixed under the run's umbrella item. Outside one it is named
and nothing more.

**A criterion read on the target or elsewhere may carry a `verdict` of `pass` or `fail`**, beside its
reading and in the readings file handed to `verify.py record`. It says whether the reading meets the
criterion and never whether the item is accepted.
[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#63-the-check-and-fix-of-a-deploy-repeated-until-no-defect-is-left)'s
run needs one on each such criterion; an accepting pass outside a run states none, and its record is
the same without them.

### The machine half is launched elsewhere, and the handover is what is left

Every non-visual reading is taken first, and only what is left is handed to a person. The
person-judged tier is the one place on
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-four-values-are-derived-so-no-adopter-adopts-a-vocabulary)'s axis where the answerer is
human; taking the machine readings first makes the handover one criterion wide rather than one item
wide. Its machine half is larger than its judged half.

⛔ **This role launches no test tier.** The screenshot instrument `browser` states is not one: it
takes one reading of the target per width and selects no set of cases. Launching a change's test
tiers is the reviewing leg's by
[§ The loop](03-the-loop.md#the-loop), which names the two launches beside it, and neither is this
role's — so what
this role does with a tier is read what it reported, exactly as § 33's deploy does. Which tiers
exist and what each needs is § 31's; what a run executed and the floor it is judged against is
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s. A skip is a
precondition and never a hope: a scenario that did not run is reported against the count the
deployed commit declares, by that section's arithmetic, and ⛔ **a tier that did not run is never
reported as a tier that passed**.

A project mapping no reviewing role has nothing that launches a change's tiers beyond its
end-to-end scenarios, so this role's machine half is those and whatever that project's own build
already ran, and the record says so. A release's
runs at its head (§ 56) are of the release and not of this item's change. That is not a licence
for this role to launch one.

An environment failure consumes no cycle of the pass and is reported as a precondition, never as a
defect in the subject: a target that would not come up reads exactly like a subject that is broken.

⛔ **A credential reaches a run through the environment and never an argument**, by
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary)'s rule, and never enters a transcript.

### A criterion only a deploy target can answer, and what holds it past the merge

A criterion whose reading needs a deploy target — a rerun against the served stack, a figure only
live traffic gives — cannot pass at a change's head, so it is never a line of the change's plan.
⛔ **The finishing role names every such criterion before the change is opened, and holds each on
the item** with `held.py hold`, which writes a comment the port reads: the criterion, the target it
is read on, and the role that reads it. The merge ask names each one with those three. Where the
project maps no role reading a target (`verify.carrier: none`) the hold says so, the ask says so,
and nothing reports the criterion as covered; a person records the reading with `held.py
reading`, under the procedure's own tracker credential. A tracker that cannot
read its comments back holds nothing, and the hold is refused rather than written where no role
after the merge could read it.

⛔ **Nothing is held for later sessions or later merges**, by
[§ The loop](03-the-loop.md#what-an-acceptance-condition-is-written-as), and `held.py hold` refuses
`sessions` as a place in every project. A row for `sessions` in an old hold no longer counts,
whether it is unread or was read as failing, while a deploy-target row of the same comment does. An
item whose change merged under such a row is closed by the starting role with `held.py close`,
which reads on the host that the change merged, writes on the item that the figure was not read, and
refuses while a deploy-target criterion is unread.

⛔ **The item does not read as complete while a held criterion is unread**, which is said per
tracker:

| the tracker | the closing reference | the last status |
|---|---|---|
| keeps a status beside open and closed | stays, and the item may close at the merge | the port refuses it to every writer that asks through it, a deploy's sweep included, until each held criterion reads passing. ⚠️ A status the host's own automation or a person writes outside the port is not reached, and `held.py hold` names that writer where the project's last status has one |
| keeps only open and closed | withheld: `held.py closing` gives none, and [§ 3](06-s3-tracker-port.md#what-a-merge-closes-and-the-comparison-that-holds-it)'s comparison counts the item as not meant, so a body, commit or merge text that would close it stops the merge, naming that text | written by the reading that clears the last held criterion: directly where its writer — under `writers`, the `rest` class's — is `automation`, the merge's own, in the withheld reference's place, and asked through the port as any other writer otherwise |

A reading is recorded with `held.py reading`, as a comment, and a failing one keeps the item held.
⛔ **A hold and a reading count only from the identity the tracker authenticates as**, the
procedure's own credential: a look-alike anyone else posts neither holds nor clears. Where that
identity cannot be read, every hold counts and no reading does, so the item stays held. A hold
whose comments could not be read is never read as none: the reference and the last status are both
withheld until it is. A change whose reference is withheld lands with a message naming no item, so
a reader that attributes landings by that reference — § 58's batch, the hours breakdown — does not
count it for the item.

⛔ **A held criterion read as failing refuses the accepted status too**, on every tracker and to
every writer that asks through the port, until its latest reading passes. One with no reading yet
does not, since a criterion only a later target answers must not hold the acceptance the release
to that target waits for. Comments that could not be read refuse it.

⛔ **A plan line is not moved out of the plan to get past review.** A plan line is a task-list line,
bulleted or numbered, at any indent, and the plan is the section holding the most of them, its
sub-headings included; one outside it — under a heading
[§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry) configures aside,
whose section is its own — left the plan and is held as unrun. Such a line, or an unticked one,
refuses the reviewing role's `plan_run_by` record, which reads the change's body before it writes,
and withdraws the finishing role's merge ask, which reads it again.

### What a failing criterion does, and the step this facet does not invent

⛔ **A failing criterion steps the item back under its own number, and the step is
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s.** The role asks for it, naming that section's
`acceptance_rejected` trigger, and invents no backwards edge: a project ruling none has the ask
refused with the key named. The pass is then re-run against the deploy carrying the fix, the same
item and the same number, because what was judged was a commit on a target rather than a change on
the host.

Only the role moves, by § 32: the item's text is not rewritten by the step back, and naming what the
step contradicts in the body is this role's obligation rather than the port's.

Inside a run of [§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item)
the step back is not asked for: the item keeps its role, so the next round is still handed it, its
failed criteria are held, and the fix is made under the run's umbrella item. Outside one the step
back is asked for as above, under the item's own number.

### `carrier: none`, and the two shapes of that absence

A project that judges nothing on a target states `carrier: none` with its reason, and this role runs
nothing and is asked for no verdict. The reader names it among what is unavailable, with the
consequence rather than the key alone. Two shapes reach that one carrier, and the shipped examples
state each of them: a project that deploys nothing, so no target serves a commit for a reading to be
taken against; and a project that deploys and maps no `accepted` status. Only the first is refused
from the other direction — `carrier: list` beside `deploy: []`, above — because the second is a
ladder this surface permits a project to map a subset of.

A key stated beside `none` is refused rather than ignored — § 34's rule for the same shape.

⛔ **This key is required of every project, so a configuration that does not state it is refused** —
[§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)'s case: the absent form is stated here and
in every shipped example, and configurations outside this repository are refused until each writes
the key.
