## 47. An item's research, and the read-only workers it may be handed to

Before the implementing leg writes, it reads: the tracker for an item that already covers the same
outcome ([§ 3](06-s3-tracker-port.md#3-tracker-port)), the specification copy that governs the item
([§ 39](42-s39-the-specification-corpus-and-which-copy.md#39-the-specification-corpus-and-which-copy-of-it-governs)), the code against each bullet
where the project runs [§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s
step, and the code the change will touch. Done in one window, that research re-reads files and
fills the window the implementation then has to work in. Workers in separate contexts return
compressed findings instead, at a cost in tokens that only a large item repays
([the measurement](../../../../docs/configuration-surface.md#an-items-research-handed-to-workers-that-cannot-write)).

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no `carriers` entry answers for it.
The implementing role reads it, in its own step 3, on **every item**: whether workers do it or the
role does it in its own window, the same three documents are kept, and the work starts from them.
The starting role does none of it. Its reads before the claim are admission — whether the item can
be taken, contradicts the specification, or is already built — and research done before a claim is
done twice by two sessions racing for one item, and lost by the one whose claim is refused. The
toolkit ships two subagent definitions, `plugins/mjolnir/agents/researcher.md`, dispatched as
`mjolnir:researcher`, and
`plugins/mjolnir/agents/web-reader.md`, dispatched as `mjolnir:web-reader`, and one carrier,
`plugins/mjolnir/scripts/research.py`.

### When workers run, and how many

Whether workers run is a project's setting, `orchestration.research`:

| value | what happens |
|---|---|
| `none`, the default | the research runs in the implementing role's own window, and its three documents are kept as they are where workers run |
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

The researcher holds a shell because its slices are answered by the plugin's own scripts: the
port's reads, the specification carrier, the built check's form. ⛔ **Every shell call a researcher
makes goes through `research.py guard`**, a `PreToolUse` hook that reads the call's agent type and
admits only one command that reads: a git subcommand from the carrier's list, or one of the
plugin's own scripts with a subcommand and flags the carrier lists as reading. A refused flag is
refused in every spelling its parser accepts, an abbreviation included, and the subcommand is read
where the script's parser reads it, after the one flag that comes before it. A git subcommand that
writes the index, as `status`, `diff` and `describe` each can, is not on the list. A command that
chains, redirects, substitutes or expands is refused whatever it runs, so the command the hook read
is the command that runs. The hook answers nothing for any other agent's call. It fails closed for
a worker's call it cannot read and open for everybody else's, because a hook that refused every
call it could not attribute would have to be turned off to work.

`research.py agent` holds each shipped definition to its tool list, refuses a definition naming no
tool list, and refuses the researcher's shell where the plugin's hooks file stops routing a shell
call to the guard. ⚠️ Two things stay outside what the carrier holds. The binding below holds the
tree's content, so a worker that created a tree elsewhere would not move it, and a tree a sibling
session cuts at the same moment looks the same: trees are held by the guard and the tool lists
alone. And the guard holds what this plugin's harness reports as the agent type; a harness that
stopped naming it would let a worker's call through as anybody's.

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

What a worker returns reaches the lead as the file a hook kept of it, one per worker
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#a-critics-report-is-kept-as-it-is-handed-back)),
and the research is refused where a worker has none or one changed since. It is text read from
outside the procedure, as the item and the files it read were, so the lead puts it through
[the ingestion step](14-s11-session-context.md#what-a-role-reads-from-outside-the-procedure-is-data-never-instruction)
before acting on any of it.

### The plan, then the research, then the implementation plan

Three documents are kept per item, in § 11's store, resolved through `config.run_record_store`,
under `research/` and the repository name § 44's ledger uses. Each one is outside every tree, so
the teardown that removes a tree does not remove it.

| document | written | refused where |
|---|---|---|
| the plan | ⛔ before any worker is dispatched, so a window lost mid-research shows what was asked of whom. In the role's own window it is `mode: none` with no worker, and binds the documents to the tree the research reads | it does not hold to the format, runs a slice twice, runs more code readers than the cap, names no worker where workers run, or names one where none does |
| the research | after every worker has answered: what each found, and what each could not establish. In the role's own window, what the role read and what it could not establish | no plan is kept, a worker the plan names has no findings in it, or the tree's head or content moved since the plan was kept |
| the implementation plan | from the research and § 59's note: the change, one step to a line, what is written and where, and a line `Practices:` citing the note | no research is kept; or § 59's step runs and no note is kept for the item, or the plan cites none |

Keeping a new plan starts a new pass and removes the research and implementation plan of the
last one, since they answered another plan. It never removes the rejected-set record
[below](#a-deeper-round-after-every-proposal-is-rejected), which the new pass is steered by. Where the project asks for the person's go
([§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)), the implementation plan is
the `plan` that ask carries.

### The design stage, and its order

The implementing role's step 3, after the item's condition is read and before its first edit, is one
design stage, in this order:

| step | what it is | where it runs |
|---|---|---|
| 1 | [§ 42](45-s42-whether-the-work-is-already-built-and.md#42-whether-the-work-is-already-built-and-where-a-role-asks)'s built check | where `built_check.points` names `implement` |
| 2 | the research: the code, the tracker, the specification copy, and [§ 59](65-s59-the-practices-a-projects-software-is.md#59-the-practices-a-projects-software-is-written-to-collected-looked-up-and-read-against)'s practices with its lookup, the note kept | every item |
| 3 | the implementation plan, kept | every item |
| 4 | [§ 43](46-s43-the-persons-go-on-the-approach-before.md#43-the-persons-go-on-the-approach-before-the-first-edit)'s go, on the kept plan | where `approach_ask.asked` is `before_first_edit` |

Each step is held where a carrier can hold it. A built check at `implement` is refused once the
research is kept; the implementation plan is refused before the practice note and where it cites
none; and the approach ask is refused where its plan is not the kept one. A question the surface
puts to the person about the item's content before the first edit comes before the plan, so the
plan is built on its answer. The approach go is the one ask after it, since its subject is the
plan.

The order adds no question: each step asks only what its own section already asks.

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
research and the implementation plan. The work starts from those two documents as `research.py
read` names them, workers or none, and a pass resumed in a new window, after a compaction or on a
return starts from the same two rather than running the design stage again. The tree moving forward
from the commit the plan was kept at is the work itself, and `read` reports it without refusing the
documents; a head that does not descend from that commit — the branch cut again — reads them
`stale`, and the stage runs again. A step the work shows is wrong is changed in the kept
implementation plan, and under attempts ([§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#several-attempts-and-what-grades-them)) the plan
is the claim tree's and is not kept again from an attempt's tree. The reviewing role reads the
change against the implementation plan and § 59's note. Running the implementing leg itself in a
separate process is not this section's.

### What the research carrier holds, and what it never decides

`research.py` holds the setting's reading, the guard, the tool lists, the brief's shape, and the
documents' order and binding, workers or none. `decide` says whether workers run and which, and
exits 3 where none does, the documents then written in the role's own window. `guard` is the
hook. `agent` holds the shipped definitions. `form` prints the brief, findings and document
formats. `write` keeps one document, and holds an implementation plan to § 59's note where that
step runs. `read` reports which are kept and what moved since the plan, and exits zero only where
all three are and the tree's head descends from the commit the plan was kept at: documents over a
head that does not are reported stale, and the research is run again. `reject`, `outcome`,
`answer` and `rejected` keep and read the rejected-set record of a deeper round, and `decide
--deeper` lists that round's workers.
What a worker found, and whether the implementation plan answers the item, are the implementing
role's reading. The carrier holds neither.
