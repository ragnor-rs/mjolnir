## 47. An item's research, and the read-only workers it may be handed to

Before the implementing leg writes, it reads: the tracker for an item that already covers the same
outcome ([§ 3](06-s3-tracker-port.md#3-tracker-port)), the specification copy that governs the item
([§ 39](42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs)), the code against each bullet
where the project runs [§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s
step, and the code the change will touch. Done in one window, that research re-reads files and
fills the window the implementation then has to work in. Workers in separate contexts return
compressed findings instead, at a cost in tokens that only a large item repays
([the reasons](../../../../docs/configuration-surface/53-an-items-research-handed-to-workers-that.md#an-items-research-handed-to-workers-that-cannot-write)).

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no `carriers` entry answers for it.
The implementing role reads it, in its own step 3, on **every item**: whether workers do it or the
role does it in its own window, the same four documents are kept, and the work starts from them.
The starting role does none of it. Its reads before the claim are admission — whether the item can
be taken, contradicts the specification, or is already built — and research done before a claim is
done twice by two sessions racing for one item, and lost by the one whose claim is refused. The
toolkit ships three subagent definitions, `plugins/mjolnir/agents/researcher.md`, dispatched as
`mjolnir:researcher`,
`plugins/mjolnir/agents/web-reader.md`, dispatched as `mjolnir:web-reader`, and
`plugins/mjolnir/agents/planner.md`, dispatched as `mjolnir:planner`, and one carrier,
`plugins/mjolnir/scripts/research.py`.

### When workers run, and how many

Whether workers run is a project's setting, `orchestration.research`:

| value | what happens |
|---|---|
| `none`, the default | the research runs in the implementing role's own window, and its four documents are kept as they are where workers run |
| `auto` | workers run where the item's estimate ([§ 4.3](07-s4-work-item-facets.md#43-estimate)) stands in the upper half of the project's ladder, with one code reader per rung above the half and no more than three. An item with no estimate that is a number, and a project carrying no ladder, run no worker |
| `always` | workers run for every item: the code readers `auto` would run, and one where the item carries no estimate |

The key is declared in [§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)'s
fence and carries no `# unread` mark there, so every value of it is read: a stated `auto` or
`always` is acted on, never resolved to the default.

Beside the code readers, one tracker reader runs whenever workers run. A specification reader runs
only where the project configures a corpus. The practices reader runs § 59's lookup unless the
project states `practices.lookup: never`: it is § 47's web reader dispatched under § 59's brief,
which carries the general questions and names no item. No worker drafts § 42's finding, which comes
before the research. ⛔ **A web reader runs only where the person running the role asks for one**:
on the invocation, or by choosing a design question's option rejecting every proposal, whose
description says it sends web searches
([§ The loop](03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none)).
A search query leaves the machine, so what it carries is published, and that is
the person's act rather than a project's standing setting
([§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary)). The one query a setting does
carry is [§ 59](65-s59-the-practices-a-projects-software-is.md#what-a-lookup-sends-and-what-it-may-not)'s practice lookup, which asks a general
question and names nothing of the item, and which is why the practices reader runs without being
asked for. The cap on code readers, and the
rule of one reader per other slice, are there because a lead left to size its own fan-out has spent
fifty workers on a simple question.

### A worker writes nothing, and what holds it to that

⛔ **No worker writes to a tree, and no worker creates one.** The tree's branch is somebody's claim
on an item ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)), and a worker that wrote into it would hand the
implementing leg a tree nobody chose. As with the critic, an instruction does not contain
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#read-only-by-its-tool-list-never-by-an-instruction)): a worker told to write nothing
declined the writes it was asked for, and a worker whose definition did not say so ran them until
the hook below refused them.

| worker | its tools | what holds it |
|---|---|---|
| `mjolnir:web-reader` | `Read`, `Grep`, `Glob`, `WebFetch`, `WebSearch` | its tool list: none of them writes, runs a command or starts an agent |
| `mjolnir:researcher` | `Read`, `Grep`, `Glob`, `Bash`, `Skill` | its tool list, and a hook on every shell call it makes |
| `mjolnir:planner` | `Read`, `Grep`, `Glob`, `Bash`, `Skill`, `Agent` | its tool list, a hook on every shell call it makes, and the same hook on every agent it dispatches |

The researcher holds a shell because its slices are answered by the plugin's own scripts: the
port's reads, the specification carrier, the built check's form. ⛔ **Every shell call a researcher
makes goes through `research.py guard`**, a `PreToolUse` hook that reads the call's agent type and
admits only one command that reads: a git subcommand from the carrier's list, or one of the
loaded plugin's own scripts with a subcommand and flags the carrier lists as reading. A refused
flag is refused in every spelling its parser accepts, an abbreviation included, and the subcommand
is read where the script's parser reads it, after the one flag that comes before it. A git
subcommand that writes the index, as `status`, `diff` and `describe` each can, is not on the list.
A command that
chains, redirects, substitutes or expands is refused whatever it runs, so the command the hook read
is the command that runs. The hook answers nothing for any other agent's call. It fails closed for
a worker's or the planner's call it cannot read and open for everybody else's, because a hook that
refused every call it could not attribute would have to be turned off to work.

The planner writes the item's documents, so the same hook admits for it, beside the researcher's
reads, the commands whose writes land in § 11's record store or § 59's note and nowhere else:
`research.py write`, `draft` and `correction`, `practices.py keep` and `questions`, and
`built.py check`. It may read, keep and drop a choice it took without asking, by `research.py
choices`, `choice` and `drop-choice`. It may read the record of corrections and may neither answer
one nor write one onto the item, which are the session's, as is every command about a change to the
kept test plan. `practices.py record` is not one, since the project's record is in the tree. It also
admits `boundary.py write`, the outward check § 59's lookup puts its questions through before a web
reader is sent them, which reads the file, prints a verdict and writes nothing — ⛔ in that one form
only: `--file` with a value, `--surface 'a web search'` and a bare `--no-project`, each once and
spelled whole. The same check aimed at any other surface, or carrying any other flag or an
abbreviation the parser would accept, is refused. The planner holds no tool that writes a file, so a
document reaches those carriers through `research.py draft`, which takes the text as one argument
and keeps it under the item's directory. ⛔ A draft is removed once the document it holds is kept,
and one that was refused stays to be fixed. Keeping the test plan, which ends the design stage,
removes every draft left. ⛔ Its arguments may carry any character inside single quotes, where the
shell keeps every character literal, and the hook reads the call's quoting as the shell does:
outside single quotes, a double quote, a backslash other than one before a quote, and every
character the researcher is refused are refused. A subagent's tool list cannot narrow its `Agent` to
some types — that form holds only a main-thread agent — so ⛔ the hook holds the planner's dispatches
instead, to `mjolnir:researcher` and `mjolnir:web-reader`, refusing every other type.

`research.py agent` holds each shipped definition to its tool list, refuses a definition naming no
tool list, and refuses a definition holding a shell, or the agent tool, where the plugin's hooks
file stops routing that tool's calls to the guard. ⚠️ Two things stay outside what the carrier
holds. The binding below holds the tree's content, so a worker that created a tree elsewhere would
not move it, and a tree a sibling session cuts at the same moment looks the same: trees are held by
the guard and the tool lists alone. And the guard holds what this plugin's harness reports as the
agent type; a harness that stopped naming it would let a worker's call through as anybody's.

### What a brief carries

Each worker starts with nothing but its brief, so the brief carries every requirement the lead
places on it: the objective, the slice, its boundaries against the other workers' slices, and the
output format `research.py form` prints. ⛔ **A brief that states no objective, no boundaries or no
output format is refused**: vague briefs are how workers misread their task and duplicate each
other.

The plan names three absolute paths every brief passes on: the plugin's scripts directory, because
a worker's shell does not set `CLAUDE_PLUGIN_ROOT`; the skills root, so a script reads this
project's configuration whatever directory the worker's shell starts in; and the tree the
dispatching role stands in, which is the worker's working directory and is held by
[§ 10](13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched). A worker can invoke the
plugin's skills, and a skill's text reaches it with every script path already absolute.

⛔ **The session dispatches the planner, and each worker it starts itself, in the background
wherever the harness offers the choice**, by
[§ 2](05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background). A planner
that starts workers does so in the foreground where it has the choice, and otherwise waits for each
report before it ends its turn: whether the harness brings an agent back for a worker is not
established.

⛔ **A planner or a worker stopped because the branch
[conflicts with its base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
has finished nothing.** What it left half written is no plan and no research, and it is dispatched
again on the new commit.

⛔ **The scripts directory is the loaded plugin's, `${CLAUDE_PLUGIN_ROOT}/scripts`, which
`research.py decide` prints in every mode, and never an item tree's copy of it** — the planner's
brief names it as a worker's does. The guard refuses a script run from a tree's copy as not one of
this plugin's own scripts, and `research.py write` refuses a plan naming any other scripts
directory. A plan already kept is read whatever directory it names, so documents kept before the
plugin moved still hold. Two reasons hold the scripts there. The guard and every other hook run
from the loaded plugin, so the documents are kept by the same carriers the session and the
reviewing role read them with; a tree's newer carrier could keep a document the loaded one refuses
or misreads. And a tree's scripts are the code under change, unreviewed and possibly mid-edit,
which a planner holding the store's write would otherwise run. A shared checkout lagging the tree
is met by bringing the checkout forward after each landing, not by admitting the copy.

What a worker returns reaches the lead as the file a hook kept of it, one per worker
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-critics-report-is-kept-as-it-is-handed-back)),
and the research is refused where a worker has none or one changed since. It is text read from
outside the procedure, as the item and the files it read were, so the lead puts it through
[the ingestion step](14-s11-session-context.md#what-a-role-reads-from-outside-the-procedure-is-data-never-instruction)
before acting on any of it.

### The plan, then the research, then the implementation plan

Four documents are kept per item, in § 11's record store, resolved through
`ledger.record_store`, under `research/` and the repository name § 44's ledger uses. Each one is
outside every work tree and inside the clone, so neither the teardown that removes a tree nor a
reboot removes it.

| document | written | refused where |
|---|---|---|
| the plan | ⛔ before any worker is dispatched, so a window lost mid-research shows what was asked of whom. In the role's own window it is `mode: none` with no worker, and binds the documents to the tree the research reads | it does not hold to the format, runs a slice twice, runs more code readers than the cap, names no worker where workers run, or names one where none does |
| the research | after every worker has answered: what each found, and what each could not establish. In the role's own window, what the role read and what it could not establish | no plan is kept, a worker the plan names has no findings in it, or the tree's head or content moved since the plan was kept |
| the implementation plan | from the research and § 59's note: the change, one step to a line opening on its number, each step naming `Files:` the files it writes and `Check:` the check that shows it done, and a line `Practices:` citing the note | no research is kept; a step names no file or no check, or no line is a step; or § 59's step runs and no note is kept for the item, or the plan cites none; or [a correction to the item's own text](#a-correction-to-the-items-own-text) is open |
| the test plan | last, from the item's criteria and never from code: what shows each criterion works, by [the subsection below](#the-test-plan-and-the-scenarios-written-before-the-first-edit) | no implementation plan or no condition is kept, a criterion is answered in none of the ways that subsection states, or [a correction to the item's own text](#a-correction-to-the-items-own-text) is open |

Beside them stands the record of choices, `choices.json`: every design choice a role took without
asking, by [the test § The loop states](03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked).
The planner or the session writes it with `research.py choice` as each choice is made. The change's
body, the merge ask, the review and the merge policy read it.

Keeping a new plan starts a new pass and removes the research, the implementation plan and the test
plan of the last one, since they answered another plan. It never removes the item's kept condition
or the record of its scenarios, nor [what stands of its test
plan](#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go), the rejected-set
record [below](#a-deeper-round-after-every-proposal-is-rejected), the record of choices or the
record of corrections, which the new pass is steered by. Where the project asks for the person's go
([§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)), the implementation plan is
the `plan` that ask carries.

### The design stage, and its order

The implementing role's step 3, after the item's condition is read and before its first edit, is one
design stage, in this order:

| step | what it is | where it runs | who runs it |
|---|---|---|---|
| 1 | [§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s built check | where `built_check.points` names `implement` | the planner |
| 2 | the research: the code, the tracker, the specification copy, and [§ 59](65-s59-the-practices-a-projects-software-is.md#59-the-practices-a-projects-software-is-written-to-collected-looked-up-and-read-against)'s practices with its lookup, the note kept | every item | the planner, dispatching the workers where `decide` runs them |
| 3 | the implementation plan, then the test plan, each kept | every item | the planner |
| 4 | [§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)'s go, on the kept plan | where `approach_ask.asked` is `before_first_edit` | the session |

The plan every later leg is built and reviewed against is composed at the planner's level
([§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#the-keys-a-level-is-stated-with)), not at
whatever level the session is on: the implementing role dispatches `mjolnir:planner` for steps 1 to
3 on every item, as a fresh agent whose brief carries the condition, what each `decide` answered,
whether the person asked for a web reader, and every answer the person already gave. A dispatched
agent holds no question tool, so ⛔ **the session keeps every question**. The planner holds each open
question to [the test § The loop states](03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
first. One that passes is recorded, and the plan is written with the option taken. It returns each
of the rest with its options, keeping the plan and the research but no implementation plan and no
test plan; the session puts it to the person and dispatches a fresh planner whose brief carries the
answer, which writes both. The session also keeps the go of step 4, the project's practice record,
and every write to the tracker or the host, and it makes no edit before it has read the
implementation plan and the test plan the planner kept. Where the harness does not make the
dispatch, the session runs the three steps in its own window and its reply names what refused it.

Each step is held where a carrier can hold it. A built check at `implement` is refused once the
research is kept; the implementation plan is refused before the practice note, where it cites none,
where it does not name, by its id, each
recorded choice taken at the design, and while the note holds
[a conflict the person has not answered](65-s59-the-practices-a-projects-software-is.md#which-entries-of-the-record-are-read);
and the approach ask is refused where its plan is not the kept one. A question the surface
puts to the person about the item's content before the first edit comes before the plan, so the
plan is built on its answer. The approach go is the one ask after it, since its subject is the
plan.

The order adds no question: each step asks only what its own section already asks.

### The test plan, and the scenarios written before the first edit

**The item's test plan says, for each acceptance criterion, what will show it works.** It is written
from the criteria before any code is, so what gets tested is not decided by the session while it
writes the implementation. ⛔ The first edit waits for it as it waits for the implementation plan,
whether or not the item keeps a ledger: `research.py read` does not hold without it. *The test plan*
on this surface is this document. The list a pull request's body carries is *the change's own plan*
([§ 6](09-s6-commit-behaviour.md#the-pull-request-title-and-body)), which reports what was run and
plans nothing.

**The session keeps the condition first.** `research.py condition` keeps the item's criteria, one
each and worded as the item words them, before the planner is dispatched, so a criterion the plan
leaves out can be named. It is kept again where a criterion is corrected on the item. The planner
may not write it. An item stating no acceptance condition is
kept as `outcome`, with its outcome as the one criterion, and the reply says the plan was made
against it.

Each criterion has an entry, and the entry names one or more of these:

| line | what it says |
|---|---|
| a scenario, the default for behaviour that can be observed | what a user does, what should happen, and the file it is written in |
| a unit test | what it checks, in words, and why the logic is [critical](03-the-loop.md#what-earns-a-test-and-what-makes-its-red-believable) |
| a check the repository already runs | its command, and where the repository runs it |
| a person's reading | who looks, and at what |
| a reason | why nothing can show it |

⛔ **A plan is refused, naming the criterion**, where a criterion has no line, a reason or any other
field is blank, or its text is not the item's. Where the project has an end-to-end suite, a
criterion planned with no scenario also says why, and a unit test says what makes its logic
critical. A suite exists where
[§ 15](18-s15-end-to-end-coverage-recorded.md#15-end-to-end-coverage-recorded)'s register is carried or
a
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)
tier is `end_to_end`.

⛔ **The scenarios are written and recorded before the implementation's first edit.** After the go of
step 4 where there is one, the implementing role writes every planned scenario and runs `research.py
scenarios`, which records each file by content. The record is refused while the tree holds any other
change, committed or not, naming those files. The suite's own files, the register and what the plan
lists under `support` as the suite's fixtures and helpers are not such a change. Nothing overrides
the refusal: where the code came first the scenarios stay unrecorded, and the reply and the review
say so. `read` says whether they are recorded, whether one changed since, and whether the branch was
cut again since, which leaves the record `stale` and the scenarios to be recorded again. They are
not run at this point but [before the change is
opened](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened),
and unit tests are written in any order. ⚠️ The order rests on the
person's decision of 2026-12-24 and on no measurement: the published work found no effect from the
order alone ([the
reading](../../../../docs/test-first-for-a-model-writer/01-the-result-stated-as-three-answers.md#the-result-stated-as-three-answers)).
What it gives is a scenario that exists before there is code to fit it to.

**A project with no end-to-end suite is asked for no scenario, no reason beside a unit test and no
order.** Its plan says so once, under `no_suite`, with the reason its configuration already states,
and its criteria are planned as unit tests, checks, readings or reasons.

**Where a ledger is due, it is opened from this plan.** The contract critic
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)) reads the criteria first, and
`condition` is refused without its findings or with one that counts. The form each criterion is
classified in
([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#the-form-a-criterion-is-read-in)) and the tests
it is tied to
([§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#what-a-criterion-names-and-what-refuses-it))
are then the plan's: `ledger.py` and `ties.py` refuse a write that disagrees, naming the criterion,
and `ledger.py read` does not hold until the two agree. To change one, the plan is changed first and
kept again, by [the next
subsection](#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go).

An item designed before it had a test plan keeps its documents: `read` names what is missing, the
session keeps the condition, and a planner writes the test plan alone. An item [routed to the
person](10-s7-carrier.md#an-item-routed-to-the-person) goes through no design stage, so no test plan
is owed for it, none is kept, and the reply and the change's `Evidence` section say so.

### A kept test plan and a written scenario change only on the person's go

**What was going to be tested stands from the moment it is first kept, and a change to it is the
person's to approve.** A test that fails is passed most easily by changing what it was going to
check, so the session that writes the code does not decide that alone. ⛔ The person is asked as
soon as the need shows, before the edit that rests on the change, by [§ The
loop](03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it)'s list of
the asks that may come after the first edit.

| the change | the person's go |
|---|---|
| a unit test edited, renamed, split or replaced, still checking what its line says | none |
| a test or a scenario file added beyond the plan, and a line added to the plan | none |
| a scenario repaired with no step and no expected result changed, such as a selector or a broken fixture, or a scenario added to a file beside those already there | none, but it is stated as a repair, and the review reads it |
| a line of the plan removed, weakened, or pointed at something else | asked at once |
| a scenario removed, or a step or an expected result of one changed | asked at once |

- **What stands.** Each line of the plan as first kept, each line added and kept since, each
  planned scenario as `research.py scenarios` recorded it, and each scenario the suite already had
  as the branch's merge base holds it. The last are the files the register's `cases` pattern or an
  `end_to_end` tier's names, and those a plan names. Where the project states no pattern, the
  reading says that the others were not compared. An approved change stands in the place of what it
  changed.
- **What a change is.** A line that stands and is no longer in the kept plan, compared whole with
  its spacing folded, so another order is no change. A reason nothing can show a criterion gives way
  freely once a line shows it. A scenario file is compared by its content. What the base branch
  brought is not this branch's change, and the reading says so. A branch whose own base is not known
  is unread. An item with no kept test plan has nothing to hold.
- **A line that moves a scenario to another file** takes both files into its change: the question
  shows what the file said and what the new one says, or that it is not written yet.
- **A criterion the person corrected** after the plan was kept takes its own lines and scenarios out
  of date, edited or not. They are one change, put to the person once the plan is kept again for the
  corrected text. The other criteria stand.
- **The question** is a [design
  question](03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none).
  It shows what stands, what is proposed and why. Where the two texts are too long for it, both are
  written whole in the message before it, and the question says so. It offers approving the change,
  keeping what stands, and last rejecting both. The rejection starts no deeper round and no search:
  what stands is still held, and the session comes back with another proposal.
- **The record** carries the person's words, who gave them and both texts. It is kept with the
  item's documents and as a comment on the item, read back before anything moves. Where the tracker
  holds no comments the first is the only one, and the reading says so. A part of the comment that
  carries what the project's [policy](06-s3-tracker-port.md#a-write-forbidden-by-policy-rather-than-by-capability)
  bars from an item is replaced there by its digest: either text, the person's words, who gave them
  and what the change is about alike. The comment then says that what it does not show is whole in
  the clone's record. ⛔ An answer whose
  giver names a role, an agent, a model or the session itself is refused. An answer covers the two
  texts it was given on and no later one. A text the person kept out or rejected is not put again.
- **A run that cannot reach a person stops at the question**, with the change named. It records no
  answer.

⛔ **The work is held at two points.** `research.py changed` is read where the implementing role
hands over, and `open_change.py` takes the same reading over the branch's commit where the finishing
role opens the change. Both refuse while a change has neither an answer that settles it nor, for a
scenario file alone, a stated repair, and both show the lines or name the file. An answer relied on
is read back off the item, and one that is gone or was edited settles nothing. A reading that could
not be taken is a refusal of its own.

⚠️ **What this does not hold.** No script tells a repair from a changed expectation, so each stated
repair is listed with what it changed, and the reviewing role reports one that changed a step or an
expected result. The record holds the person's words as the session wrote them down, and a digest
the comment shows in place of a text can be compared only in the clone that holds the record. A
scenario written after the code was never recorded, so there is nothing for it to differ from,
which `read` says. The record is in the clone, and one removed by hand is started again from the
plan as it then stands.

### A correction to the item's own text

What the research finds wrong in the item itself is kept in a record beside its design documents,
and the item is corrected from that record. What is corrected, and what the person is asked first,
is [§ The loop](03-the-loop.md#what-an-acceptance-condition-is-written-as)'s rule.

| step | whose it is | command |
|---|---|---|
| each correction recorded: the old text, the new text, where the evidence was read, and whether it changes a fact, the outcome or a criterion | the planner, once the research is kept | `research.py correction` |
| each one that needs an answer put to the person as a design question, showing the old text, the proposed text and the evidence, and the answer recorded in their words | the session | `research.py answer-correction` |
| every correction that may be written, written onto the item | the session | `research.py write-corrections` |

- **Whether a correction needs an answer is read off the text.** One that changes what the outcome
  or the acceptance section says needs one, whatever the planner called it, a path inside a
  criterion included. So does one the planner marked as changing either. The headings are
  [§ 4.4](07-s4-work-item-facets.md#44-template)'s where the project maps them and the planner's
  report names them otherwise; where an item has no such section, every correction to it is asked
  about. ⛔ Where the project maps none, the session states both headings again at the write, as it
  read them on the item, and a write under others is refused.
- **A correction is refused** with no evidence, where its old text does not stand in the item
  exactly once, and where the result loses a heading, empties a section or states fewer criteria.
  ⛔ An answer does not lift the last: this route rewrites a criterion and drops none. Where no
  acceptance section is located, the criteria counted are the list entries of the whole text.
- ⛔ **Both plans are refused, and the kept documents do not hold, while a correction is
  open** — neither written nor declined by the person, its old text still in the item — or while a
  planner's kept report names one the record lacks.
- **How the plans then come to be kept.** Where every correction is a fact, the planner leaves its
  implementation plan and its test plan as drafts written against the corrected text, and the
  session writes the corrections and keeps the drafts. Where one needs an answer there is no draft:
  the session asks, records and writes, keeps the
  [condition](#the-test-plan-and-the-scenarios-written-before-the-first-edit) again as the item now
  words it, and dispatches a fresh planner.
- **The write is [§ 3](06-s3-tracker-port.md#a-body-is-replaced-only-where-it-is-still-the-one-that-was-read)'s
  `write_body`.** A text that changed since the corrections were reported is printed and nothing is
  written: the session reads it and runs the command again with the digest it printed. A correction
  whose old text is then gone from the item is closed and named, for the session to read whether the
  item is still wrong. Under `tracker.duplicate: append` the existing text stays as it was and the
  corrections go in one dated section, their source in a comment. A tracker that writes no body, or
  does not admit this one, takes them as one comment. A credential in an old text is left out
  wherever that text is quoted.

### A deeper round, after every proposal is rejected

**A person who chooses a design question's option rejecting every proposal
([§ The loop](03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none))
starts a deeper round, and nothing else starts one.** A reason given with the choice is kept, and
a choice with none starts the round all the same. Without the round the role would ask again from
the research that produced the rejected set, and could offer it a second time. The person directed
on 2026-12-19 that rejecting the whole set forces a deeper search and new options.

- **Workers run whatever `orchestration.research` states.** `research.py decide --deeper` lists
  the code readers up to the cap of three, the tracker reader, the specification reader where a
  corpus is configured, and the web reader. The plan is kept as `mode: deeper`, refused where it
  names no code reader, no tracker reader or no web reader. Each code reader's brief widens past
  the code the change touches, to its callers, its sibling modules and
  `docs/divergences-and-rulings.md`, and the tracker reader's to prior items on the same outcome.
  The cap still holds in every round: it guards against a lead sizing its own fan-out.
- **The web reader runs because the option said it would.** The rejection option's description
  states that choosing it sends web searches about the item off the machine, so the choice is the
  person's ask for a web reader, made in the pass, by
  [the rule above](#when-workers-run-and-how-many). Each query goes through § 14's outward check
  before it is sent, and what comes back goes through the ingestion step.
- **The effort is raised one step, unasked.** Each of the round's dispatches carries
  `levels.py dispatch --raise-effort <the effort the last round ran at>`: the effort one step above
  it, `max` at most, and no model argument the level does not already carry. A dispatch naming a
  family above the session's still asks first
  ([§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)), and
  the session's own model and effort are never asked about.
- **The rejected set is kept in a record a new plan leaves in place.** `research.py reject` keeps
  the question, each option rejected and the reason, beside the item's documents. A role asking
  before any item's research exists — the filing role, setup — keeps it against the role and the
  session, and its next question in that session reads it back with `research.py rejected`.
- **The round ends in one of two ways**, and `research.py outcome` refuses any other. Either it
  offers at least one option outside the rejected set, each citing the finding of this round it
  came from by where it was read, or it reaches an honest dead end: it says nothing new was found,
  names what it searched — files, tracker queries, web questions — and asks the person for the
  direction it is missing. An option matching a rejected one once case and whitespace are
  normalised is refused, and so is a dead end naming no search or offering a rejected option. An
  outcome is refused too where no `mode: deeper` plan and research were kept after the rejection,
  or, for a record kept against a role and the session, where no worker's report was kept after it;
  an option's finding is held to that research or those reports.
- **No cap on rounds**: each one ends in a new option or the dead end, and each is a design
  question again, before the first edit
  ([§ The loop](03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it)).
  The option the person then chooses is kept with `research.py answer`.
- **The review reads the final design against the rejected set.** A step of the implementation
  plan, or a change, that brings back a rejected option is a finding, unless the person later chose
  it, which the record's `chosen_later` names.

### The implementing leg starts from the documents

The workers' transcripts never enter the implementing role's window: what reaches it is the
research, the implementation plan and the test plan. The work starts from those three documents as
`research.py read` names them, workers or none, and a pass resumed in a new window, after a
compaction or on a return starts from the same three rather than running the design stage again. The
tree moving forward from the commit the plan was kept at is the work itself, and `read` reports it
without refusing the documents; a head that does not descend from that commit — the branch cut again
— reads them `stale`, and the stage runs again. A step the work shows is wrong is changed in the
kept implementation plan, and under attempts
([§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#several-attempts-and-what-grades-them)) the plan
is the claim tree's and is not kept again from an attempt's tree. The reviewing role reads the
change against the implementation plan, the test plan and § 59's note. The documents that describe
the product are read against the finished work before the hand-over, by
[§ 62](69-s62-the-documents-that-describe-what-a-project-does.md#the-step-and-what-it-answers). Running the implementing leg
itself in a separate process is not this section's.

### What the research carrier holds, and what it never decides

`research.py` holds the setting's reading, the guard, the tool lists, the brief's shape, and the
documents' order and binding, workers or none. `decide` says whether workers run and which, and
exits 3 where none does, the documents then written in the role's own window. `guard` is the hook.
`agent` holds the shipped definitions. `form` prints the brief, findings and document formats.
`draft` keeps a planner's text under the item's directory and prints its path. `write` keeps one
document and removes the draft it came from, holds an implementation plan's steps to their form and
to § 59's note where that step runs, and holds a test plan to the kept condition. `condition` keeps
the item's criteria, and `scenarios` records the planned scenarios. `changed` reads the kept plan and
the scenarios against what stands, `ask-change` composes the question about one change,
`answer-change` keeps the answer, and `repair` keeps a stated repair. `read` reports what is kept,
what is missing and what moved since the plan, and exits zero only where the condition and all four
documents are kept, the test plan states the condition's criteria, and the tree's head descends from
the commit the plan was kept at: documents over a head that does not are reported stale, and the
research is run again. `reject`, `outcome`, `answer` and `rejected` keep and read the rejected-set
record of a deeper round, and `decide --deeper` lists that round's workers. `choice`, `choices` and
`drop-choice` keep, list and drop a choice a role took without asking, `read-choice` keeps the
review's reading of one, and `answer-choice` keeps the person's answer to one. What a worker found,
whether the implementation plan answers the item, and whether a planned test would show its
criterion, are the implementing role's reading. The carrier holds none of them.
