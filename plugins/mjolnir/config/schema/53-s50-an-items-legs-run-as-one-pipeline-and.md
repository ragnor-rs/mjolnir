## 50. An item's legs run as one pipeline, and the session that owns it

[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) has each leg entered by the
leg before it, in the session holding the item. Run that way, the session carries every leg in one
window, and each leg's readers run inside that window too. A pipeline instead runs the legs as
separate agents, owned by the session holding the claim, and loops them within the goal's budget
until the merge ask. It is how the legs are entered and nothing more. The roles and their records
are unchanged, so every hook reads what it reads when no pipeline runs.

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no `carriers` entry answers for it.
The starting role enters it, in its own step 7, in place of entering the implementing leg itself.
The toolkit ships one carrier, `plugins/mjolnir/scripts/orchestrate.py`, and one workflow script,
`plugins/mjolnir-orchestration/workflows/item.js`, in a plugin of its own.

### When it runs, and through what

Whether a pipeline runs is a project's setting, `orchestration.item`:

| value | what happens |
|---|---|
| `none`, the default | each leg enters the next in the session holding the item, exactly as § The loop states |
| `subagents` | the session holding the claim dispatches each leg as a subagent, one at a time, in the order below |
| `workflow` | the session holding the claim starts one workflow by the name and with the arguments `orchestrate.py script` prints, and reads what it returns. The workflow is the second plugin's, below |

The key is declared in [§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)'s
fence and carries no `# unread` mark there, so every value of it is read: a stated `subagents` or
`workflow` is acted on, never resolved to the default. ⛔ **A project stating nothing runs no
pipeline**, and `orchestrate.py decide` exits 3 for it, so the starting role enters the implementing
leg itself as it always has.

⛔ **A pipeline runs only over roles carried as skills.** A leg enters its role through the role's
skill, so a project carrying the implementing, finishing or reviewing role as a command or a hook
of its own ([§ 7](10-s7-carrier.md#7-carrier)) has a role no leg can enter. `decide` refuses that project's
pipeline, naming the key, rather than running the toolkit's skill in the project's carrier's
place. ⛔ **And it runs only for an item no route matches**: the starting role reads
[§ 7's route](10-s7-carrier.md#an-item-a-project-routes-to-a-carrier-of-its-own) first, and an item routed to a
carrier of the project's own is handed to that carrier, with no pipeline run for it.

### Where the workflow ships, and what runs it

⛔ **The workflow script ships in a second plugin of this marketplace, `mjolnir-orchestration`,
and the core plugin carries no `workflows/` directory and no `workflows` manifest field.** Claude
Code loads a plugin's workflows from either of those, and states that claude.ai and Cowork refuse to
install a plugin that carries one
([*Distribute a workflow in a plugin*](https://code.claude.com/docs/en/workflows#distribute-a-workflow-in-a-plugin)).
A workflow in the core plugin would make every role uninstallable on those surfaces to ship one
mechanism of one setting. `orchestrate.py --self-test` holds the split: it fails on a `workflows/`
directory, a `workflows` field or a `.js` file anywhere in the core plugin.

| | |
|---|---|
| the name | `mjolnir-orchestration:item`: the plugin's name, then the script's `meta.name`, the namespace the harness gives a plugin workflow |
| what starts it | the Workflow tool, given that name and the `args` `orchestrate.py script` prints, which the script reads as its `args` global. ⛔ Never a path into the plugin: an installed copy sits in the harness's plugin cache under a version the core cannot know, and a session may start a workflow from a path only where it may already read |
| what approves it | the harness's own prompt, which offers *don't ask again* for a plugin workflow run by name. Under `claude -p`, an allow rule `Workflow(mjolnir-orchestration:item)` |
| who installs it | a project stating `orchestration.item: workflow` or `orchestration.milestone: workflow`, and nobody else: `/plugin install mjolnir-orchestration@mjolnir`, at user scope or for that project. The adoption check reads it at both, the most local settings file answering first, names it as optional, and counts it against a project only where that project states one of these values. It carries `milestone.js` beside `item.js`, the link of [§ 51](54-s51-a-groupings-contract-and-the-run-that.md#51-a-groupings-contract-and-the-run-that-takes-its-items-as-a-set)'s chain |

Measured on 2026-12-02 under `claude -p` with Claude Code 2.1.326, the plugin loaded by
`--plugin-dir`: the session listed `mjolnir-orchestration:item` among its commands, the allow rule
above approved the call with no denial, and the run returned a `detail` naming the `budget` it was
handed. That is the script reading `args`. A marketplace install of the second plugin was not
measured, and neither was the refusal on claude.ai and Cowork, which is the documentation's.

⛔ **A start the harness refuses is a stop, never a fallback.** Where the plugin is not installed, or
workflows are turned off for the person or the organisation (the documentation's
`disableWorkflows`), the starting role reports the refusal as it came back. `subagents` is the
mechanism that runs without the second plugin, and moving to it is the project's own edit of this
key, not a value the starting role chooses for one run.

### The stages, and the leg that carries each

| stage | carried by | runs where |
|---|---|---|
| research | the implementing leg | [§ 47](50-s47-an-items-research-and-the-read-only.md#47-an-items-research-and-the-read-only-workers-it-may-be-handed-to)'s setting runs workers, which are dispatched for the leg |
| contract | the implementing leg | `contract.scope` reads other than `none`, and the item keeps no ledger yet: the contract critic is dispatched over the item's acceptance condition before the design stage, and the leg opens the ledger from the test plan that stage keeps ([§ 47](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit)) |
| tests | the implementing leg | the scenarios the test plan names, written and recorded before the implementation; and, where the item keeps a criteria ledger, the test writer and the test critic dispatched for the leg ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)) |
| attempts | the session holding the claim, with one implementing leg per attempt | `orchestration.attempts` is two or more and the item keeps a criteria ledger, by [Several attempts](#several-attempts-and-what-grades-them) below |
| implementation | the implementing leg | always: an absent implementing role does not skip its leg. Where attempts run, the first pass's implementation is theirs |
| gate | the first finishing pass | the project maps the finishing role: the change opened or pushed to, and the host's runs at its head read |
| critics | the reviewing role | the project maps it and the finishing role both, with § 46's `critics` reading the diff, or the number [§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break) gives the change's radius, and one critic at every other point it dispatches one, the QA critic included where the item keeps a ledger. ⚠️ A dispatch a workflow makes for a leg carries no level, so there a radius moves the number alone |
| goal | the pipeline itself | after every pass, read as below |
| merge ask | the session holding the claim | always, and never a leg |

`orchestrate.py plan` prints the stages for an item, each with whether it runs and why. An unmapped
finishing role ends the route at the gate, so no leg after it runs, a mapped reviewing role
included: there is no change for it to read. An unmapped reviewing role drops its own leg. Both are
§ The loop's absent-leg rules.

### What a leg holds, and what is dispatched for it

A leg is one agent that invokes the role's own skill, works in the item's tree, and stops at that
role's hand-over. ⛔ **A leg never enters the next role**: the pipeline is what enters it, so the
rule each role states about entering the next leg is answered by the pipeline when one runs, and a
leg that also entered the next would run it twice.

⛔ **A leg holds no agent tool and no question tool.** Measured: an agent inside a workflow was
handed neither. So a role that dispatches a reader cannot do it from inside a leg, and a role that
asks the person cannot either. Each is returned instead:

| a leg returns | what the pipeline does |
|---|---|
| `handed_over` | enters the next stage |
| `dispatch`, with each subagent's type and whole brief | dispatches each one, and enters the same leg again with what each returned |
| `ask`, with the question, its options and any text owed whole before it | stops, and the session holding the claim writes that text whole, then puts the question through the harness's own question tool |
| `stopped`, with what stopped it | stops, and the session reports it |

⛔ **Only the readers the toolkit ships are dispatched for a leg**: `mjolnir:researcher`,
`mjolnir:web-reader`, `mjolnir:test-writer`, `mjolnir:critic` and `mjolnir:planner`. A leg asking
for any other type is answered with the refusal, never with an agent holding tools no reader
holds. A dispatched reader keeps its own definition and its own containment
([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#read-only-by-its-tool-list-never-by-an-instruction),
[§ 47](50-s47-an-items-research-and-the-read-only.md#a-worker-writes-nothing-and-what-holds-it-to-that)). A leg may ask for subagents six
times, and is entered once more to read what the last of them returned. A dispatch asked for past
that is a stop, and nothing is dispatched for it, so no reader runs whose answer nobody reads. Six
is a bound, not a measured figure: the implementing leg asks once for its research and once per
criterion's test and critic, rounds it can batch.

What each leg is told is printed by `orchestrate.py leg`, and the workflow is handed the same text
as its arguments. The script carries the order, the reader list and the bounds, and no word of any
leg's prompt, so there is one statement of what a leg is told.

### The goal, and the returns

After every pass, the goal is read with the reading the `Stop` hook's goal arm takes, never a second
derivation of it: `orchestrate.py goal` calls that reading. Its answer is one of four:

| verdict | what it means | what the pipeline does |
|---|---|---|
| `met` | nothing is open, or the item keeps no ledger to read anything from | goes to the merge ask, which discloses what was and was not read |
| `return` | a criterion or the metric is open, and the return is counted in the ledger by the reading itself | enters the implementing leg again, starting from what is open |
| `stop` | the budget is spent | stops for the person, naming the head, what is open and the returns spent |
| `unread` | the goal could not be read | goes to the merge ask, which reports it unread, and makes no return |

So the pipeline's returns and the hook's are one count, kept in the ledger and bounded by
`goal.budget`. ⚠️ A leg is a subagent, and the `Stop` hook fires for the session's own stops, not
a subagent's, so inside a run the pipeline's reading is the only one taken.

### Several attempts, and what grades them

`orchestration.attempts`, declared in
[§ 46](49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps), lets a pipeline run
several implementations of one item side by side and keep the best. ⛔ **At one, its default, it
adds nothing**: `orchestrate.py script` hands the workflow the same arguments and `plan` lays out
the same stages as for a project stating nothing. Repeated attempts graded by a verifier raise how
often an item is solved, and selection with no verifier does not, so ⛔ **an attempt is graded by
the criteria ledger's checks and never by a judgement of its work.** An item keeping no ledger runs
one attempt whatever the setting says, and `plan` names why.

Where several run, the first pass goes in this order. Every later pass runs in the claim tree alone:

1. **The tests leg**, in the claim tree: the implementing leg up to its tests and not past them. It
   classifies every criterion and leaves each with a confirmed test, a check the repository
   already runs, or uncovered with its reason
   ([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#the-form-a-criterion-is-read-in)), so every attempt is
   graded by the same tests and checks.
2. **The cut**, `orchestrate.py cut`: one tree per attempt, from the claim tree's head, with every
   registered test file laid over it. ⛔ A claim tree holding any other work beyond its head is
   refused, and so is a criterion with neither a confirmed test, a check nor a reason.
3. **One implementing leg per attempt**, run side by side, each told its own tree and told to change
   neither the ledger nor a test file. Since an attempt records nothing, its hand-over is read with
   `ledger.py grade` at its tree, never with `ledger.py read`.
4. **The settling**, `orchestrate.py settle`. It grades every attempt by running each confirmed test
   and each check in that attempt's tree (`ledger.py grade`, which records nothing). The attempt
   holding the most criteria wins, and on a tie the lowest-numbered one does. Its work is carried
   into the claim tree as a diff from the base, leaving out the laid tests. ⛔ Every attempt tree is
   then removed, the winner's included, and the removal is read back. Each confirmed test and each
   check is then recorded once in the claim tree, so the goal reads the carried work rather than a
   ledger nothing wrote to. The settling runs whatever the attempts returned, and the winner's own
   return is the one the pipeline goes on with. A settling that refuses keeps the trees for the
   person, and `orchestrate.py discard` removes them, carrying nothing.

Attempts are the first implementation of an item. A run started over a change already open runs
none, since the work it resumes was settled before the change was opened.

⛔ **Every attempt tree is one the claim knows.** `claim.py` cuts each one detached at
`<tree>.attempts/<n>`, beside the claim tree. It carries no branch, so no ref is published for it,
nothing reads it as a claim, and no branch of a losing attempt can outlive the merge. The release
that removes the claim tree removes every attempt tree beside it too. That covers a run that died
between the cut and the settling. ⛔ **No attempt is cut by the runtime's own isolation**, whose
trees branch from the default branch or from the session's head and never from a claim branch. The
workflow script starts no agent with an isolation option, and under `subagents` the session
dispatches each attempt leg with none either, the tree being the one its prompt names.

⛔ **The spend is stated in the reply the turn ends on.** `plan` and `script` each carry a `spend`
line naming the multiple: the implementation costs as many legs as there are attempts, while the
tests, the gate, the critics and the goal run once. The session holding the claim puts that line in
that reply and writes no message for it before the run, by
[§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role).
The workflow logs it as its first act.

### What the hooks see from inside a leg

Measured on 2026-12-01, from inside a workflow:

- Every tool call a leg made carried `agent_type` and `agent_id` in the hook payload. An untyped
  workflow agent reads `workflow-subagent`, and an agent dispatched with a type reads that type, so
  `research.py guard` keys on a researcher dispatched for a leg exactly as it does on one a role
  dispatched itself.
- The plugin's `PreToolUse` guards fired on a leg's calls. `enforce.py guard` refused a merge with
  the administrator override from inside a leg, before the command ran.
- The session's own call to start the workflow carried neither key. So a guard that reads the agent
  tells a leg from the session holding the claim.

### The records a run leaves

A pipeline writes no record of its own. What it leaves is what the legs leave when no pipeline runs,
each read where it is read today:

| record | written by | read by | due |
|---|---|---|---|
| the claim | the starting role | every later start | always |
| the change at its head | the first finishing pass | the second finishing pass, `enforce.py guard` | always |
| `review_depth`, `plan_run_by` | the reviewing role, or the finishing pass where none is mapped | the merge ask, which discloses them | always |
| the criteria ledger | the implementing leg, under § 44 | the `Stop` hook's goal arm, the reviewing role | where the item keeps one |
| the evidence bundle | the reviewing role's 8b, under § 48 | the merge ask | where the item keeps a ledger |
| the research documents | the implementing leg, under § 47 | the implementing leg on a return, § 43's ask, the reviewing role | always |

`orchestrate.py records` reads each one for an item and its change, and exits zero only where every
record due is present. A record the host or a reader could not answer is reported unread, never
absent and never present. `merge_now` is not on the list: it is written when the merge ask is
answered, after the pipeline has stopped.

### What the pipeline carrier holds, and what it never decides

`orchestrate.py` holds the setting's reading and the attempt count's, the stages and which of them
run, the one statement of what each leg is told, the workflow's arguments, the goal's mapping and
the records' list. `decide` says whether a pipeline runs and through what, and exits 3 where none
does. `plan` lists the stages. `leg` prints what one leg is told. `script` prints the workflow's
name, the plugin carrying it and its arguments, and is refused at any value but `workflow`. `goal` reads the goal
at the tree. `records` reads what a run left. `cut` and `settle` are the two command steps of
several attempts, and `discard` clears what a refused settling kept. None judges an attempt: the
grade is the ledger's, and the winner is a count.
Whether a leg did its work is that leg's own record, judged where it is judged today. The carrier
holds neither the work nor the judgement.
