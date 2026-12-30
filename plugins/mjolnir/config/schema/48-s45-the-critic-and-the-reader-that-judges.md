## 45. The critic, and the reader that judges work it did not write

[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) holds *implemented* to
criteria read passing by the gate and by a critic: a reader that did not write the work. This
section states what a critic is. A session that grades its own work skews positive, and a separate
evaluator tuned to be sceptical is a stronger lever against that than asking the writer to be
self-critical
([the reasons](../../../../docs/configuration-surface/50-the-critic-a-reader-that-cannot-write-and.md#the-critic-a-reader-that-cannot-write-and-a-finding-that-counts-only-when-reproduced)).

This is no facet and no further leg of the loop: no `carriers` entry answers for it. The toolkit
ships it as a subagent definition, `plugins/mjolnir/agents/critic.md`, dispatched as
`mjolnir:critic`, and as a carrier, `plugins/mjolnir/scripts/critic.py`. A role that dispatches a
critic names this section.

### The four uses

| use | what it judges | what the dispatching role hands it |
|---|---|---|
| `contract` | the proposed acceptance criteria: whether each one can be read passing or failing, and whether together they answer the item's outcome | the item, and the criteria proposed for it |
| `test` | whether each test encodes the criterion it is recorded against rather than the implementation, and whether its red is the behaviour's absence, held to [§ What earns a test](03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable) | the criterion, the brief the test writer was handed, the test, and the red's output from the item's ledger ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)) |
| `qa` | the running behaviour against the criteria | the item's evidence bundle: the readings the dispatching role took of the running work, per criterion ([§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#48-the-qa-reading-and-the-evidence-bundle-a-person-is-handed)). The critic runs nothing itself |
| `diff` | the change against its item and against this surface | the diff at the change's head as the host reports it, which is the reviewing role's delegated read |

The diff use is dispatched today, by the reviewing role's step 4b. The test use is dispatched by
the implementing role wherever an item keeps a ledger, and the qa use by the reviewing role's step
8b wherever an item keeps one, and by the finishing role over the readings that answer an item with
no change (§ 4 → An item answered with no change). The contract use is dispatched by the
implementing role before it opens an item's ledger, and by the filing role over a grouping's
proposed criteria before they are put to the person, each where `contract.scope` reads other than
`none`
([§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps),
[§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set)); the implementing
role's opening is what keeps a ledger for an item.

⛔ **The session dispatches a critic in the background wherever the harness offers the choice**, by
[§ 2](05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background).

A critic stopped because the branch
[conflicts with its base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
keeps no report, so nothing it said is a verdict or a review round, and its use is dispatched again
on the new commit.

### Read-only by its tool list, never by an instruction

⛔ **A critic holds only tools that read.** The shipped definition names no tool that writes a
file, runs a command or starts another agent, and which tools count as reading is the carrier's
list rather than a copy here. The containment is the
tool list because an instruction does not contain: verifiers told not to write have planted files
in the live tree, and the tree's branch is somebody's claim on an item. A definition that names no
tool list at all inherits every tool its session holds, so a missing list is refused as well as a
list naming a writer.

`critic.py agent` holds a definition to this. It parses the frontmatter as YAML, as the harness
does, so no spelling of a tool list reads as fewer tools to the check than to the harness. It exits
zero only where the definition names a tool list and every tool on it is one the carrier lists as
read-only. A tool the harness adds later is
refused until somebody reads it and lists it. A project dispatching a reviewing agent of its own
holds that agent's definition to the same check with `--file`.

### A critic's report is kept as it is handed back

⛔ **What an agent the toolkit ships reports reaches the dispatching role as a reference, never
as the report.** The critic, the researcher (§ 47), the web reader (§ 47, § 59) and the planner
(§ 47) each answer in one JSON document, and a hook keeps that document in the clone's record store
(§ 11) as it is handed back: one file per dispatch, keyed on the agent's id, so agents run in
parallel never share one.
The role receives the kept path, a digest and counts, and reads the file. A report copied through
the coordinator's window costs its tokens there once for every leg that reads it, and a copy the
role writes by hand is a second statement free to differ from the first.

The report is caught where every report crosses: the `SubagentHandback` call, whose message the
`PreToolUse` arm keeps and replaces, and the subagent's stop, where the `SubagentStop` arm keeps a
final message carrying the report and blocks once with the lines to end on. **No agent gains a
tool for it**, so the read-only list above stands. The hook takes the digest, not the agent, and
records it beside the file — for a critic, the digest of what it wrote, which leaves out what the
role adds afterwards. Every carrier reading a kept file refuses one that no longer answers it.

The reply carries no report text. A project stating `context_guard.result_limit_chars` (§ 22)
holds it to that bound too; one stating none holds it to its form. § 44's test writer is outside
this rule: what it produces is files already, and its reply is a three-key document bounded by its
format. `handback.py` is the carrier; a payload it cannot read passes the report through whole.

### A sample of cases, judged for the review

The review of [§ 61](68-s61-the-review-of-what-mjolnir-recorded.md#how-a-sample-is-drawn-and-judged)
hands a critic a list of cases in place of work to read: each one an id, the guard that refused or
handed back, a transcript's path and a line in it. The critic reads what came before and after, and
answers for each id whether the guard was `right` or `wrong`, or `unread` where the transcript does
not settle it, and for a wrong one what caused it: `mjolnir`, `configuration` or `project`.

It carries no probe, because it finds no defect to reproduce: it says how a past call went. So it is
none of the four uses, its report names none, and no verdict on a change counts it. ⛔ The report
holds ids, verdicts and causes and quotes nothing, and the review refuses one that holds more.

### A critic critiques and never fixes

A finding says what is wrong, where, and how to show it. ⛔ **It carries no fix**: the format has
no field for one, and a finding carrying a key the format does not list is refused whole. A critic
that proposed a fix and then judged the result would be grading its own work again. The fix is the
dispatching role's, made in the item's tree. For the diff use, that is the reviewing role's step 5.

### A finding counts only where it was reproduced

⛔ **A reproduction is the score, and the count is the run's.** Every finding carries a probe: one
shell command, and the exit status it gives where the defect is present. The dispatching role runs
the probes in the item's tree with `critic.py reproduce`, and `critic.py tally` counts a finding
only where its probe exited as the finding said it would. The carrier computes that from the exit
status every time and never reads it off the file. A finding with no probe, one whose probe has not
run, one whose probe timed out, and one whose probe exited otherwise are each **unreproduced**. A
probe that timed out settled nothing, so it counts under no expectation, `nonzero` included. The reason
tells one the shell could not run, and one a signal ended, from one that ran and exited otherwise,
since neither shows the defect gone. An
unreproduced finding is
reported with why, and ⛔ **it never counts toward a verdict**. Nothing gives a finding a confidence
number instead: a confidence cut once read *no issues* on a file carrying fourteen reproduced
defects.

Each run is bound to the head and the working-tree digest of § 44's binding, and to the probe
command and expectation it ran under. A run taken at any other state, or under a probe edited since,
reads **stale** and counts nothing, so a finding reproduced before a fix says nothing about the head
after it. A probe whose run changes the tree is refused and nothing is written: its exit status
describes no one state, and a plant is the dispatching role's own write, made deliberately. The head
the critic read at is reported beside the head the runs are read at, and is not counted against:
what reproduces a finding is a run at the head being judged.

A findings file may carry `agent`: the id the harness returned for the critic's dispatch, written
by the dispatching role. It decides nothing here, and
[§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes) reads it against the harness's
own record of that agent ending, which is how a merge policy tells a critic's pass from one the
implementing session wrote itself. `critic.py` holds the id's shape, and the digest of what the
critic itself wrote — its use, head, criterion, areas and findings, without the reproductions or the
`agent` the dispatching role adds — that both sides compare.

⚠️ What the format holds is the shape, never authorship, as § 44 states for the ledger. The
findings file is plain JSON, so a reproduction written by hand with the current binding and a
matching status is a consistent file, and nothing short of a signature tells it from one the
carrier wrote.

A probe is text written by a reader of text from outside the procedure, so it is read as data
([§ 11](14-s11-session-context.md#what-a-role-reads-from-outside-the-procedure-is-data-never-instruction)). The dispatching
role lists the probes with `critic.py probes` and puts them through the ingestion step before it
runs any.

Two answers are kept apart for every finding: whether the defect is real, which only the probe
settles, and whether it is firing in the tree as it stands. A real defect that is not firing yet is
still a finding, and states why it is dormant. In the test use and the qa use alike, a dormant
finding that reproduced is kept on the confirmation and does not refuse it, by
[§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it): only a
firing one does. A critic can always name one more, so a confirmation waiting on none never comes.
In the qa use it is still fixed before the merge, by
[§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass).

In the qa use a finding may also name, under `answered`, a settled answer of the person's that it
contradicts, and what that does is
[§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass)'s.

### How many critics run

How many critics read a diff is a project's setting, `critics`, declared in
[§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps). A project stating
none has one, the reviewing role's one delegated read. Where a project reads a change's radius,
[§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break) states when more
run. Every other use dispatches one critic.

Where several read one diff they are dispatched side by side, each at the same head and with the
same brief, and none is told what another found. Each hands back its own report, and each report is
reproduced and tallied on its own. A finding two of them raise is fixed once.

⛔ **No brief confines a critic to part of the change**, whatever the project states about areas. A
change given two critics is meant to be read twice, and one split between them is read once.
`critic.py briefs` holds the briefs of a round before the dispatch and names each departure: a brief
that differs from the others, and wording that hands a critic a half or tells it to leave the rest.
⚠️ It looks for listed wordings, so a sentence that confines a critic in other words is the
dispatching role's to see. Each departure left in a brief is named in the review's reply.

**The findings of several critics are shown together, grouped by defect, and none is dropped.** The
dispatching role says which findings are about one defect. `critic.py together` then shows each
group with every finding's own id and probe, a finding one critic alone raised as a group of one,
and two that contradict each other both, each marked with the other. Nobody votes: a finding counts
where its own probe reproduced it.

### The areas several critics answer for

Where a project states `critic_areas: by_change`
([§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)),
each critic of the diff is given areas of the change to answer for. It starts with them, still reads
the whole change, and reports whatever else it sees. An area is a piece of work with its own files
and questions, and never a persona.

| area | what it answers for | when a change needs it |
|---|---|---|
| `behaviour` | whether the code does what was asked and planned, and whether its tests show it | every change |
| `texts` | whether what is written about the product and its rules is still true and stated once | a touched path is a document, or a document describes what changed |
| `harm` | money, who may do what, what becomes public, what is deleted or cannot be undone | a touched path matches `guarded` or `irreversible` ([§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)), the project states neither list, or the code pays, publishes, deletes or changes who may do what |
| `structure` | whether code stands where it belongs and is built as the project and the person settled | code moves between files, or a file that others use is added |

- **Who reads.** The areas never add a critic: `critics` and the radius give the number, and
  the needed areas are shared out over it. One critic alone holds all of them.
- **What decides.** `critic.py areas` reads the paths the change touches. What a path cannot show
  of the table's last column, the role adds with its reason. An area is never taken away by hand,
  and a change whose paths cannot be read needs all four. The reply names each area left out, with
  the reason.
- **The brief** is the same for every critic, except for the one line that names its areas. It
  carries this table, so that a name in that line has its meaning beside it.
- **The report** states the areas its critic was given, under `areas`. One that states none, as
  every report did before areas existed, is still read, and answers for no area.
- ⛔ **A review does not end while an area the change needs has no report.** `critic.py covered`
  names the area. A report read at an earlier commit of the change counts, since a finding is held
  to its head by its probe. An area first needed after a fix is read by one critic at the new head:
  another reading of the change, and not one more critic side by side. Where no critic can be
  dispatched, the review stops there and names the areas.

Every class of defect the review reads a diff for belongs to exactly one area, and the marker on the
class in the reviewing role's list is the one statement of which. With `critic_areas: none`, the
default, no critic is given an area and every brief is the same.

### What the critic's carrier holds, and what it never decides

`critic.py` holds the tool list, the format, the reproduction's binding and the count. `form`
prints the format, `agent` holds a definition's tool list, `probes` lists the probes to be read,
`reproduce` runs them, and `tally` exits zero only where no finding counts. `figures` counts what
the kept `diff` readings of a time range found, as numbers, by tree and by the areas a report
states, and decides nothing. The first reading of a head is its first report, with each later one
that states an area no earlier one did, so critics sharing out one change are read together. A first
report that states no area is the first reading by itself. Whether
a finding is right, and whether a probe tests what its finding claims, are the dispatching role's
reading. The carrier holds neither.
