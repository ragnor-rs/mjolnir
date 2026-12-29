## 49. A merge a project's policy admits, and the record it writes

`merge.mode: auto_when_proven` ([§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps))
is the one setting [§ The loop → The merge ask is the default](03-the-loop.md#the-merge-ask-is-the-default) admits
in the merge ask's place. This section states what it admits, what it reads to admit it, and the
record it writes. ⛔ **A project stating `ask`, or nothing, reads none of it**: the finishing role
asks, exactly as § The loop states, and the carrier below exits before it reads anything.

```yaml
merge:
  mode: auto_when_proven
  tiers:                                  # optional
    - name: "<the name a record carries>"
      paths: ["<a glob every path the change touches matches>"]
      max_changed_lines: <lines added plus lines deleted, across the change>
      max_deleted_lines: <lines deleted, across the change>
```

Path and size tiers narrow what the setting admits where a project states them, and are not
required: a project leaving `tiers` out has a change admitted on its proof alone, whatever it
touches. A tier is a deterministic rule over the change as the host lists it. A path is read from
the repository's top; `*` and `?` stay within one directory and `**` crosses any number of them. A
renamed file's old path is held to the tier as well as its new one, and a removed file's lines
count as deleted. ⛔ **A file the host lists with no line added and none deleted is unmeasured, not
zero**: a binary or a mode change has a size no line bound reads, and a rename is no exception,
since the host lists a rename whose content changed the same way. A change carrying one is asked
about. ⛔ **The reader refuses at load** a `tiers` key written empty, a tier with no name or a name
stated twice, one with no glob, and a bound that is not a whole number of zero or more. Under this
setting it refuses any other key in the block too, since a limit written under a misspelt name would
otherwise read as no limit.

### What the policy reads

Each reading below is taken about the change at its head on the host. ⛔ **Every one is taken
whatever another answers**, so a change the policy does not admit is asked about with every reason
named:

| reading | admits where | read from |
|---|---|---|
| `tier`, read only where tiers are stated | one tier, the first in the order stated, holds every path the change touches and both of its bounds | the host's list of the change's files, read whole: a list shorter than the host's own count is unread |
| `bundle` | the bundle is the evidence of an item in the change's own repository that the host says the change closes, it and the bundle of every other item the change carries hold at the tree's state now ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#48-the-qa-reading-and-the-evidence-bundle-a-person-is-handed)) with no criterion standing on a reason in place of a run and no finding a QA pass it rests on carries to the merge ask, keeps dormant or keeps answered by a decision given after the first edit, every test result the change owes has passed there ([§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)), and the tree stands at the change's head on the host | the change's closing references, `qa.py`'s reading and `proof.py`'s |
| `critic` | each QA pass a bundle rests on, of every item the change carries, names the critic's agent, and the harness recorded that agent ending as `mjolnir:critic`, at that pass's head, answering in its `qa` use with what the pass records | the record below |
| `end_to_end`, read only where the project has an end-to-end suite | each criterion of the item has its scenarios passed at the change's head on the host, or a written reason for having none, by [the subsection below](#the-end-to-end-reading-and-when-a-reading-does-not-apply) | the scenarios' [record](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened), read through [§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them) |
| `done` | every check [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s list stands before `merged` is `gate_green`, a `performance` check the host answers, or a `type_check` whose every checker a workflow runs ([§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)) and each of them ended in success by the rule below, the change loosens no performance target ([§ 60](67-s60-the-performance-a-project-holds-a-change-to.md#a-change-that-loosens-a-target-says-so-in-the-merge-ask)), `host.checks` is not empty, every workflow it states that a change's own event starts is reported at the head with a job that passed, every check reported there finished and none failed, and each check that is [a step of a shared job](05-s2-code-host.md#several-checks-in-one-job-each-a-named-step) reads green by its own name. A workflow that reads the change's description has to have a newest run that is green and read the description as it stands ([§ 7](10-s7-carrier.md#the-newest-run-of-a-body-reading-gate-holds-the-merge-beside-the-done-checks)) | the host's checks at the head, the runs behind them, and `settle`'s answer where checks share a job |
| `settings` | the change states each setting the policy judges by as its base states it now: `merge`, `contract.scope`, `qa_passes`, `done`, `host.kind`, `host.repo`, `host.checks`, `host.selection`, `type_check`, `e2e_register`, `test_tiers`, `levels.radius` and `product_documents`, those of each code root included, and it touches no file `levels.radius.guarded` names | the project's configuration at the change's head, at its merge base, at the base branch as the clone last fetched it, and in the working tree, which has to state what the head does. A configuration kept in another repository is held to the branch it lands on there |
| `threads` | no review thread on the change is unresolved | the host's review threads, read whole |

**A choice [a role took without asking](03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
does not hold a merge the policy admits.** The `bundle` reading falls back only where the review has
not read a listed choice at this head, where it read one as the person's, or where the person picked
another option at this head. `decide` and `admit` print one line for each listed choice, and the
reply that reports the landing carries those lines, since nobody was asked about the merge. A change
with none prints nothing about them.

⛔ **The host's checks are read whatever `done` states.** The setting admits only what the gate has
read passing at the head, so a `done` list naming no `gate_green`, or none at all, does not make the
gate's verdict unnecessary. ⚠️ A workflow whose own `paths` keep it off a change is still expected:
a run the host did not report is unread, and the policy falls back rather than read its absence as a
pass.

**A workflow, or a step of a shared job, that [§ 2's
`selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)
keeps off the change is not expected.** Its lists and the change's paths say so, and never the
missing run. The record of the merge names it as not expected. One the lists select and the host
did not run still holds the merge, and so does every one of them where no full run covers the
change's base. ⛔ [A check red on the base](05-s2-code-host.md#a-check-red-on-the-base-and-the-merges-it-holds)
holds a merge the policy admitted too.

⛔ **A finished job that a later run of the same event ran again at the same commit is not counted;
the later one is.** The events of a change itself, its own, its review's and a review comment's, are
one event here: each checks out the same code. A job that was skipped replaces nothing, since it
looked at no code, so a red one before it still counts. A run a push started and one a change
started never replace each other, and where the host does not say what started a run, both are
counted.

⛔ **A type check has to have ended in success, and a skipped one has not.** Where `host.checks`
names the job that runs it ([§ 2](05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command))
and the host reports a job of that name, that job is read. Otherwise every job of the workflow is,
and one skipped beside it falls back to the ask: which of them held the check is unknown. Where two
workflows run it, the one a change starts is read.

⛔ **The policy never admits a change that moves how a merge is decided**, the one that turns this
setting on included. Judged by the settings it brings, a change could switch off the reading that
would have held it. What is compared is each setting's value, so a comment moves nothing. A branch
cut before the base changed one of them is not judged by the older value: the base is merged in
first.

⛔ **Nor does it admit a change to a file the project names as guarded**, in `levels.radius.guarded`
([§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)).
Those are the files where a mistake lets something through, so a loosened guard is put to the person
before it holds, or lets through, the changes after it. Both the list the base states and the one in
the working tree are read.

⛔ **A check that did not run is not a pass**, whatever the host calls its job: a stated workflow all
of whose jobs were skipped, a skipped job that `host.checks` states, or a skipped, cancelled or
missing step of a green job, falls back to the ask, and the reason names it. A job whose own stated
`paths` the change does not touch was never owed, and holds nothing.

⛔ **A reading that could not be taken admits nothing**: a host that did not answer, a change that is
not open or is a draft, a host the carrier does not read. Each falls back to the ask, which is
§ The loop's rule for anything the setting does not admit — never a refusal and never a merge.

A `done:` check a person answers, a gate whose verdict is local, or a type check no workflow runs,
one under a baseline included, is not answered by the host, so a project carrying any of them is
asked about every merge, whatever `merge.mode` states: the policy stands in for the person only
where everything it reads is a record somebody other than this route wrote. The policy never writes
a waiver of such a check, which is
[a person's act alone](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does).

### The end-to-end reading, and when a reading does not apply

A project has an end-to-end suite where it carries the register of [§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded) or an `end_to_end` entry
among the tiers of [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all). There, every criterion in the item's ledger is held, whichever tree the
change touches:

- **Each scenario it is tied to passed**, in the latest run
  [§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them) reads for it from the scenarios' record, at the exact
  commit the host reports as the change's head. A run at another commit, a failed one, a missing one
  and a tie that does not hold do not admit. Nor does a run that does not say where it was made, one
  taken over a tree holding uncommitted work, or one that skipped a case: a run keeps one state for
  every scenario in it and does not say which was skipped.
- **Or it is tied to no scenario and carries a written reason for that.** ⛔ A reason written beside
  a scenario excuses nothing about the scenario: it still has to pass. A test of another tier is no
  scenario, and its verdict is the gate's.

⛔ **A reason for having no scenario is not a reason for having no run.** The first is written where
the item's tests are tied to its criteria, and admits by the rule above. The second stands in the
bundle for a criterion no reading established, and `bundle` does not admit it, whichever tier the
project runs: the person is asked, with the criterion and its reason named.

⛔ **A scenario [the change's radius
added](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break)
and the person declined admits nothing**: it did not run, so the policy falls back, and the ask, or
the reply after a merge the person approved in advance, names it. One that failed or has no result
admits nothing either, by `bundle`. A suite with no smoke set stated does not hold the merge back,
and the record names it.

The run is taken as it was recorded, and its place is said and not judged.

⛔ **A reading that does not apply is an answer of its own**, neither an admission nor a fall-back:
`tier` where no tier is stated, and `end_to_end` where the project has no such suite. The carrier
lists each under `not_applied` with why, and the finishing role's reply names it, so nobody reads a
merge as having passed a check nothing ran.

`bundle`, `critic` and `end_to_end` are read per criterion, so they need the criteria ledger of
[§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from). A project keeping none, `contract.scope: none`, is asked about each merge with that named
as the reason, and the other readings are still taken.

### The critic is not the implementing session

The QA critic's findings are written down by the role that dispatched it, which may be the session
that implemented the item, so the file alone cannot say whether a critic wrote it. The harness can:
it reports each subagent's end to the `SubagentStop` hook, with the agent's id and type, and the
carrier records an ending of type `mjolnir:critic` in
[§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)'s record store
under `critics/`. The record carries the head the tree stood at, and the use and
[§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)'s digest of the findings document the critic
ended on — as text, or inside a tool call it handed its answer back through — so the critic's own
answer and the file the role kept of it answer the same digest.

The dispatching role writes the id the harness returned into the findings as `agent`
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)), and the QA pass carries the id and the
same digest ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass)). ⛔ **A pass naming no agent, or naming one no record shows
ending as a critic at the pass's head in its `qa` use with the findings the pass records, is a pass
the session wrote itself**, and the change is asked about. A critic dispatched for the diff or for a
test cannot stand in for the QA critic, and nor can findings the session wrote under a real critic's
id. A pass confirmed past the commit its critic read, on the fix of a dormant finding, is asked
about too: the record names the earlier commit, and no critic read the fix.

⚠️ What this holds is the shape, never authorship, as § 44 states for the ledger: a record written
into the store by hand with the right type, head, use and digest is a consistent record. Where the
harness hands the hook the critic's answer — the transcript's text, a tool call's input, the
payload's last message — is unmeasured, so all three are read. ⛔ Only the transcript's final
answering entry is read — its last assistant line carrying text or a tool call, blank or not — being
the one place that records what the critic ended on. A draft before it is not its answer, nor is the
input of a tool it reads with, and an ending that is no findings document, a blank one included,
yields none rather than reaching back to one. The payload's message is read only where the
transcript holds no answering entry at all. An answer none of them yields leaves the
record with no use and no digest, which admits nothing. And it holds the QA pass alone. The diff
critic's and the test critics' passes are not read here.

### The record the policy writes

Where every reading that applies admits, the carrier writes [§
7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s `merge_now` record through § 7's
own writer: verdict `approved`, at the head the readings were taken at, `answered by` the policy's
name — `policy merge.mode auto_when_proven`, never a person — and the answer naming the tier or that
none was read, the bundle's digest with each criterion held from an earlier commit, the digest of
every other item's bundle, the critics' agents, and each end-to-end run it relied on with its commit
and its place, or that the project has no such suite. Where the project reads a radius, it names the
radius and what that left out. A criterion standing on a written reason for having no scenario is
named by its id. The finishing role then merges without asking, and the guard holds the record as §
7 states. Where any reading does not admit, nothing is written and the finishing role asks, quoting
the reasons the carrier printed.

⚠️ What is compared is the head when the readings were taken and when the guard reads it, as § 7
states for every approval: a push landing between the guard's read and the host's merge is not seen.

### What the policy's carrier holds, and what it never decides

`plugins/mjolnir/scripts/merge_policy.py` is the one carrier. `decide` takes every reading that
applies and says whether they admit the change, and writes nothing. `admit` takes them again and
writes the record where they admit. `critic-ran` is the `SubagentStop` hook, which never stops a
subagent: whatever it cannot read, it records nothing. An ending that names its report kept by
§ 45's hand-back is read off the kept file, and only while that file answers its recorded digest.
`form` prints the format. Whether a tier is a wise one is the project's, stated by stating it.
Whether the readings in the bundle exercise their criteria is the QA critic's. The carrier holds
the readings, the fall-back and the record.
