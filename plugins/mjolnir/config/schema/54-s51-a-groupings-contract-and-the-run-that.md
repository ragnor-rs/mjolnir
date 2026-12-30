## 51. A grouping's contract, and the run that takes its items as a set

[§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into) states what a set of items is planned
into, and [§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it) how one item's
legs run as a pipeline. This section states the two things a grouping adds. The first is a
statement of what done means for the whole grouping, agreed before its items exist. The second is a
run that starts the grouping's items as a set rather than one at a time. Agreeing what done means
before any code is written prevents under-scoping, and a planner that expands a request into a full
specification before the work is filed is what does it
([*Harness design for long-running apps*](https://www.anthropic.com/engineering/harness-design-long-running-apps)).

This is no facet and no further leg of [§ The loop](03-the-loop.md#the-loop): no `carriers` entry answers for it.
The toolkit ships one carrier, `plugins/mjolnir/scripts/milestone.py`, and one workflow script,
`plugins/mjolnir-orchestration/workflows/milestone.js`, in the plugin § 50 ships its own in.

### The settings, and a project stating none

| key | read here as |
|---|---|
| `contract.scope` | `grouping` keeps a contract for the grouping `contract.grouping` names, one per value of it: a sprint, a milestone or a version each has its own. `item` and `grouping` both have the implementing leg open each item's ledger before its first edit, by [§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#the-stages-and-the-leg-that-carries-each)'s contract stage |
| `orchestration.milestone` | `workflow` runs a grouping's items as a set, through the chain below |
| `orchestration.width` | how many item pipelines one link of that chain runs side by side. One where the project states nothing |

⛔ **A project stating none of these keys plans exactly as it did before them.** `milestone.py
decide` exits 3 for it, the starting role takes items one at a time from the ordering
([§ 12](15-s12-ordering.md#12-ordering)), and no contract is written or read: every contract and QA subcommand of the
carrier is refused for a grouping `contract.scope: grouping` does not name. ⛔ **A run over a grouping needs a grouping to run
over.** A project stating `workflow` while it carries none is refused, and so is one carrying the
implementing, finishing or reviewing role as anything but a skill, by
[§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#when-it-runs-and-through-what)'s own rule.

### The grouping's contract, agreed before its items are filed

A grouping's contract is a list of criteria, each one statement, numbered `G1`, `G2` and so on in
their order. It is kept per grouping value in the clone's record store
[§ 11](14-s11-session-context.md#11-session-context) states,
keyed by repository, outside every work tree.

1. **Written**, by the filing role, from what the person asked the grouping to deliver:
   `milestone.py contract-write`.
2. **Read by the contract critic**
   ([§ 45](48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)), which judges whether each criterion can be read passing or failing
   and whether together they answer what was asked. A finding it reproduces is fixed in the
   criteria before they go any further.
3. **Agreed by the person**, put to them as one question, approve or decline, and recorded as they
   answered: `milestone.py contract-agree`. ⛔ An answer whose giver names the route rather than a
   person is refused, and no run records one for itself.
4. **Only then are items filed into the grouping, each derived from the agreed criteria.** An item's
   body carries a line `Covers: G1, G3` naming the criteria it is filed to answer, and
   `milestone.py covers` refuses a body naming none, one naming a criterion the contract does not
   hold, and any body at all while the contract does not stand agreed.

⛔ **An agreement is bound to the criteria as they stood when the person answered.** Rewriting them
drops the agreement and every QA reading taken against them, and `contract-read` reports the
contract unagreed until the person answers again. So a criterion cannot be loosened after the
answer and still read as agreed.

### The run, a chain of workflows split at every ask

A workflow takes no input once it runs, so a run that put an ask mid-workflow would have nobody to
answer it ([the workflows documentation](https://code.claude.com/docs/en/workflows)). The run is
therefore a chain. Each link is one workflow, and each link ends at the first ask of every item it
carries. The session running the grouping owns the chain:

| step | carried by | what it does |
|---|---|---|
| the contract | the filing role | where one is kept, it stands agreed before the first link: `milestone.py contract-read` exits zero |
| the batch | the session | `milestone.py batch` names the items this link may start: open in the grouping, offered by the ordering, unblocked and unclaimed, at most `orchestration.width` of them. The items this run already holds — an item whose link returned a question, a stop, or a merge ask answered *later* — are named with `--held` and resumed first, inside the same width. The items this run merged are named with `--landed`. It is read again for every link: the ordering through its command, the grouping's items, the claims and the blockers, so nothing read for one link is carried to the next |
| the claims | the starting role | each item of the batch gated and claimed in turn, its tree cut and **not entered**: the work is the link's, and a session stands in one tree at a time. Each take carries `--grouping-run` with the run's value, which lets one session hold the run's items ([§ 10](13-s10-branch-model.md#an-item-in-flight-in-the-session-and-the-start-it-stops)) |
| the link | the session | one workflow, `mjolnir-orchestration:milestone`, started with what `milestone.py script` prints. It runs each item's pipeline side by side, each exactly as `orchestrate.py script` would run it alone. A resumed item's open change is named with `--change`, so its pipeline picks the change up as § 50's own `change` and runs no attempts over it |
| the asks | the session | every merge ask a link returned, put through the finishing role's second pass for that item; every question, put through the harness's question tool; every stop, reported. Then the next link |
| the QA | the session | once `batch` reads `done`, with no item of the grouping open: every grouping criterion read, below |
| deploy, release, acceptance | the person | never entered by the run |

⛔ **A link never runs more item pipelines than its width.** The width is held three times, so no
one copy is the only thing standing between a misread setting and a burst of sessions. `batch`
names at most that many. `script` refuses more items than the width and hands none. The workflow
starts none of them where it is handed more. Several sessions running at once have drained the code
host's hourly request limit in this repository, which is what the width bounds.

⛔ **The ordering is read, never re-derived.** An open item of the grouping that the ordering does
not offer is not started and is named. A project keeping no ordering has the link refused rather
than filled by position, by § 12's own rule, and the session names the items instead.

⛔ **An item whose blockers or claim could not be read is not started**, and is named unread rather
than free. A grouping the tracker could not list is unread, never an empty set, and a listing cut
at the tracker's bound never reads `done`, however empty the part that was read.

⛔ **An item that has landed is not open work**, whatever status the tracker still shows. A
ladder may put a status between the merge and the terminal one whose writer is a person, and an
item resting there waits on that writer. It has landed where this run merged it, which `--landed`
names, or where its claim reads landed. The run's own record comes first: the finishing role's
release takes the tree and the local branch, and the published ref too where the procedure deletes
it, so a claim [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item) could read landed from either is left with nothing
to read and reads free. The record is held by the one session that owns the chain, and it names
every item whose merge the finishing role read back in an earlier link and nothing else. An item
named both held and landed is refused. A landed item is never started again, and it does not hold
the grouping's QA back, which is read before the person's own acts. As a blocker it holds nothing
back either: its code is on the base a dependent's claim is cut from, so the item it unblocked is
offered to the next link while its status still lags. Where the project's own ordering withholds
that item on its blocker's status, the ordering's answer stands, by the rule above. A blocker whose
claim could not be read still blocks and is named unread. A blocker in another repository is held
to its status, since a landing read here under its number is another item's. For the same reason an
item of the grouping in another repository is never read landed or claimed here: it is named and
stays open.

`script` refuses a tree that is not on the item's claim. A link's pipelines run in trees the
starting role cut, so every tree a link touches is one the claim knows. And it starts no agent under
the runtime's isolation, for [§ 50](53-s50-an-items-legs-run-as-one-pipeline-and.md#several-attempts-and-what-grades-them)'s reason.

### The grouping's QA

Where the grouping keeps a contract, the session reads it once no item of the grouping is open, at a
tree standing where the grouping's items landed. For each criterion it does one of two things:

- **It takes a reading**: `milestone.py qa-take`, one command run at that tree, kept with the
  binding [§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from) states, its
  exit status and what it executed by [§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran).
  A command that would drive a live environment is refused, for
  [§ 48](51-s48-the-qa-reading-and-the-evidence-bundle-a.md#48-the-qa-reading-and-the-evidence-bundle-a-person-is-handed)'s reason.
- **It stands the criterion uncovered** with a written reason: `milestone.py qa-uncover`.

⛔ **`milestone.py qa-read` reports every grouping criterion**, each with its evidence, uncovered
with its reason, or open. It exits zero only where every criterion is passing on fresh evidence or
uncovered with a reason. A criterion with neither is open, and so is one whose evidence was taken at
another state of the tree or before the criterion was reworded.

### What stays the person's

⛔ **No deploy, no release, no acceptance and no check and fix of a deploy is entered by the run.**
Each is a role of its own that asks its own go: [§
33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s
deploy, [§
34](37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes)'s
release, [§
41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)'s
acceptance, and [§
63](70-s63-the-check-and-fix-of-a-deploy.md#how-a-run-starts-and-what-stops-it-before-a-round)'s
check of a deploy, which only a person starts. The run ends with the grouping's QA reported and
those acts named as the person's. Every merge ask stays the person's too, answered at the ask or
[in advance](03-the-loop.md#an-approval-the-person-gives-in-advance), or the policy's, where [§
49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)
admits a merge without one. `milestone.py plan` lays those acts out as the person's, carried by
nobody in the run, and the suite fails on a workflow script that names any of their skills.

Inside a run of
[§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go)
the fix is one work item's change, and no grouping run starts from it. Outside one a grouping's run
goes as this section states and leaves its deploy for the person to check.

### What the milestone carrier holds, and what it never decides

`milestone.py` holds the setting's reading and the width's, the contract's record and whether it
stands agreed, whether a body names agreed criteria, which items a link may start, the link's
arguments, and the grouping's QA readings. `decide` says whether a grouping runs as a set and how
wide, and exits 3 where none does. `plan` lists the stages. None of its subcommands judges an item's
work, writes a criterion's wording, or answers for the person: whether criteria are right is the
contract critic's and the person's, and whether an item is done is its own pipeline's.

What was measured: nothing live. The carrier and the link's script are held by their own suite, the
script run under node with a planted agent. No grouping has been run as a set against a real
tracker, and no workflow of this name has been started by the harness.
