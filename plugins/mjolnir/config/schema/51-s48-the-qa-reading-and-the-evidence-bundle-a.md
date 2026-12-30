## 48. The QA reading, and the evidence bundle a person is handed

A ledger's `passing` ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from))
says a confirmed test exited zero. It says nothing about the running work, and a reading of the diff
cannot see behaviour. The QA critic
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#45-the-critic-and-the-reader-that-judges-work-it-did-not-write)'s `qa` use) is the reader
that judges the running work against each criterion, and the critic runs nothing itself. So the
readings it judges are taken by the role that dispatches it and kept per criterion as an **evidence
bundle**: what was run, what it executed, at which head and in which environment, with an artifact
where the criterion is about behaviour. The bundle is what proves to a person that the item's
criteria are met, and a criterion no reading can establish stands in it as uncovered with its reason
([§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s rule: an uncovered criterion is allowed, and one nobody
wrote down is not).

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no key states it and no `carriers`
entry answers for it. Which role takes the readings is that role's own file, and the reviewing role
takes them wherever the item keeps a ledger, since launching a change's test tiers is that leg's.
The end-to-end scenarios are the exception: the reading of a criterion one of them shows is a read
of [the runs made before the change was
opened](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened),
never a second run.

### What a reading is

A reading is one command, run in the item's tree, through the change's test tiers or against the
running work stood up from that tree. Each one is kept with:

| part | what it is |
|---|---|
| `text` | a digest of the criterion's wording in the ledger when the reading was taken |
| `head`, `worktree`, `config` | § 44's binding, read before and after the run |
| `environment` | where it ran: always `local`, the tree, the platform, and the names of the variables the command was handed |
| `command`, `status`, `output` | the command verbatim, its exit status, and its output's tail |
| `report` | every line of its output § 16's grammar matched, verbatim |
| `executed`, `skipped` | the count those lines state in [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s form, and each skip with what it wanted |
| `artifact` | where one is named: a copy, kept in the store by its digest, of a file the run wrote outside the tree |
| `state` | `passing` or `failing`, taken from the run |
| `inputs` | what the run read, as § 44 keeps it |
| `run_by` | `ledger`, where the ledger's evidence is this same run, whichever of the two ran it; absent otherwise |

⛔ **A reading passes only where it exited zero, executed one case or more, and every skip says what
it wanted.** § 16's executed count is the only evidence a run ran, so a command printing no
`executed` line reads `failing`, and a bundle edited to read `passing` with no executed count is
refused when it is read. The count is read off the lines of the output that § 16's grammar matches,
so a runner's own output beside them is not refused, and those lines are kept: a bundle whose count
is not what its own lines say is refused when it is read. A command driving the running work prints
the count itself, one case per behaviour it exercised. A count stated twice settles nothing and
reads as none. ⚠️ What that holds is the shape, never authorship, as § 44 states for the ledger: an
edit that rewrites the lines and the count together is a consistent bundle.

⛔ **A criterion reads its latest reading, at the state of the tree that reading was taken at, or at
a later commit that changed none of its inputs**, by
[§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#evidence-held-at-a-later-commit-and-what-its-inputs-are).
Any other earlier reading is **refused**: it is reported as stale with what changed, and it never
reads `passing`. A criterion reworded in the ledger since its reading reads
stale for the same reason. Evidence over a tree that changed while the command ran is refused and
nothing is kept, which is § 44's rule. So is an artifact written inside the tree, since writing it
moved the tree, and an artifact the run did not write: a file holding the same bytes before the run
as after it is evidence about an earlier state, however recently it was left. An artifact gone or
changed in the store unseats the reading that kept it.

⛔ **A criterion stands as uncovered only with a written reason**, both when it is recorded and when
a bundle edited by hand is read. A criterion the ledger already stands as uncovered carries the
ledger's reason here, and a bundle naming a criterion the ledger does not hold is refused.

### One run for the ledger and the reading

⛔ **One run of a criterion's test serves both records.** `take` with the command of the criterion's
confirmed test or check, at the state the ledger's passing evidence was taken at, runs nothing: the
reading is read off that run and says so. Where the ledger holds no such run, `take` runs the
command and a passing run is written to the ledger as its evidence too, both or neither. What the
role states on such a reading holds for both records. ⛔ A reading that is the ledger's run is stale
once the ledger holds no passing evidence of that command. A failing run is never read off, and
neither is one for a reading that names an artifact, or a file with `--input` that the run is not
shown to have read as it is now.

`ledger.py record` runs a command in the environment a reading runs in, and keeps that run where it
shows a pass: it exited zero, executed a case and skipped none. Where it does not, and a variable
was withheld, the command is run once in the role's own environment, and that run is the evidence
unless both passed the same cases. ⛔ What the first run showed is kept beside it as `withheld`, and
`ledger.py read` names it, since a red that a second run does not repeat may be chance and not the
environment. The next record of that command goes to the role's own environment at once.

### Nothing is driven against a live environment

⛔ **A reading's environment is the item's own tree and nothing else.** No reading names another
environment, and a bundle carrying one is refused when it is read. Three things the carrier reads
from the configuration hold it:

| what | what the carrier does |
|---|---|
| the variables the command is handed | only [§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#what-the-shell-inherits-is-a-list-of-names)'s `environment.inherits`, and `[]` hands none, less every name § 14's report reads as credential-shaped: a reading runs in the item's tree and needs no credential, so one that would reach a live environment is not in its shell even where the role's own shell holds it |
| a deploy target's own `command` | a reading that runs it is refused, matched on the command's text up to its first placeholder with whitespace folded, so a value filled into the placeholder does not get past it |
| a command [§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine)'s `live_guard.session_tools` says opens a session | refused unless the machine it names is one `live_guard.local_names` states |

⚠️ An address written into a command some other way is not read, and nor is a deploy command that
opens with a placeholder, which has no literal to match. What keeps a live environment out of reach
there is the withheld credential, and a live endpoint that needs none, or a credential whose name
does not read as one, is reachable by a command that names it. Accepting a deployed item against
its criteria is [§ 41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)'s, and no
reading here stands in for it.

### The QA critic's pass

The bundle is handed to the critic in its `qa` use as the readings it judges, with the criteria
from the ledger and the person's settled answers. Its findings are reproduced and counted as § 45
states, and `qa.py confirm` records a pass only where it is the `qa` use, read at the head the tree
stands at, with every probe run at the tree's state now and none of them counted firing, over a
bundle holding at least one reading or reason. Where the findings name the critic's `agent`
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)), the pass carries it and that digest of
what the critic wrote. The pass is bound to § 44's binding and names each criterion it judged with a
digest of that reading or reason. A reading taken or a criterion uncovered after it is one the
critic never saw, so the pass does not cover it, except after the fix of a dormant finding it kept,
below.

A critic stopped because the branch [conflicts with its
base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
confirmed nothing, and `confirm` is given no findings of it.

⛔ **A pass holds while every reading it judged holds.** At a later commit it covers each criterion
whose reading holds there, with no critic dispatched. Where some went stale, the bundle is not
confirmed, `qa.py read` lists those criteria as `owed`, and the next pass judges them alone once
their readings are taken again. `confirm` keeps the earlier pass beside it for the criteria it still
covers, with its own agent, commit and findings, and each finding it kept is still named to the
person. A written reason holds at a later commit only while a reading the same pass judged holds,
and one the ledger stands uncovered after the pass is owed the next one. A pass recorded again over
the same findings judges no more than it did. The critic is handed each reading's inputs, and judges
whether a command stated self-contained is.

⛔ **A dormant finding that reproduced does not refuse the pass, and it is fixed in this change
before the merge all the same**, by [*Nothing is deferred*](03-the-loop.md#nothing-is-deferred). It
is kept on the pass and does not count toward the cap, since a critic can always name one more and
a pass waiting on none never comes. The merge ask is not put while one is kept, until it is fixed or
the person decided to leave it. ⛔ No role offers leaving it as an option: that decision is the
person's, given unasked, and a fix that needs one is a stop that puts that finding to them.

**The fix owes no new critic pass.** It goes in a commit of its own, each reading that went stale is
taken again, `critic.py reproduce` runs over the same findings file, and `qa.py confirm` over it
again keeps the finding as fixed. ⛔ The pass is confirmed past the commit its critic read only where
all of these hold, and `confirm` refuses naming the one that does not, which is when a new pass is
owed:

- the findings are the document the pass was confirmed on, no probe edited, and no pass was refused
  since, unless one confirmed after that refusal stands beside it;
- the tree carried nothing uncommitted, there and here;
- every criterion the pass judged still holds here, or was read again by the same command, with the
  same state, an executed count no lower, and an artifact where there was one. One that another pass
  judged since is that pass's;
- no finding reproduces here that the pass did not keep;
- no firing finding the person carried is shown gone here, since its fix is one a critic reads;
- at least one dormant finding it kept no longer reproduces, or a reading it judged still holds and
  none was taken again.

A probe that timed out, that the shell could not run or that a signal ended shows nothing fixed, and
its finding stays as it was kept. So does a probe that reads a kept artifact, which no fix changes,
so the probe of a dormant finding reads the work itself.

⚠️ Whether the commit holds only the fix is the role's to keep true. So the pass keeps the commit
the critic read and the paths changed since, and the `Evidence` section and the merge ask name both
beside each finding fixed. ⛔ Another critic's pass at the same state is not confirmed in place of
one that keeps a dormant finding neither fixed nor left, nor in place of one that still
holds here, unless a pass was refused since. Where several passes stand beside each other, each is
confirmed again over its own findings file and covers only what it judged, and `settle` names the
pass with `--pass` where two keep a finding of one id. ⚠️ `ask` reads the passes that hold now and no
other: a dormant finding of a pass that refused, or of one a new pass at a later state replaced, is
fixed all the same, and that is the role's to keep true.

A finding that names a settled answer it contradicts does not refuse the pass either. It is kept as
answered, with that answer's record, and it is not acted on. Each finding kept is named in the
`Evidence` section and in the merge ask, so the person reads it there. This is not § 44's rule for
the test use, whose dormant finding is about a mutation the code does not have, and not a defect in
the work.

**The settled answers are the person's answers given before the first edit**, § 43's record among
them, **and the decisions they give after it against a finding a refused pass counted or a dormant
one the confirmed pass keeps**. Each is
kept with `qa.py settle`, naming where it was given and who gave it, and `qa.py read` prints them,
so the brief that hands a QA critic the bundle hands it them too. ⛔ `settle` refuses an answer the
route gave itself, by § 43's reading. Without `--finding` it refuses any answer once the bundle
holds a reading, since one kept after the critic read the work could be written to meet a finding.
⚠️ That such an answer was given before the first edit is the role's to keep true.

**A decision given against a finding is kept with `settle --finding`**, bound to that finding and to
the last refused pass at the tree's head, the pass the person was shown. What holds it is that
binding, as it holds a `carry` below, and not when it was given: `settle` refuses it where that pass
did not count the finding. `confirm` over that same pass, while it is still the last refused, keeps
the finding as answered with no further pass, and is the one pass judged past the cap. A decision to
leave a dormant finding is bound to the one pass that keeps it, confirmed at the tree's head or
still holding there, with none refused since, and `confirm` over that pass keeps the finding as
answered there and at the commits the pass is confirmed at later. No other pass is cleared by the
binding. A critic that names the answer as one a finding contradicts is read as for any settled
answer, on any pass. ⚠️ The answer comes after the route has read the finding it clears, so a merge
policy admits no change whose pass keeps one. Without it, a person's ruling that a component's
stated design prevails over a criterion's wording could be recorded only by further passes and a
carry.

⛔ **A probe reproduces a finding against the running work or an artifact a reading kept**, never
against the text of the command a reading ran or of the bundle. A probe that searches the reading's
own script still reproduces after the reading is fixed in substance, so what it counts is the text
and not the defect.

⛔ **The QA critic's passes that refuse on one head are bounded by `qa_passes`** (§ 46).
Each pass refused on a firing finding is recorded in the bundle against the head, by a digest of
what the critic wrote, so the same pass handed over again is not counted twice. Once that many
have refused at one head, `confirm` refuses the next before judging it, and the reviewing role
stops and asks the person, naming the open findings, whether to keep going or to carry them to the
merge ask. The answer is recorded with `qa.py at-cap`, which refuses one the route gave itself, by
§ 43's reading. `keep` allows as many passes again. `carry` lets the pass the person was shown,
and only that one, confirm with its firing findings kept as carried, under the person's name, and a
merge policy admits no change whose pass carries one. The stop is a bound, like a spent return
budget, and not a design question
([§ The loop](03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it)).
A fix moves the head, and a pass at the new head starts its own count. ⛔ A fix made for a firing
QA finding is one of § 2's fix cycles on the pass, so a loop that fixes at every head is bounded
there, and a loop that only reads again is bounded here.

⛔ **The bundle holds only where every criterion of the ledger reads `passing` at the tree's state
now or `uncovered` with a reason, each covered by a QA critic's pass that holds there.** A criterion
with no reading is open.

### Where the bundle is kept

Beside the item's ledger, in § 11's record store under `qa/` and the same repository name, so every
tree of one clone reads one bundle, and neither the teardown that removes a tree nor a reboot
removes it. Artifacts are
copied into a directory beside it. The bundle is never committed, for § 44's reason: a bundle
committed into the tree it describes would move the head it is bound to.

### The section the change's body carries, and the merge ask it holds

The bundle is outside every tree, so the person deciding the merge reads it in the change's body.
Every body carries an `Evidence` section, rendered for each change. It opens on the commit and
whether every test result the change owes passed there ([§
7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)), and then shows each line
of the item's test plan with its test and the run that held it: the result, the count executed, the
commit and where it ran. The unit suites follow in the same columns. A line the plan leaves to a
person shows the person, and one with a reason shows it. Where no plan is kept, the section says
why. Where the item ties its criteria to tests, the section shows those too, and the merge ask holds
them, by [§
55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them).
Like the open-items section, its heading is procedure's and no key states it. ⛔ **The section is
rendered from the kept records, the ledger and the bundle, and never written by hand.** Where the
item keeps a ledger, it has one row per criterion of the ledger, in its order, with the ledger's
wording, the reading at the tree's state now, the command, the executed count and the artifact, or
the reason a criterion stands uncovered. Its first line names the head it was read at, whether the
QA critic's pass is confirmed there and past which commit the critic read, whether the bundle holds,
and each criterion whose evidence is held from an earlier commit, with that commit. The merge ask
quotes that line. A list below it names each finding that pass, and each earlier one beside it,
kept: dormant, answered, carried by the person, or fixed since, with the paths changed since the
critic read. ⛔ No result is shown with two values: a reading of a test the test records hold too
shows the result and the count those records keep, and one they contradict is stale. The list of
criteria is the ledger's, so the section is no second statement of them.

**A second section, `Choices taken without asking`, is rendered beside it by the same command.** It
lists each choice [a role took without asking](03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
on the items the change carries: the option taken and why, every other option with its cost, the
four answers, and what undoing it takes. One the review read as the person's opens on that. A change
with none says so. It is compared with its render exactly as the `Evidence` section is.

⛔ **The finishing role's merge ask is not put where the bundle predates the change's head.** Nor is
it put over a dormant finding still to be fixed. The cases are below, the last three with or without
a ledger, and § 55 adds two where the item ties its criteria to tests (a tie that does not hold, and
a named test's latest run taken at another state):

- a criterion's latest reading that is stale at the tree's state now;
- a criterion no QA critic's pass covers at the tree's state now: none recorded, one whose reading
  went stale, and one followed by a reading it never saw;
- a dormant finding any such pass keeps, neither fixed nor left by the person;
- a tree standing anywhere but the head the host reports for the change, or carrying anything
  beyond that head;
- a test result the change owes that has not passed at that head, by
  [§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened);
- a body one of whose two sections is not what the kept records render now.

The last case is how the section and the ledger cannot disagree. The section runs from its heading
to the next heading at its own level or above, so text under a subheading inside it is part of the
section. It is compared line by line with the render, with line endings, trailing whitespace and
the blank lines around it folded, and nothing else. A hand edit, text added under a subheading, and
a section left over from an earlier head all differ from the render, and each withdraws the ask
until the section is rendered again. Rendering replaces the whole section, subheadings included.
Rendering again does not cure a stale bundle: the render shows the readings as stale, and they are
taken again at the head. An open, failing or uncovered criterion withdraws nothing by itself. It is
shown in the section, and the person reads it there; a test result it rests on that the change owes
is held by the case above.

⛔ **Nor is it put while a listed choice stands unread or unnamed.** The ask is withdrawn where the
text of the question, given with `--facts`, leaves out a listed choice, where the review has not
read one at the change's head, and where the person picked another option and the head has not moved
since. A choice the review read as the person's withdraws nothing: the ask puts it as a decision.

⛔ **Nor is it put while a check the merge waits on is unanswered at the change's head.** A done
check a person answers standing before `merged`, and a configured try-it target's run, hold the ask
as they hold the merge, by
[§ 7](10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does): the ask
names the change by its address, the change's comments and head are read on the host through the
guard's own reading, and every check that does not pass withdraws the ask with the command that
answers it. An unanswered `human_verification` is the exception that section states: it withdraws
nothing, and the ask is put as the merge offer. A head on the host that is not the one the ask was
prepared at withdraws it too. So does the newest run of a gate that reads the change's body, where
it has not concluded green or started before the body's last edit, by
[§ 7](10-s7-carrier.md#the-newest-run-of-a-body-reading-gate-holds-the-merge-beside-the-done-checks):
an earlier green run at the same head answers about a body that is gone. A missing or outdated
reading of the documents that describe the product withdraws it too, by
[§ 62](69-s62-the-documents-that-describe-what-a-project-does.md#what-is-refused-while-an-answer-is-missing).

⚠️ The comparison is made by the finishing role before it asks, not by a host gate. A gate runs
with what a checkout holds, and the bundle is outside every checkout. The done checks, the runs
of a gate that reads the body and the body's last edit are the readings here that reach the host,
since each is recorded on the change or its runs and nowhere else.

### What the QA carrier holds, and what it never decides

`plugins/mjolnir/scripts/qa.py` is the one carrier. `take` runs one reading and keeps it, refusing a
command that would reach a live environment. `uncover` refuses a blank reason. `settle` keeps one of
the person's answers, before the first edit, or against a counted finding or a dormant one the
confirmed pass keeps. `confirm` records the QA
critic's pass, at a later commit too where only a dormant finding was fixed, or the refused pass it
counts against the cap, and `at-cap` records the person's
answer at the cap. `read` reports every criterion's evidence
at the tree's state now and exits zero only where the bundle holds. `render` prints the body's two
sections, or writes each into a body file in place of the one there, before the open-items section
where there is none. `ask` reads a body, the text of the question, `--facts`, the change's head and
its address, `--change`, and exits zero only where the merge ask may be put, printing under
`disclosed` each finding the pass kept, under `choices` one line for each choice a role took without
asking, and under `offer` whether it is put as the merge offer.
The address is required, and a host that does not answer for the change exits 2: an unread done
check is no pass. `path` says where the bundle is kept and `form` prints the format. Whether a
reading exercises the behaviour its criterion names, whether a criterion is about behaviour and so
owes an artifact, and whether one truly has no reading are the QA critic's and the person's to
judge. The carrier holds the shape, the binding, the count a
pass cannot stand without, and the environment.
