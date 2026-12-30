## 10. Branch model

```yaml
branch_model:
  kind: worktree | in_place                  # required
  work_in_shared_checkout: when_free | never   # read only under worktree; null under in_place
  parallel_trees: true                       # required
  tree_dir: "<the directory a tree is cut under>"   # required under worktree; null under in_place; relative to the checkout, and under the agent harness's own managed root
  mechanics: "<path to the project's own setup and teardown steps>"   # null where it has none
  teardown: "<the command that stops what a tree started>"   # may be left unwritten; read only under worktree
  resource_up: "<the command that prints what a tree started and is still up>"   # may be left unwritten; read only under worktree
  resources_running: "<the command that lists every running resource with its tree>"   # may be left unwritten; read only under worktree
  resource_stop: "<the command that stops a resource whose tree is gone>"   # may be left unwritten; refused without resources_running
  resource_left: "<the command that prints what a tree's stopped stack left on the machine>"   # may be left unwritten; read only under worktree
  resource_remove: "<the command that removes one of those>"   # may be left unwritten; refused without resource_left and resource_up
  resource_kept:                             # may be left unwritten; refused without resource_left
    - { matches: "<an expression found in a printed line>", why: "<why this project keeps it>" }
  prune_on_merge: false                      # may be left unwritten; read only under worktree
  prune_on_open: remove | list               # may be left unwritten (remove); read only under worktree
  regenerable: ["<an ignored path a rebuild writes again>"]   # required_when: branch_model.kind = worktree
  exclusive_resources:           # [] where nothing in this project is exclusive; required
    - { name: "…", cap: 1, subject: tree, claimed_by: "…", probe: "…",  ttl: 1800 }
    - { name: "…", cap: 2, subject: call, claimed_by: "…", probe: null, ttl: 120 }
```

Where a branch is cut, and therefore which working tree every step after the gate addresses.

**The facet is mandatory and has no absent case.** A project that never cuts a second tree is
`in_place` — an answer, not an omission. The absence that is a configuration here is
`exclusive_resources: []`, a statement that nothing contends, not a missing value.

**It is read per code root, like the host above it.** Where
[§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository) carries named roots, an entry's own
`branch_model` is read key by key over this block, since two roots of one project may differ in how
many long-lived branches each carries. That section states the resolution.

Several roles read it, so it is an axis and not each role's own assumption: the dirty-tree
derivation (§6), where the starting role cuts the branch, which tree a verdict belongs to, and what
the finishing role releases once the work has landed. Where the model is stated nowhere, the layers
of a single project disagree about it and each reads correctly on its own.

**`mechanics` is a pointer, and the steps it points at are the project's**: installing
dependencies, copying the assets and environment files git does not track, allocating ports,
naming a container project, and tearing all of it down again — the boundary at
[§ What the procedure models](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) arriving
at the one role that cuts a tree, so the shared procedure calls the pointer and a skill on the
route **names** it. A tree's setup and teardown are where a project's own build genuinely differs,
so the pointer is not transitional: no shared script exists for it to stand in for, which is the
condition that retired § 9's `script`.

**`teardown` is the one step the procedure runs rather than names**, as a command stated whole:
a removal happens where no role is reading steps. What runs it, and when, is
[below](#the-teardown-a-removal-runs-first). **`resource_up` is a reading and not a step**: it
answers whether anything a tree started [is still up](#the-resource-a-tree-started-and-the-removal-it-holds).
**`resources_running` is the same reading turned round**: it starts from the resources, so it finds
one whose tree is [already gone](#a-resource-whose-tree-is-gone), and `resource_stop` is the one
step taken on what it finds. **`resource_left` reads what the stack leaves once it is stopped**, its
volumes and its images among it, and [what becomes of each](#what-a-stopped-stack-leaves) is
`resource_remove`'s and `resource_kept`'s to state.

**`mechanics` is steps and never a location, and `tree_dir` is the location.** A path is not a
step: a project with nothing to install and nothing to tear down still has to say where its trees
are cut.

### Where the work happens

**`kind` says whether a second tree can exist; `work_in_shared_checkout` says whether the shared
one is ever worked in.** Two questions, and a project that cuts trees may answer the second either
way ([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#where-the-work-happens)). Under `kind: in_place` the question does not arise, the key is `null`, and
§6's derivation is the whole of that mode's dirty-tree behaviour.

⛔ **A branch already checked out somewhere is worked in where it is, and never checked out a
second time**, under either value. Git refuses a second checkout of a branch by name — a **stop**,
because the session holding the branch may be mid-task, and never something to route around with a
second path or a force flag.

`work_in_shared_checkout: never` then needs no routing: every item gets its own tree. `when_free`
routes by this table, read in order, first match wins:

| the shared checkout | then |
|---|---|
| holds this item's branch already | work in it, by the rule above |
| is on another item's branch, is dirty, or has another session live in it | take a tree |
| otherwise | work in it — no second tree |

A role on this route names this section and carries no copy of the table.

Under `kind: worktree`, the shared checkout is held at the call by
[§ 7](10-s7-carrier.md#a-commit-in-the-shared-checkout-with-no-claim-held-at-the-call).

**What this key routes is an item's work, and `never` is scoped to that.** A change
[§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop) exempts has no item, no claim and no tree
cut for it, so it is committed where its destination branch is checked out — the shared checkout in
the ordinary case. That is not this key being routed around: the hazard `never` guards against is a
shared checkout moved off a branch another session is mid-flight on, which needs a branch to switch
to.

### Where a tree is created, and how the session comes to be in it

**`tree_dir` states the directory trees are created under, and the leaf is
the item's own identifier followed by the title's slug** — `<identifier>-<slug>`, the branch name's
last segment. The directory is a project's fact — its trees may be nested under the skills root or
be siblings of the shared checkout — and the leaf is not: a tree belongs to one item, so deriving it
makes the whole path a function of the item.

⛔ **The directory goes one level under the agent harness's own managed root.** A harness that
moves a session's working directory holds that move to a location it manages: on `claude-code`,
the tool's own permission check answers *allow* for a path resolving under
`<checkout>/.claude/worktrees/` and *ask* for every other path, and the ask is returned before any
permission rule is read, so a project cannot clear it by configuring one
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)).
Three properties of that reading: the test is a **prefix** one, so a directory below the managed
root qualifies and the leaf need not sit at its top; the managed root must exist and **must not be
a symlink**, so pointing its name at a sibling directory does not work; and the prompt it raises
cannot be answered by a headless run, which turns an unattended pass into a stall rather than a
refusal.

One level under it, not at its top, because the harness cuts its own trees there: a tree a harness
cuts for a helper goes directly under the managed root, so a project whose own trees sat beside
them would have no location that tells the two apart;
[the work-tree reading below](#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it) is
keyed on this directory, and the discriminator may not be a name. ⛔ **The leaf is therefore at
exactly one level under `tree_dir`**, and a registered worktree at any other depth is no work tree
of this project's, whoever cut it.

The managed root is anchored on the primary checkout, not on the tree a session stands in, and a
session already standing in a tree is moved into no tree under that tree's own managed root.

⛔ **`tree_dir` is relative, and resolved against the main checkout everywhere on this route, never
against the tree a role is standing in.** The two anchors agree only there, and a carrier that
joined the value to the caller's tree would compose a path the harness will not enter. An absolute
value states one directory for every project that copies it, and two projects pointed at one tree
directory read each other's trees as their own. The role that cuts trees runs in the checkout,
while the carriers that sweep them routinely run inside one.

A relative tree path handed to the claim is resolved once, against the code root the claim is taken
in, and never against the directory the command runs from. The cut, the holder record and the brief
all read that one place, and the claim names the tree by its absolute path.

⚠️ The rule does not reach a project carrying several code roots. The managed root is resolved from
the repository owning the session's working directory, so entering a tree of one root from a
session standing in another resolves the wrong repository and the prompt returns. Nothing here can
move a session's permission root, so a project in that shape takes the prompt on the roots it
crosses.

**The identifier leads, and the ordering is part of the rule.** The `<identifier>-` prefix answers
*is this item already being worked* even across a title reworded between two starts, and a match on
it is a candidate and never an answer, on exactly the terms a match on
[a ref name](#the-branch-name-a-claim-is-taken-on) is; the slug is what makes a stack of trees
readable. Reversed to `<slug>-<identifier>` the directory is attributable to nothing, which is the
arm to assert.

**The slug is [the branch name's own derivation](#the-branch-name-a-claim-is-taken-on) and never
a second one applied here.** A leaf slugged by a role out of prose reopens what that subsection
closes. A reword between two starts is a second branch name before it is a second directory, and
the ref is where the refusal lands.

A branch carrying no work item derives no leaf and states its path instead: deriving from an absent
identifier would collect every such branch in one directory. The command for one is
[below](#a-change-with-no-issue-and-the-claim-it-takes).

So the directory is a second place one item collides with itself, after the ref. It is not a second
claim and nothing reads it as one — the ref arbitrates, per the next subsection — but it is why a
cut can fail *after* the ref was taken, the case the no-residue rule below is written for.

⛔ **Cutting a tree is not working in it. The session enters the tree, and nothing else enforces
`work_in_shared_checkout`.** A tree addressed by path from the shared checkout satisfies every call
that takes a root explicitly and none of the tools that do not take one — those write wherever the
session is standing, which is the checkout the key forbade.

⛔ **A run that cannot enter the tree it cut is a stop.** Entering is the harness's own operation
and this surface carries no key for it; the procedure requires that it happen before
the first write.

⛔ **Leaving is the counterpart of entering, on the same terms: the harness's operation, no key
here, and required before the tree is removed.** A session cannot remove the tree it is standing in
and leave anything behind that still works — the removal either fails or succeeds into a session
whose working directory no longer exists. The role that releases a tree is the role standing in it,
so without the exit the release cannot be performed. The ordering is **leave, then remove**, and it
is the procedure's, not a project's.

**A removal asked for from at or below the tree is refused rather than attempted**, and the
refusal names the tree and says that leaving clears it. This is the reading the claim's liveness
arm performs one subsection down — a process at or below a tree — and the only half of this rule a
carrier can enforce; the ordering above is text.

**The reading is taken twice, on the caller and on everyone else, and a tree a *different* live
session occupies is refused too.** A reading of this process cannot see a sibling, and a reading of
every process cannot tell the caller apart from one, so a carrier holding only the second would
refuse itself forever.

***Another session* is the unit, never another process.** A run's own helpers inherit its
working directory and outlive its use of the tree, so counting every process holding that directory
keeps trees nobody is working in.
The override
is not the answer: the one reserved for destroying another run's work, spent on a tree nobody is
in, stops meaning anything. What separates a session from a helper is identity, not behaviour — the
directory, their only tie, cannot tell them apart — and a list of process names is not identity: a
helper belongs to whichever harness ships it, so naming one would put a project's value in shared
code, which the carrier sweep refuses in any case. Their refusals differ because their remedies do:
nothing the caller can do clears its own occupancy except leaving, while a sibling's is a
person's call — so an override covers the second and may not cover the first, and what an override
costs here is named in the refusal, a tree being the only copy of everything in it that version
control does not track. ⚠️ Where the machine cannot be asked at all the removal is refused:
unreadable is not idle, and reading it as idle removes the tree it could not clear.

**A tree the harness cut for a helper is not a work tree at all.** Read as one, a finished helper's
tree is removed as though it were the item's, and a live helper's instead demands the override this
section reserves for breaking another session's work.

The test is the configured directory and not a name, for the reason the process case gives. What is
structural is each model's own answer to *where a work tree is*: the main checkout is the work tree
under `in_place`, and under `worktree` it is a tree at **`tree_dir`, one level under it and no
deeper** — the directory this project states, and the leaf
[the subsection above](#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it) derives. A
registered worktree anywhere else is neither of those in either model.

Nesting below the main checkout is not the test, and is wrong in both directions. The managed root
a session can be moved into without a prompt is *inside* the checkout, so a nesting test answers
*not a work tree* for every tree of a project that configured it, and *a work tree* for a worktree
somebody cut by hand beside the checkout.

Where a caller has no configured directory to hand, the nesting reading is the fallback and says
so; it is weaker in both directions, and kept so that such a caller gets an answer instead of an
empty one. No role on this route is such a caller: every one of them has the configuration it was
resolved from.

Where the session cannot leave, the skip is correct and the tree is somebody else's to remove. A
session that was pinned to a tree when it was launched has no exit to perform; what distinguishes
the two cases is whether an exit operation is available at all, not the tree. **Such a run
reports the tree as left to remove, with its path.**

### What a session standing in a tree can run

**A harness that pins a session to its tree holds every shell command that session runs to being
verifiably inside it, and a command it cannot verify is refused whole.** Procedure with no key, for
the same reason entering has none: the pinning is the harness's operation and what belongs here is
what the procedure asks of a role working under it
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#what-a-session-standing-in-a-tree-can-run)).

**The refusal is on verifiability, and never on risk or on complexity** — the one thing the refusal
itself claims. A pipeline, a `;` list, a conditional, a `for` loop, a glob, an arithmetic
expansion, a redirection out of the tree and a chain that `cd`s out of it each ran with every word
a literal, so a call's shape is not what refuses it: the rows below are. Text in the call that
would still expand and that the guard cannot resolve by reading it refuses, which is the first
three rows below.
What clears those three is taking the expansion away, not quoting as such: a substitution inside
single quotes ran and the same one inside double quotes did not, and a heredoc under a quoted
delimiter ran where a body with nothing expandable in it at all was refused under an unquoted one.
Expansion is one cause and not the predicate, which is the fourth row: `echo {"a"` is refused, and
the brace in it carries neither a comma nor a range for a shell to expand it over — so a construct
is not cleared by reasoning that the guard has nothing left in it to resolve. ⚠️ The predicate is
the harness's and unpublished, so a role acts on the table and not on a grammar inferred from it,
and a construct no row names is unmeasured, not permitted.

**A green run read out of a transcript is evidence about the session it was in and not about the
guard.** The rule is live only in a session standing in a tree — `diff <(echo a) <(echo b)` is
refused in a tree and runs unchanged outside one — so what a row rests on is the construct run alone
in a tree the session is pinned to.

| In a call | What was measured | What to write instead |
|---|---|---|
| A word the guard cannot resolve — a loop's own variable, a variable its snapshot does not hold, a `${VAR:-default}` | The call is refused whole. ⚠️ Two plain expansions in one session, one resolved and one refused, so no list of safe variable names is derivable from a run. An arithmetic expansion resolved and a glob resolved, so neither a `$` nor an expansion of any kind is itself the test | Resolve the value in a call of its own, then write the literal it resolved to |
| A substitution of any kind — `$(…)`, a backtick pair, `<(…)` | Refused whole, under the *too complex* wording, each measured alone. ⚠️ The same characters ran inside single quotes and were refused inside double ones, so this is a parse of what would expand rather than a match on the text | Run the inner command in a call of its own, then write the output it printed in as a literal |
| A heredoc whose delimiter is unquoted | Refused whole, under the same wording, with a body carrying nothing expandable in it at all — so it is the delimiter and not the content. ⚠️ `<<'EOF'` over a plain-text body ran, which is the arm that makes this the delimiter's rule rather than the heredoc's — and it clears the delimiter alone, since the next row is refused under a quoted one | Quote the delimiter and read the next row before concluding the call will run, or write the file through the harness's own file tools and pass its path |
| An unquoted `{` with a quote character anywhere after it — `{"a": 1}`, `echo {a "b"`, a body with a dict literal in it | Refused whole, under the same wording, with nothing in the call that would expand. ⚠️ It is the `{` that has to be unquoted and not the quote: `echo '{"a": 1}'` and `python3 -c 'print({"a": 1})'` ran, and so did a `{` with no quote after it (`echo x{y}z`, `print({a: 1})`) and a `}` with one (`echo }"a"`). ⚠️ Neither adjacency nor a closing brace is required — `echo {a "b"` and `echo {"a"` are each refused — and a quoted heredoc delimiter is no shelter: `print({"a"})` under `<<'PY'` is refused where `print("x{y}z")` under the same delimiter runs | Single-quote the word, or the whole program — `python3 -c '…'` — or write the program to a file through the harness's own file tools and run the file |
| A chain whose first command guards the rest — a backup before an overwrite, a fetch before a read | Refused or run whole, never in part; where it was refused the safeguard did not run either, measured as a backup that was missing when the restore came to need it | Two calls, and the first one's result read before the second is written |
| `git -C` naming anything but this tree | Refused by name, with its own wording, the shared checkout included — which inverts § 1's *name every root* for this one tool | Read the shared checkout from the code host, or through a script that takes a root rather than through git |
| The word `eval` anywhere in it — a search pattern or a directory name included | Refused as a string run through eval, with its own wording: a `grep` whose pattern is that word is enough, and so is the word alone inside single quotes — which is a match on the text, the opposite of the substitution row above | Name the pattern or the path another way, or read the file rather than searching it |
| A working directory that resolved outside the tree | Refused — what a session's calls become once its tree is gone from under it. ⛔ A command naming no root may run in the shared checkout instead, which is the worse of the two outcomes and the reason § 1's rule is not dropped to get past this one | Enter a tree again; where there is none to enter, the work belongs to a session that is in one |
| The same call again, in another shape or in the same one | Nothing. A refused call re-run verbatim in a pinned tree refused identically, and the same call ran unchanged in a session standing in no tree — so neither a reword nor a retry is what changes the answer | Split the call at the construct, or replace it; and never read a green run taken outside a tree as evidence about one taken inside |

**Read the clause before *Refusing to run it* and nothing after it.** Three wordings were
measured — *too complex to verify that it stays inside the worktree*, *runs a string through eval*,
and *redirects git to the shared checkout via `-C`* — and all three close with the same two
sentences, which name a git operation and a redirect whatever it was that refused. ⚠️ Reading that
suffix as the diagnosis repairs the wrong thing: `echo $(echo hi)` is refused with it and carries
neither.

The cheapest call is one plain command whose every word is a literal, and the harness's own file
tools are held by none of this — a file written, read or edited through them is reached whatever
the guard would have made of the equivalent shell command.

⛔ **A program handed to an interpreter goes inside single quotes or into a file, and never into the
call as bare text.** Python pairs a brace with a quote in every dict literal, every set and every
f-string, so an inline script meets the fourth row whatever its heredoc delimiter is quoted as.
`python3 -c '…'` is reached where the program carries no single quote of its own; where it does, or
where it is long enough to want lines of its own, it is written through the file tools and run as
`python3 <path>`.

### What entering a tree does to the agents a session dispatched

**The pinning reaches every agent the session dispatched, and it reaches them at the moment of the
entry, wherever they were started.** From the entry on, every shell call such an agent makes from
outside the tree is refused as resolving outside it
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched)).
An agent holding no shell tool loses nothing, since the file tools are held by none of the table
above.

⛔ **So no session enters a tree silently over an agent it dispatched that is still running with a
shell.** Before the entry, the entering role reads whether any is running, and where one is it
either waits for the agent's completion notification or stops it and names in the reply what the
agent leaves unfinished. Entering over it is not a third answer. The reading is a carrier's and not
the role's memory: `scripts/entering.py`, matched before the tool that enters a tree, reads the
session's own transcript and refuses the entry while it names one.

| what the transcript holds | what the carrier reads |
|---|---|
| an agent dispatched with a result marking it launched in the background | running. ⛔ The result's structured half decides wherever the harness wrote one, since a foreground agent's report can quote the launch sentence |
| a dispatch whose result is not in the transcript yet | running: one issued in the same turn as the entry, or not yet written, is unknown, and unknown is not idle |
| a task notification the harness delivered, naming that launch or that agent, with any status | stopped. `completed`, `failed` and `killed` were each read out of a session store, and a stopped agent holds no shell whichever it was. ⛔ A notification quoted in a file the session read or in a brief it wrote is a copy, and clears nothing |
| a stop the session issued for that agent | stopped, whether or not the agent was still there: an agent a resumed session's earlier process took with it never notifies, and stopping it is how the entry is cleared |
| a message sent to a stopped agent after its notification | running again: the harness resumes the agent that receives one |
| the same call or the same result written to the transcript twice | read once, the first result deciding — measured live as one agent named twice |
| an agent whose type resolves to a definition whose `tools:` names no shell tool | nothing to lose, and not counted |
| an agent whose type resolves to no definition, or to one naming no `tools:` at all | counted: unknown is not shell-less, and a definition naming none inherits the shell |
| a transcript that cannot be read | the entry refused, on the terms of a removal whose machine cannot be asked: unreadable is not idle |

⛔ **A role dispatching an agent while it stands in a tree hands it that tree as its working
directory, and the brief says so.** An agent works from the directory the brief names, by absolute
path, and a brief naming none leaves it to resolve one for itself. ⛔ Where this plugin composes the
briefs, the plan every brief is written from names the tree, and the carrier refuses a plan whose
tree is not the root it is kept against, which is the tree the dispatching role stands in. That is
[§ 47](50-s47-an-items-research-and-the-read-only.md#what-a-brief-carries)'s plan for the research workers, the one shell-holding agent this
plugin dispatches.

⛔ **A role dispatching from the shared checkout before any tree exists is dispatching agents an
entry will cut.** Where its own route enters a tree next, it waits for them before the entry, which
the carrier holds, and the brief it hands each one says that a shell call refused as resolving
outside a tree is this cause and not a finding about the work: the agent reports it as that and
stops, rather than reporting the work as broken or retrying in another shape.

### The claim on a work item

**The claim is the branch, and *publishing the ref* is what makes it a claim rather than a local
fact.** Starting an item pushes the integration branch's tip to the item's branch name, and the
claim is taken only where that push **created** the ref. Procedure with no key, as § 6's authorship
rule is: a claim a project can configure away is two sessions on one item.

The test-and-set has two arms, and neither one covers both orders:

| the order | what refuses the second session |
|---|---|
| the ref already existed when this session connected | the push **created no ref** — it is reported as up to date, exit zero, and no lease is consulted because no update is attempted |
| the ref appeared after this session read the refs and before it wrote | a lease requiring the ref **not to exist**, which the receiving end refuses the create against |

The first is the common order: two sessions claiming one item push the *same* integration tip,
so the push git declines to send is the one that would have collided. ⚠️ A probe that pushes
a different sha to an existing ref exercises only the second arm and passes, proving nothing of
the first.

**Why the ref and nothing on the work item.** The claim has to be a test-and-set, and every carrier
the item itself offers is read-then-write: two sessions both read *free*, both write, and
the second write wins in silence. Three of them also fail for another reason: § 4.2's `in_flight`
role is absent on the cheapest real tracker and unwritable wherever the configured writer is not
`procedure`, § 3's `policy` may bar a branch name from ever reaching an item, and `assign` says
*taken* without saying by whom wherever every session authenticates as one user.

⛔ **The carrier that takes the claim writes the assignee after it, and the write is outside the
claim.** A write left to the session is a write a session skips, and then the tracker shows a held
item as unstarted
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#the-claim-on-a-work-item)).
The identity is § 27's answer for the role the gate's `assignee_matches_role` names, or
for a role the start states, and the identity the tracker authenticates as wherever that lookup
stops. Where `assign` is unavailable or the write fails, the claim stands and the carrier says so;
it never releases a claim over an assignee, and nothing reads the assignee as the claim.

⛔ **The same carrier then advances the item to § 4.2's `in_flight` role, and that write is outside
the claim too.** An assignee says who took an item and no status says it is under way, so a board
read by status showed claimed work as unstarted from the claim to the merge, and an ordering that
offers every `initial` item kept offering it. The advance is asked
for by role through the port, so [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s answers
are its answers, each reported as the port gave it. The carrier's `status:` line says which status
the item moved to, or that it did not move and why, and the claim stands either way. Nothing reads
the status as the claim.

⛔ **The advance is made only over an item the carrier itself read short of `in_flight`.** A claim
can be taken on an item that already stands past that role — a second change under an item whose
first one landed — and writing `in_flight` over it is a step backwards inside an advance, which
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) lets nothing perform. So the item's role is read where it
is acted on, by that section's rule: an item at or past `in_flight` is left where it stands, and so
is one whose role could not be read.

⛔ **A claim that was refused or given back moves nothing**, the advance being asked for only over
a claim that is taken. **A claim released with its work unlanded asks for a step back on
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s `claim_released` trigger**, and only that section's
ruling performs one: where the project rules no edge for it the ask is refused, the item stays in
the status the claim advanced it to, and the release says so. ⚠️ An item left there fails a gate
that requires the starting status, so a project that maps `in_flight` and wants a released item
takeable again rules the edge — and its assignee still holds a later take until a person answers
it ([below](#what-the-tracker-says-before-a-claim-is-taken)). The ask is made only over an item read in `in_flight` at the
release: one a person closed, dropped or moved on while it was claimed is not where the claim put
it, and is left alone. A release whose work landed asks for nothing, the item's move being the
merge's, and so does one that keeps the ref, whose claim still stands. That reading asks nothing
about who occupies the tree: the releasing session's own lease reads live whatever landed. A
landing that could not be read is not an unlanded one, and no step back is asked on it.

⛔ **The ref is claimed before the tree is cut, and a failure after it is claimed releases it.** The
ref is the only half another machine can see, so it is the half that arbitrates; the local cut is an
atomic test-and-set too, but only against this machine. A refused start leaves no ref, no branch and
no tree. A holder, a base or a mark that could not be recorded is such a failure
([below](#the-session-holding-a-claim)). What could not be given back is named in the refusal, with
the command that clears it.

**A refusal names who holds the claim and since when, and names whichever of the two it
could not establish** — § 11's rule for a report. The ref itself carries neither, so both are read
from the host's own record of the ref being created. Where the host has no such record, or is not
reachable, the refusal still stands: the ref exists, which is the whole of what the claim asserts,
and the unestablished half is stated.

**Release is on the item's own exit, not on a call's.** A claim is long-lived by construction — it
spans every call the item takes — so the exit paths an `exclusive_resources` lease is released on do
not apply to it, and a claim wired to them would release itself mid-item. A claim released on the
happy path alone leaks, so it is released where the item leaves — the branch landing, or the work
being abandoned — and every other exit is covered by being **detectable**:

| the ref | the reading |
|---|---|
| carries commits of its own **and** differs from the integration branch in nothing | **landed** — the claim is spent |
| the host records a merged pull request for it | **landed** |
| is checked out in a tree on this machine with a live process **at or below** it | **live** |
| is checked out in a tree whose recorded holder refreshed its lease within the bound, with no ended mark ([The session holding a claim](#the-session-holding-a-claim)) | **live** |
| the host records an open pull request for it | **live** |
| carries commits of its own | **live** |
| none of the above, **and** its own creation is inside the stated cut window | **provisional** — read it again |
| none of the above | **orphaned-candidate** — the person's own, on an item [§ 7 routes to the person](10-s7-carrier.md#an-item-routed-to-the-person) |

⛔ **Landed needs both halves: that the ref carried work, and that the work is now in the integration
branch.** Ancestry is not the landed test: a ref just claimed points at the integration tip, so it
is an ancestor too, and reading ancestry as *landed* makes every fresh claim read as spent and
releasable by anyone. The second half is read from **content**, because ancestry is trustworthy in
one direction only: a true answer proves work landed, a false one proves nothing, since a squash or
a rebase writes new commits and the old hashes become unreachable. Which of the three methods a
project lands by is stated — [§ 2 → How a pull request lands](05-s2-code-host.md#how-a-pull-request-lands) — and this
test does not read it: the method is a project's convention, not a guarantee about a given ref, so a
reading keyed on it would be wrong about the first ref somebody merges by hand.

**The two rows read from the host's pull requests are keyed on a branch *name*, and a name
outlives the ref that wore it — so a merged pull request lands a ref only where the ref already
existed when it merged.** Otherwise a fresh ref reads as **landed** on a pull request that merged
against an earlier ref of the same name. Of the two
misreadings a reused name can produce this is the dangerous one, because *landed* says the claim is
spent and that releasing it needs no override. Where the ref's own creation cannot be read the arm
declines: an unreadable creation is not evidence that the ref predates the merge, and declining
costs a reading of *live*, which refuses a start and asks for an override to release.

The window is between the publish and the cut: once the tree exists the occupied-tree arm answers
first.

So the last row is the weakest and is read last. Reading it first makes every squash-merged claim
live forever, and then the ordinary cleanup after a merge has to use the override reserved for
breaking somebody else's work, which empties the override of its meaning.

**A landed claim is neither live nor orphaned.** It is finished: releasing it is bookkeeping and
needs no override and no asking. ⛔ **So the release's test is *landed or held here*, never *live***
— an orphaned candidate is a claim somebody may be a minute into, and a release keyed on liveness
deletes it in silence, which is the two-sessions-on-one-item failure arriving through the other end.
The residue is a claim squash-merged **and** then built on top of, which matches no row above except
the weakest and so reads as live without the host's record to settle it — erring towards refusing a
start, not towards taking a held claim.

**And *held here* has two answers, the second being a tree the caller names read against the branch
*and* against the repository.** The first is the work-tree resolution
[above](#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it), keyed on the configured
directory. A named tree is evidence only once it is read: on its own it could name anything, while a
directory whose checked-out branch *is* this one, in *this* repository, says the claim is held
on this machine wherever that directory sits. Both halves are read because a branch namespace is per
repository and a name is only a string, and a claim read as *held here* off another repository's
branch is released with no override at all. A project whose trees were cut under an older
`tree_dir` needs this arm: such a tree answers
neither reading, so without it the ordinary release of one's own unlanded claim spends the override
reserved for breaking somebody else's work.

**A ref the host no longer carries is a free claim and still has a landed reading.** *Is this item
claimed* is answered by the ref existing, and *has this work landed* is answered from the branch
on this machine where the published ref is gone. Under [§ 2's `delete_branch:
host`](05-s2-code-host.md#how-a-pull-request-lands) the host deletes the ref on merge, so every landed branch reaches
that state, and a reading answering *nothing could be established* would make the sweep over landed
trees a no-op on exactly the projects whose refs are tidied up for them. It is the same test on the
same integration branch, handed the commit this machine has instead of the one the host no longer
carries, and the commit the reading was taken on is reported so a consumer can compare a tree
against it.

**At or below the tree, never equal to it.** A session's working directory is routinely a
subdirectory of its tree, so a test matching the tree's own path alone answers *nobody there* for a
claim somebody is actively working. The directory compared is the caller's to state: a carrier
acting for a session rather than for itself is handed that session's directory, because a hook runs
in a process of its own and the directory that must not be removed is the session's. The arm has
**three** answers: where the machine's open-file table cannot be read at all, the reading is
*unestablished* and not *idle*, and the wrong one of them is what lets a claim be taken.

⛔ **An orphaned candidate is reported and never broken automatically.** A session that died holds
the same ref as one that is about to commit into it, and the two are indistinguishable from outside,
so the sweep that finds one states both readings and asks. That binds the release too: releasing a
claim that is live and held in no tree here is refused, and a person overriding the refusal is the
only thing that breaks it. A release that deletes whatever ref it is pointed at *is* the automatic
breaker this rule forbids.

**The orphaned row has a window in front of it, because every arm above it declines for timing
rather than for state.** A start publishes its ref and *then* cuts its tree, so across that interval
the ref has no tree, no pull request and no commits of its own, and the orphaned row fires on every
claim that is seconds old. It is the
publish-to-cut window the landed arm above names.

**So the reading inside that window is *provisional*, and its remedy is to read it again rather
than to ask.** An orphaned candidate is a person's call because the died session and the
about-to-commit session are genuinely indistinguishable; a provisional one is distinguishable by
**waiting**, so handing it to a person hands over a question that answers itself. Wherever
`branch_model.parallel_trees` is true this is the ordinary case: two starts a minute apart each read
the other as orphaned.

The reading names the ref's own age and not only the bound: how close to the bound a ref is decides
whether reading it again is worth doing at all.

**The window's bound is stated, and it is not a key here.** It bounds the carrier's own interval
between publishing a ref and cutting the tree — the item post-check's reads of the host, and then
the cut — so it is a property of the carrier rather than of any project, stated beside the slug's
own bound for the same reason. The asymmetry picks the value: too long delays escalating a claim
whose session really did die mid-cut, which costs one re-read, and too short escalates a live
sibling to a person, the failure the cut window's measurement records. So it is set long.

Where the ref's own creation cannot be read, the window arm declines and the reading stays
orphaned-candidate: an unreadable creation time is not evidence that a ref is fresh, and declining
costs the ask the window would have avoided — the safe direction, the one the landed arm takes for
the same missing half.

⛔ **A provisional reading changes nothing about what may be released.** The release's test is
*landed or held here* and provisional is neither, so a provisional claim is refused exactly as an
orphaned one is; the reading decides which question to put to a person, never which refs may be
deleted.

**The integration branch a claim is cut from is derived, not configured.** No key names it. Where
the item carries a value for a grouping that states a `ref_prefix`
([§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)), it is the ref that prefix composes
from that value — the one composition, which
[§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `grouping_ref_exists` confirms exists — read
at the remote's tip, never at a local branch of that name. Otherwise it is the remote's default.
The starting role hands over the value and never the ref, and the finishing role opens the pull
request against the branch the same derivation answers, passing the claim's branch: a base it was
cut from that differs from the derivation now is a stop naming both. Where the composed ref cannot
be read from the remote, the claim is refused naming it, never cut from the default in its place;
where the default cannot be read, the role is told by name. ⚠️ A claim cut from the wrong base
reads as a successful start. Under `ref_absent: default` a remote that answered and holds no such
head sends the claim to the default, its line naming the ref it looked for, so one version stays on
its branch while the next lands on the default; whether a value has a branch is the remote's fact,
never a list that could disagree with it.

**Every reading of a tree's base is taken against the branch its claim was cut from, and the claim
records that branch.** A change opened against a grouping's branch lands there and never on the
default. Three readings of a claim take it: whether the claim has landed, whether the branch has
[fallen behind](10-s7-carrier.md#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at),
and whether the branch's upstream is the base, which makes a bare push a write to the base. Against
the default, the first keeps the claim live and its tree for ever, the second brings in a branch
the work never meets, and the third misses an upstream writing to the grouping's branch. A reader
of a tree is handed no item, so the start records the branch the derivation returned beside the
claim's local branch, and all three read that record through one derivation. It is written only
where the grouping composed the base, and lives and dies with the local branch; a claim with none
reads against the default. ⛔ **Where the recorded branch cannot be read from the remote, the
reading is unestablished**, never taken against a stale tracking ref or the default: a landed
reading reads as not landed, which keeps the tree, and the other two say which branch went unread.

Two checks find their base by the same derivation where no event states one: the end-to-end
register's and the documents budget's. They read that branch as the checkout last fetched it.

**The absent case is derived, not configured.** A code root with no remote cannot publish a ref, so
the claim is local-only there and the role says so; the claim still holds against every session on
that machine. That is the one configuration in which two machines could claim one item, and nothing
guards it: nothing can arbitrate between two machines that share no remote.

**The predicate that reads this is one statement, not two.** § 5's `claim_free` asks whether the ref
is taken; `assignee_matches_role` asks whether the person on the item is the one the role acts for —
different questions on different stores, so a gate configuring both is not asking one thing twice.

#### What the tracker says before a claim is taken

⛔ **Before the ref is published, the carrier reads the item's status and its assignees through
the port, whatever `readiness` lists.** The ref sees only another session of this procedure. A
person who assigns themselves, or moves the item to a status past the first by hand, publishes no
ref, and a claim that read only refs took the item over in silence. This reading does not make the
tracker the claim. It only stops a take the ref cannot see,
and nothing reads the status or the assignee as the claim.

The reading is taken once no ref claims the item, and it holds the take in four cases:

| what the tracker answers | what the carrier says |
|---|---|
| a status mapped to `in_flight`, or to any role after it in § 4.2's order where no change under the item has landed | held: the item reads as under way, or as further on, with no ref claiming it. An item past `in_flight` with a landed change under it is the second change the advance above already provides for, and is not held |
| an assignee other than the identity the claim would write | held: the item is somebody else's, named |
| an assignee equal to that identity, with no ref claiming it, and a status past `initial` or one not read | held: a possible orphan or an item started by hand — every session may authenticate as one account, so this is never read as free |
| a status or an assignee that could not be read | held: the reading is named **unread**, never as free |

⛔ **An item read in a status mapped to `initial`, assigned to the identity the claim would write
and to nobody else, is not held.** A tracker that assigns a new item to whoever filed it, or a
filing role that does, makes every item the person running the loop filed read this way, so the
assignee is no evidence of work under way: the status says nobody has started it. The take
proceeds with no take-over, nothing is written as the assignee, and the `assignee:` line says the
item already read as this claim's own. A co-assignee besides that identity is the second row, and a
project that maps no status to a role has no `initial` to read, so the third row holds there.

The identity the claim would write is § 27's answer where it gives a handle, and otherwise
`read_identity`'s answer for the authenticated identity. Where neither can be read, an assignee is
reported held without saying whose. A project that maps no status to a role has no status to read,
and the carrier says so instead of holding the take on it. Where a ref of the very name this start
derives is already live, the reading is not taken: the push refuses on that ref, which is the true
answer.

⚠️ **A release does not clear the assignee the claim wrote.** An item given back unlanded therefore
still names this identity with no ref claiming it. Where the item stands in `initial` again — the
take advanced nothing because no status maps `in_flight`, or the project rules the
`claim_released` edge and the release stepped it back — a later take reads it as unstarted and
already this claim's own, and takes it. Where the status stays where the take advanced it, a later
take reads a possible orphan: skipped when the ordering picked it, and put to the person when it was
named, whose take-over answers it.

⛔ **A held take is a refusal, and how the item was chosen decides what follows it**, exactly as for
a ref that is taken: an item the ordering picked is skipped and named, and an item named on the
invocation is put to the person. Where the person says to take it over, the take is run again with
their answer — keep the existing assignee beside this one, or replace it. The `assignee:` line says
which was done. ⛔ Taking an item over is a person's answer and is never the carrier's default.

### The session holding a claim

The ref says an item is claimed; it does not say **by which session**, and two sessions in one
checkout read the same ref, the same trees and the same per-item stores. Measured 2026-12-20: a
session whose take was refused compared the winner's ref and tree times with its own calls, read
the claim as its own, entered the winner's tree, and the two sessions overwrote each other's
research, ledger and QA record and split one goal-return budget. So the claim records its holder,
and every check on a claimed item reads it.

**The record.** `take` writes the taking session into the claimed tree's own metadata directory
(`mjolnir-holder.json`: the session, when it was taken, its lease, an ended mark, and a hand-over
mark where its holder gave the claim up), so it lives and dies with the tree; the main checkout is
no item's tree and takes none. The session is the hook payload's `session_id` in a hook and
`CLAUDE_CODE_SESSION_ID` in a shell, measured 2026-12-21 to carry the same value, and a dispatched
agent's shell measured to carry its parent's — so a planner or a worker acts as the session that
dispatched it, never as a second session. ⚠️ A § 50 leg run as a workflow agent, and a window
cleared in place, are unmeasured: a leg carrying an id of its own is refused its writes as another
session's, and a cleared window that ends its session takes the claim over by the end mark below. A
take by a session with no readable identity records no holder, and its claim is read as every claim
was before the record existed; what that session already holds is unread, and its take says so. ⛔ A
session with an identity whose record could not be written is refused instead, with exit 1, since
nothing can adopt or hand over a claim that carries no record. Its ref, tree and branch are given
back, and the refusal names the reason found. It never says that the item is taken.

**The claim's own record is a second file there**, `mjolnir-claim.json`: the branch, the item, that
there is none or that it was not read, and when it was taken. Every take writes it once the tree is
cut, before the holder record, and gives the cut back where it cannot be written. It names no
session and is no holder. It says that the tree was claimed where no holder could be recorded, which
is what [§ 7](10-s7-carrier.md#a-commit-in-a-worktree-made-by-hand-with-no-claim-recorded-for-it)
tells a claimed tree from a hand-made one by, and it says which item the claim is on, so that no
name is read for one. A claim taken before this record existed has none and is read by its names.

**What the session took is kept beside it**, one file a session in the clone's common git directory
(`mjolnir/sessions/`), since the holder record is gone with the tree and what a session landed is
asked after that. Taking a claim writes the item, the branch and the tree; taking one over moves the
entry to the session that did; a release whose work was read as unlanded drops it. The state is
derived at the read and written nowhere: *held* while the tree's record names the session, *landed*
once the tree is gone, and nothing where the record names another session or this one handed the
claim over. ⚠️ A landing nobody could read counts as one.

**What reads it.** One verdict, keyed by the repository and the item rather than by the tree a call
names, answers each of these, and each refuses a session that does not hold the claim:

| the check | what it refuses |
|---|---|
| `take`'s refusal and `status` | nothing: they say the claim is **another session's**, never wording a session can read as its own — a refused push created no ref, so its refusal is never this session's claim, and a provisional reading is another session mid-start. The exception is an item this session itself holds, or landed with its ref still standing: the refusal says the claim is **this session's own** ([below](#an-item-in-flight-in-the-session-and-the-start-it-stops)) |
| entering the item's tree | another session's entry, by path or by name; the holder's passes |
| a shell, edit or write call reaching into the tree — standing in it, a word of a command naming a path in it, or a file path in it, a file not there yet included | another session's call, one that only reads included, while the claim is that session's: a shell `cd` and a path are the routes around the entry tool. Once the holder has ended or handed the claim over, a call that only reads passes and takes nothing, and one that goes back takes the claim over (below) |
| the per-item store writers — `research.py`, `practices.py keep`, `ledger.py`'s writes, `qa.py`'s writes, `product_documents.py`'s writes | another session's write, before anything is written |
| the Stop hook's goal-return count | another session's return: the budget is the claim's, not the item's |
| what holds found work to its item | a filing, or a question offering one, by the session that holds the item or landed it ([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)) |
| the liveness test | nothing: a lease refreshed within its bound reads **live** (the table above) |
| a start in a session holding an unfinished item | this session's own second item ([below](#an-item-in-flight-in-the-session-and-the-start-it-stops)) |

⛔ **A caller with no readable identity is refused** on a claim that names a session: an
unreadable identity is never the holder.

**The lease.** Every tool call the holding session makes refreshes its lease, on every record of
the repository it is standing in that names it, read off the repository's metadata directories
rather than off the tree the working directory is in: a session standing in its tree only through a
shell `cd` keeps its process at the main checkout, where no open-file reading finds it. ⛔ Nothing
is read off a store a process resolves from its environment: the shell that takes a claim and the
hook that refreshes its lease are handed different environments.
The bound is long (half an hour), because a lease older than it reads as a holder that may have
crashed, and a holder waiting on a person must not read so.

**When the holder ends.** The session's end marks every claim it holds as ended, and ⛔ **the next
session to go back to the tree — entering it, moving into it by a shell `cd`, editing or writing a
file in it, or writing one of its stores — takes the claim over and says so**, in a `took over:`
line its reply carries — but never on an entry refused for another reason, which takes nothing. Two
sessions meeting one ended mark are arbitrated by a compare-and-set: one takes it over, and the
other is refused. ⛔ The holder coming back under its own id clears its end mark and renews its
lease, so a resumed session is never taken over. A holder that recorded no end and whose lease is
stale **may have crashed**: it is refused like a live one and put to the person, and only on their
answer is it adopted (`holder.py adopt`), compared and set under the record's lock like every other
write to it.

⛔ **Reading a tree takes nothing over**, whether a role's status reading or a shell call does it,
and whether the call stands in the tree or names a path in it: a session reads every paused item
before the person has said which one to work on. A shell call only reads where every command in it
is on the guard's reviewed list, in the form it is given, and none of its output is redirected into
the tree. Any other call goes back to the tree: a command the list does not carry, a substitution, a
here-document and a call that cannot be parsed among them. So a call nobody reviewed takes over a
claim that was open to the session, rather than passing as a read.

**When the holder hands the claim over.** `holder.py hand-over --root <code-root> --item <the item>`
gives up one claim, and the published ref, the tree, the branch and the open change all stay as they
are, where a release removes the first three. ⛔ It is the holder's own act: a session the record
does not name as the holder is refused, whatever state the claim is in. The session's other claims
stay held, and the item is no longer in flight for it.

- The next session to go back to the tree takes the claim over with no question, though the first is
  still running.
- ⛔ The session that gave it up does not get it back by its next call. Its lease is not renewed,
  and its edits, store writes and shell calls that go back to the tree are refused. Its reads pass
  until another session holds the claim. It takes the claim back only by entering the tree again
  with the entry tool, or by `holder.py adopt`.
- It stops the agents it has working in the tree and leaves the tree at once: from the takeover on,
  every shell call standing there is refused as another session's.

### A change with no issue, and the claim it takes

⛔ **A change that has no issue behind it and gets a pull request is claimed like any other**, by the
same command with `--no-item`: a release's version change is one. A worktree made by hand records
nobody, and [§ 7](10-s7-carrier.md#a-commit-in-a-worktree-made-by-hand-with-no-claim-recorded-for-it)
refuses the commit in it. A change [§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop)
exempts from the loop takes no claim.

1. Claim it. The branch is published, the worktree is cut and the session is recorded as holder:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" take --no-item --repo-root <code-root> \
     --skills-root <skills-root> --branch <branch> --tree <path>
   ```

   `<path>` is a new directory straight under `branch_model.tree_dir`. The base is the remote's
   default. A change cut from a version's branch adds `--grouping-value "<the version>"`.
2. Enter the worktree with the harness's entry tool, on the path the claim printed, and work there.
3. Land it through the finishing role, which passes `--no-item` as well, and the same
   `--grouping-value` where the claim carried one.
4. Leave the worktree, then release the claim, which removes the worktree and the branch, here and
   on the remote:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" release --repo-root <code-root> \
     --skills-root <skills-root> --branch <branch> --tree-dir <tree-dir>
   ```

   Under [`delete_branch: never`](05-s2-code-host.md#how-a-pull-request-lands) it takes
   `--keep-ref` too, which leaves the branch on the remote.

`--no-item` is refused beside `--item`, and without `--branch` and `--tree`, since no name can be
derived. With it, this clone reads no number in the branch or the path as an issue: neither the next
start, nor a start on the issue of that number, nor the release, even once the worktree is gone. The
mark is kept beside the local branch and goes with it. ⚠️ Choose a name that does not open on a
number all the same. Another clone, the restoring role and the Stop hook read the branch name alone,
and so does the merge question, which refuses the change until its branch is renamed. Without the
flag a branch named `feature/8-x` is a claim on item 8, and a branch whose item cannot be read is
claimed with its item unread, never as a change with no issue.

The claim cannot take over a worktree or a branch that already exists. Edits made in a hand-made one
are carried into the new worktree, by the commands § 7's refusal prints.

### An item in flight in the session, and the start it stops

⛔ **A start in a session that already holds an unfinished item is declined before any ref is
published or tree cut**, whether it names another item or none. A start typed by mistake otherwise
adds a second claim and a second tree beside the unfinished work. The refusal names the item held,
its branch and its tree, and says how to go back to it; no other candidate is tried. It is
procedure with no key.

**In flight** means this session is recorded as the claim's holder, by the record above, and the
item has not ended. Another session's item is never in flight here. A claim this session took over
is, and the refusal names the session it came from. A tree still standing does not keep an item in
flight; it has ended where any one of these holds:

- its work landed, by the landed reading of [the claim](#the-claim-on-a-work-item), taken against
  the base's tip as the remote has it;
- its ref is gone from the remote;
- a merged pull request carries the tree's commit. This is read by the commit because the landed
  reading declines a merge once the ref's creation is older than the host's listing reaches.

⚠️ A landing nobody could read keeps the item in flight, and the refusal says it went unread.

`claim.py in-flight` answers it before an item is chosen, and `take` holds the same reading on
every item it is asked for:

| the answer | exit | what the start does |
|---|---|---|
| none | 0 | goes on, and says nothing of it, except a claim it names as having no issue behind it, which the reply carries |
| in flight | 1 | stops. Where the item named is the one held, the refusal says it is this session's own claim and points at resuming it |
| unread | 3 | goes on, and its reply says what went unread. ⛔ It is never said as *nothing in flight* |

*Unread* is a session with no readable identity, a damaged record of what the session took, or a
damaged holder record that no entry ties to this session, which may be another session's and so
never stops the start. A damaged holder record whose tree this session's own entry names is in
flight, and the refusal says the record could not be read. A claim that says it has no issue is
neither in flight nor unread: the answer names its branch and its tree beside whichever row holds.

**A grouping's run claims several items in one session** and is let through by its own mark
([§ 51](54-s51-a-groupings-contract-and-the-run-that.md#the-run-a-chain-of-workflows-split-at-every-ask)):
each of its takes carries `--grouping-run <the value>`, refused where the project runs no set, and
the claim leaves `branch.<name>.mjolnir-grouping-run` beside the recorded base. Only items the run
of the same value took are let through, so an unrelated unfinished item still stops the run.

⚠️ Two takes one session issues at the same moment both read nothing in flight, since the holder is
recorded once the tree is cut.

### An earlier version with no branch, and the start it stops

Under `ref_absent: default`, a value with no branch on the remote is cut from the default. ⛔
**Where an earlier open value of the same grouping has no branch either, the start stops before
the claim ref is published**: both versions' work would land on the default, and a cut of the
earlier one would carry the later one's changes. Earlier is the order `ordering.record.sequence`
states for that grouping, by
[§ 40](43-s40-the-record-a-projects-ordering-is-kept.md#40-the-record-a-projects-ordering-is-kept-in-and-what-brings-one-into-existence);
open is the tracker's listing, and where it went unread every earlier value in the order counts and
the stop says so. A branch that could not be read counts as absent.

Where the start chose the item with nothing named, no stop is reached: a plan whose claim would
meet it is not acted on, by
[§ 12](15-s12-ordering.md#the-plan-and-what-the-start-does-over-each-step). For an item the person
named, the stop names both values and offers them two choices: branch the earlier value now, by
[§ 34](37-s34-the-files-that-carry-a-version-and-what.md#a-version-kept-on-a-branch-of-its-own-and-its-fixes-brought-back)'s
branch step, or go on with both on the default, which the claim carrier takes as the person's
answer and never as a default. A project stating no order between values reads none, and the claim
line says so. Neither a grouping without a `ref_prefix` nor one under `ref_absent: refuse` is
reached, since neither cuts a version's claim from the default in place of its branch.

### A rules file over its ceiling, and the start it stops

⛔ **Where a rules file at the base's tip is over its ceiling, the start stops before the claim ref
is published**, by
[§ 38](41-s38-the-documents-a-project-holds-to-a.md#a-rules-file-over-its-ceiling-and-the-split-that-brings-it-back).
The refusal names the file, its size, the ceiling, the fewest sections whose move brings it back and
the route. It holds for every item, auto-picked or named, so the next candidate is not tried.

The tip is fetched from the remote and never taken from this checkout's own copy of the branch:
just after a split lands, the local copy still holds the long file and would refuse a start the
split has cured. A tip that could not be fetched is read locally and the claim's line says so. What
could not be read at all is said as unread and stops no start.

`claim.py take --rules-split` takes the one item that is admitted, the split. It is refused where no
rules file is over, so the flag starts no ordinary work. The claim leaves
`branch.<name>.mjolnir-rules-split` in the clone's git configuration beside the recorded base, where
every tree of the clone reads it and deleting the branch deletes it; the merge is held to it.

### The branch name a claim is taken on

The name is `(prefix, number, slug)` — the prefix a function of the item's type
([§ 4.1](07-s4-work-item-facets.md#41-type)), the number the item's own identifier, and the slug derived from its title.

**The identifier is the one the tracker's `item_number` answers for the item as handed**
([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)), read before the name, the tree and the
by-item lookup are derived. On a tracker whose identifier carries a project key, the number alone
and the key are one item, and derived apart they would be two refs that neither lookup matches, so
two sessions could each hold the item. An item the tracker refuses is a stop naming its refusal. A
tracker with no `item_number` leaves the item as handed, which is that operation's fallback.

**The derivation is performed by the carrier and is not a rule a role applies.** A slug described in
prose is followed differently by two readers, and the two names it gives one item each **create** a
ref, so the common arm of the test-and-set above never engages ([the
reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#the-branch-name-a-claim-is-taken-on)). Two
such names can differ in length where every character is mapped alike, so the bound and what it is
spent on are as much the rule as the character mapping is.

What the derivation does: normalise the title, lowercase it, replace every run of characters that
is neither a letter nor a number with one separator, and then **select whole words** up to a
stated bound — the language's function words and single characters dropped first, a word the title
repeats not carried twice, and the rest taken in the title's own order while the next one still
fits. A title that leaves nothing behind leaves the number standing alone rather than a trailing
separator.

**Words are selected and never cut.** A bound spent on characters ends a name on half a word, and
a name is read by a person deciding which of several trees is theirs. Two consequences: a title
whose **first** surviving word is longer than the bound keeps that word whole and overruns it, and a
reword that leaves a title's opening alone answers **one** leaf rather than two.

The function words are one language's and the bound is the rule's. A repository writing its items in
another language matches none of them, so only the single-character rule and the bound apply there —
a weaker derivation, not a broken one, the result still being a function of the string. **Neither
the list nor the bound is on this surface**: a per-project list would give two sessions reading two
configurations two spellings of one item's branch.

⛔ **Where `language.work_item` differs from `language.repo`, the name is `(prefix, number)` and
carries no slug**, and the tree's leaf is the number alone. A slug there would have to be a
translation of the title, never a transliteration
([§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)), and two sessions do not
translate alike: each derives its own name, each push creates a ref, and the common arm of the
test-and-set never engages. With the number alone, both racers publish one ref and the host's
create-or-fail decides. The carrier reads the two languages and drops the title itself, and says so
on a `slug:` line; a role hands over the title as the tracker holds it.

**The claim is resolved on the work item.** Every ref whose last segment names this item is read
three times — before the tracker reading, again immediately before the push, and after it — and the
readings above are applied to each. A ref that is neither landed nor this session's own refuses the
start at either of the first two reads. The second is there because the tracker reading is network
calls long: with it, the window between a session's last read and its push is one listing. A name
taken by hand can still differ, so the read after the push can find a sibling's ref.

⛔ **Every racer is made to see every ref, and then the first ref by name keeps the claim.** A
session that published waits a settle before its read after the push, so a sibling whose last read
came before this push has pushed by then. It waits whatever an earlier read would have found: a
session that saw one sibling and beat it would otherwise cut at once, and a third racer pushing
after it would keep its ref too. Seeing the same refs, the racers compute one winner, and only the
others give their refs back, each refusal naming the ref that kept it. A give-back the host refuses
is said as both refs standing, never as given back. With no remote the claim is the local branch,
which exists only once its tree is cut, so a contending branch there is a finished claim and
refuses the start whatever the names say.
The order is the name because both racers read it alike. Lock recipes order racing entries by a
creation the store assigns, but the host's record of a ref's creation is read by each racer at its
own moment — one may be refused for the rate limit or see it lag the push — it stamps whole seconds,
and a remote that is not the code host keeps none, so two racers ordering by it computed two
winners. ⚠️ What is left open is a sibling whose push lands more than the settle after its last
read: the earlier session has kept its ref by then, and two stand, which the item's status reads as
contested — a person's call.

**A session that gave its ref back reads the item once more**, and where the ref that kept the
claim is gone by then — it lost to a third ref, or it was released — it takes the item again, a
bounded number of times, rather than reporting it taken. Where the retakes are spent, the refusal
says no ref claims the item, never that it is taken. Without that, both sessions could give their
refs up and leave the item free while each reported it taken by the other, which is what two
sessions racing on one item measured.

**A ref whose name matches the item is a candidate and never an answer.** The item's number sits in
the name exactly as much after the work lands as before it, so a filter that stopped at the match
would hold the item for as long as the ref outlives the merge.

A read taken before the attempt is advisory. Asking about the item rather than about one name fixes
one way of missing, and an answer that genuinely was *free* and was overtaken before the push is the
other, which nothing asked beforehand can fix. ⛔ **The attempt is the authority**, and the
resolution above is part of it, not a thing a role does first.

### Which tree a verdict belongs to

**A verdict belongs to the tree that produced it, and a run states which tree that was.** A
local check run where another tree's build or service is bound answers about code this branch
does not contain — in the direction that passes.

So an unrun check is reported as unrun and a wrong-tree check is not run at all. By §2 an unrun
check is **no answer**; a check run against another tree's build reads as an answer and is not one,
the worse of the two. §2 bars reading absence as green, and this bars reading a signal as an answer
unless the tree it came from is named.

### Exclusive resources

A resource the trees cannot all help themselves to — a local service stack, a build daemon's slots,
a machine-wide lock. How many may be held at once is `cap`, and what holds a place is `subject`, so
neither "one" nor "a tree" is built into the facet. **Every key of an entry but `never_claims`,
`probe_prints`, `standing`, `grace`, `probe_timeout`, the `room` keys, `wait_up_to`,
`wait_holds_for`, `shared_as`, `probe_reaches` and the `background_` keys is stated and none of
them is defaulted**: each is a measurement of the resource, and a default here would be the
procedure describing somebody else's machine:

```yaml
branch_model:
  exclusive_resources:
      name:       "<what is held>"
      cap:        1
      subject:    tree | call
      claimed_by: "<a pattern searched for in the call, or a list of claiming commands>"
      never_claims: []           # the forms that claim nothing; may be left unwritten
      probe:      "<prints how many are held right now, or one line per holder>"
      probe_prints: count | holders   # may be left unwritten
      standing:   []             # patterns naming holders that never free; may be left unwritten
      grace:      60             # seconds; may be left unwritten
      probe_timeout: 5           # seconds; may be left unwritten
      room:       "<prints `room` or `no room` for one more holder>"   # may be left unwritten
      room_grace: 120            # seconds; beside `room` only
      room_timeout: 5            # seconds; beside `room` only, may be left unwritten
      wait_up_to: 300            # seconds, or null; may be left unwritten
      wait_holds_for: 30         # seconds; may be left unwritten
      background_end: process | probe | expiry   # may be left unwritten
      background_probe: "<prints `running` or `ended` for one call's work>"   # under `probe` only
      background_grace: 30       # seconds; under `probe` only
      shared_as:  "<a name several projects state>"   # may be left unwritten
      probe_reaches: project | machine   # beside `shared_as` and a probe only
      ttl:        1800
```

- **`name`** — what is held.
- **`cap`** — how many may be in flight at once, never assumed to be one: one project may state a
  cap of one for one resource and of two for another.
- **`subject`** — what holds a place: `tree`, where sessions in one tree share one place and trees
  queue against each other, or `call`, where each invocation holds and releases its own, identical
  commands included.
- **`claimed_by`** — what a call has to be for this resource to be at stake. A project fact, not a
  shape the procedure knows: a guard recognising a build tool or a launcher would be the toolkit
  branching on what the resource is. It decides whether a place is taken, never how many there
  are. Its two forms are below.
- **`never_claims`** — the forms of a claiming command that take no place. Refused beside a
  `claimed_by` that is one pattern, which reads no command to spare.
- **`probe`** — a command that prints what is held right now, the one question the procedure
  cannot answer about somebody else's resource. `null` is a stated absence, not a count of zero, and
  what each value leaves the arithmetic as is
  [§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)'s.
- **`probe_prints`** — `count`, one number on the first line and the unwritten value, or `holders`,
  one line per holder, counted by lines, so a refusal can say *what* holds a place.
- **`standing`** — patterns searched for in a holder's line, marking one that never frees by
  itself, which the wait then stops on as stated (§ 7). Only under `probe_prints: holders`.
- **`grace`** — the seconds after which the probe is taken to have seen a lease's holder, from one
  to that entry's `ttl`. Unwritten, every live lease is added to the probe's count.
- **`probe_timeout`** — the seconds the probe may run before its count is unestablished, at most
  eight, the guard's own budget being shared by every probe one call reaches and its other reads.
  Unwritten, the guard's own limit applies. It, `grace` and `probe_prints` are refused beside
  `probe: null`, there being nothing to qualify.
- **`room`** — a command that says whether there is room for one more holder, which a count of
  holders cannot. It is run whole from the skills root, told the place as `background_probe` is, and
  exits zero with a first line of `room` or `no room`; the lines under it are the project's own
  words, which a refusal carries. Anything else is not established. ⚠️ A pipeline exits as its last
  command does, so one whose first command failed can still exit zero. A wait under `subject: call`
  has no call yet, so there it is told an empty key. What it weighs, and in what unit, is the
  project's and reaches no key. Unwritten, the cap alone decides. What each answer does is [§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)'s.
  ⚠️ A tree whose lease has ended while its resource is still up is asked about again, and the key
  is what lets the command answer `room` for it.
- **`room_grace`** — the seconds after a holder is admitted before that answer is taken to show what
  it uses, from one to the entry's `ttl`. Until then nobody else is admitted on it. Stated beside
  `room` and never defaulted: too short, and two holders are admitted on one answer.
- **`room_timeout`** — the seconds that command may run, at most eight for `probe_timeout`'s reason;
  unwritten, the guard's own limit applies. It and `room_grace` are refused where `room` is not
  stated.

- **`wait_up_to`** — the seconds a role may wait for a place that is not free. `null`, and the key
  left unwritten, each say refuse. A wait for a resource the full local pass claims can end sooner,
  with its place in line given up, when the branch [conflicts with its
  base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does).
- **`wait_holds_for`** — the seconds a waiter's place is kept with nobody asking for it, in line or
  once its wait ended holding it. Stated, waits are served in arrival order (§ 7); unwritten, a wait
  holds nothing. From ten — below that a waiter loses its place between two of its own readings — to
  that entry's `ttl`, and refused where `wait_up_to` is not stated. Beside `room` the least is 25, a
  reading then running that command too.
- **`background_end`** — what establishes that work a call put in the background has ended. Unwritten
  is `expiry`: nothing is read and the lease counts until its `ttl`.
- **`background_probe`** — the command `probe` asks, run from the skills root with the place's key
  in `MJOLNIR_PLACE_KEY` — the tree's path, or under `subject: call` a digest that differs between
  two runs of one command — and the start of its command in `MJOLNIR_PLACE_COMMAND`. It exits zero
  printing `running` or `ended`; anything else is unestablished. Every place one reading asks about
  shares five seconds.
- **`background_grace`** — the seconds after a launch before that answer is read, from one to the
  entry's `ttl`. Both are stated under `probe` and refused elsewhere.
- **`shared_as`** — the name under which several projects on one machine hold one count and one
  line, in arrival order
  ([§ 7](10-s7-carrier.md#a-resource-several-projects-share-and-the-one-count-they-hold-it-to)).
  Unwritten, the resource is counted per repository. It is lower-case letters, digits, dots, dashes
  and underscores, since projects meet on its exact spelling, and two entries of one project may not
  state one name. Under it a stated `wait_up_to` requires `wait_holds_for`, one line needing every
  wait to have an arrival.
- **`probe_reaches`** — whose holders the probe counts: `machine`, every project's, or `project`,
  this one's only. Required beside `shared_as` wherever `probe` is a command, no reading of the
  probe's output telling the two apart, and refused elsewhere. ⚠️ Under `project`, and under
  `probe: null`, another project sees a holder only through its lease, so `ttl` has to cover the
  work and not the launch alone.
- **`ttl`** — the seconds a lease counts for before it expires, which bounds what one leaked lease
  costs. ⚠️ It is not a timeout on the work: nothing here stops anything.

**Written as a list, `claimed_by` is matched at each command position of a call and never against
its text**, so printing, searching for or echoing a claiming command takes no place. Where a command
stands, and how an entry's `command` and `args_match` are compared, are
[§ 19](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one)'s. An entry of either list carries
those two keys and no other: `command` is one word, and `args_match` is absent where the command
alone decides.

```yaml
branch_model:
  exclusive_resources:
      claimed_by:
        - command:    "<one word, the command at a command position>"
          args_match: "<what its arguments are matched on>"   # may be left unwritten
      never_claims:
        - command:    "<one word>"
          args_match: "<the arguments of a form that takes no place>"
```

- A call claims where any one position matches an entry of `claimed_by` and none of
  `never_claims`. A form that never claims spares the position it matches: a status call beside a
  build leaves the build claiming.
- ⚠️ A script that runs a claiming command claims nothing unless it is listed itself, its body
  being out of § 19's reach. Three are read without being listed, since the configuration names what
  they start: a call of `local_tests.py run` claims what the suites it starts claim
  ([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)),
  one of `scenarios.py run` what the end-to-end suites and the copy's own start claim
  ([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)),
  and one of `release_runs.py run` what the full suite claims
  ([§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)).

**Written as one pattern, it is searched for in the whole text of the call**, so a call that only
names the command takes a place too; the list is what does not over-match.

The probe is the third place a project's build tooling is encoded, and that is not an argument for
declaring the toolchain on this surface. The capacity rule, the spend guard's argument shape
([§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without))
and the deploy script (#13) each know which tools a project builds with, and none of the three is
derivable from a toolchain name, so a declared toolchain would be a fourth statement beside three
irreducible ones
([the reasons](../../../../docs/build-surface/08-the-toolchain-version-is-a-non-goal-and.md#the-toolchain-version-is-a-non-goal-and-the-boundary-is-where-that-is-stated)).

⛔ **A project with no exclusive resource runs no exclusivity check.** `[]` is the common case
and the procedure must not synthesise a lease for it.

**`parallel_trees: true` with `kind: in_place` is a misconfiguration**: one checkout cannot hold two
branches. It is stated separately from `kind` because the converse is not implied — a project may
cut a tree per item for isolation while never running two at once, and whether a second tree can be
live decides whether an exclusive resource is ever contended.

[§ 7 → A lease on an exclusive resource](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
states what happens *on* contention, how the count is read and what releases a place.

### What a role may do to what an exclusive resource covers

⛔ **A role does not stop, pause or start anything an exclusive resource covers, nor a holder its
`probe` leaves uncounted, except through a call the resource's `claimed_by` matches.** That call
takes a place, so the queue sees the act and the call's own release hands the place back; an act
taken any other way is one the count never saw, and the restart it leaves owed falls to whoever
comes next, outside the queue. A holder the probe leaves out on purpose — a standing stack the
claiming command hands over itself — is covered all the same: leaving it uncounted is what lets the
claiming call take it over, never a licence for any other call to.

⛔ **And a role does not take an act whose inverse
[§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)'s
`spend_guard.deny` denies it** — stopping what it is refused to start again, removing what it is
refused to recreate. The guard reads one call at a time, so it cannot see that the act in front of
it is half of a pair whose other half no role here may take; this rule is what holds the pair.

How a step the session is refused reaches the person is § 53's to state. Without the hand-over, a
session that stops a standing stack the probe leaves uncounted and is denied the restart leaves the
person to start it from their own shell, while another tree's claiming call may hold the place.

### The teardown a removal runs first

**Where `teardown` is stated, the release and the sweep each run it before removing a tree**, after
every reading that could keep that tree, the resource check below apart, and before the published
ref goes. So a tree those readings keep is never torn down, and a teardown that fails leaves the
claim whole. A project stating none has none run.

- **The tree it is for is `MJOLNIR_TREE`**, an absolute path in its environment. It runs at the
  repository's main checkout, whichever tree the removal was asked from, so a path in the command
  reads the same for every tree.
- **A nonzero exit keeps the tree**, and the report names the tree, the exit and the end of what
  the command printed. No override skips it: what clears it is the command succeeding.
- **It has to be repeatable.** It runs again wherever the removal after it failed, and on every
  later sweep of a tree it left standing. One stopped part way is started from the top.
- **Whatever it writes into the tree goes with the tree**, the files having been read before it
  ran. Who is working there is read again after it.
- ⚠️ A process the tree started that works inside the tree reads as another session, where it is
  not one of the run's own, and the tree is kept before the teardown is reached. Nothing on the
  machine tells the two apart. The override a release takes for an occupied tree reaches the
  teardown; the sweep has none.

**The release reads the key itself**, and `resource_up` and the keys on
[what a stack leaves](#what-a-stopped-stack-leaves) with it, from the configuration at the
skills root; no caller passes it. A configuration that does not resolve refuses the release, since
whether it states any of them is unknown; one that is absent, or that states no code root in
this repository, is named in what the release reports.

### The resource a tree started, and the removal it holds

**Where `resource_up` is stated, the release and the sweep each ask it before removing a tree**,
after the teardown and before the published ref goes. So it reads what the teardown left, and a tree
it keeps keeps its claim whole. A project stating none has none asked.

| what the command does | what the removal does |
|---|---|
| exits zero and prints nothing | goes ahead |
| exits zero and prints | keeps the tree, and names each line as a resource that is up |
| exits nonzero, cannot be started, or does not finish in `10` seconds | keeps the tree, and says the check was unanswered and why |

- **It is told the tree and run as the teardown above is**: `MJOLNIR_TREE`, at the main checkout.
- **Only what it prints to standard output is an answer.** A warning on the error stream is not a
  resource.
- ⚠️ **A pipeline exits as its last command does**, so one whose first command failed can print
  nothing and exit zero, which reads as down. A command written as one has to fail where its source
  does.
- **No override skips it.** What clears it is the resource being stopped, or the command being
  made to answer.
- **The sweep asks inside its own bound.** With less than a second of it left the check is not
  asked, which is the unanswered row.

### What a stopped stack leaves

**Where `resource_left` is stated, the release and the sweep each ask it before removing a tree**,
after the resource check above and before the published ref goes, so it reads a stack nothing of
which is running. It prints one line for each thing the tree's stack left on the machine: a volume,
an image, a database. A project stating none has none asked, and its removal is unchanged.

Each line takes the first row that holds:

| the line | what the removal does |
|---|---|
| matches an entry of `resource_kept` | leaves it, and says the entry's `why` |
| is one the person chose to keep, recorded for this tree | leaves it, and says the person's words |
| and no `resource_remove` is stated | leaves it, and says that nothing stated removes it |
| is printed for the main checkout or another registered tree too | leaves it, and names that tree |
| and the command went unanswered for one of those trees | leaves it, and says whose it is could not be read |
| none of the above | removes it with `resource_remove` |

- ⛔ **Comparing the trees is what protects another tree's data.** A line two trees print belongs to
  both, so a command that ignores the tree it is asked about has every line kept and removes
  nothing. An attempt's tree is the claim's own and is not asked. ⚠️ Another clone's trees are not
  registered here and are not asked either, so the command has to print what is this tree's alone.
- **Both commands are run as the teardown above is**: `MJOLNIR_TREE`, at the main checkout. The
  removal is also told the line, as printed, in `MJOLNIR_RESOURCE`.
- **The listing asked again is the verdict on a removal, never the exit.** A thing already gone
  counts as removed. One still printed keeps the tree and its claim, and the report says how the
  command ended, so `resource_remove` has to be repeatable.
- **An unanswered listing for the tree itself keeps the tree and its claim**, by the bounds and the
  rows of the resource check above, and so does a sweep whose time runs out part way. No override
  skips either.
- **`resource_kept` is the project's choice**: a list of `matches`, a regular expression searched
  for in the line, and `why`. A bare name would match one tree's and no other's, the name of what a
  tree leaves usually carrying the tree's.
- **The person's choice is recorded before the release**, by
  `claim.py keep --repo-root <code-root> --tree <tree> --resource <the line> --why <their words>`.
  It lives in the tree's own metadata, so it goes with the tree and binds no later one. A record
  that cannot be read keeps the tree. A line the listing does not print yet, the stack still
  running, is recorded and said so. Where the release does not find it either, it removes nothing
  this table's last row would have, since any of those lines may be the one meant.
- **`resource_remove` is refused without `resource_up`**: removing the data of a stack that may
  still be running is not a cleanup. Each of the three is read only under `kind: worktree`.
- **What became of each line is said**: in the release's report, and in the sweep's on the event
  that opens a session. A release that stops after a removal ran names it in its refusal.

```yaml
branch_model:
  resource_left: "<the command that prints what a tree's stopped stack left>"
  resource_remove: "<the command that removes one of them>"
  resource_kept:
    - { matches: "<an expression found in the printed line>", why: "<why this project keeps it>" }
```

What a role does where the key is unstated is
[§ Nothing is deferred](03-the-loop.md#nothing-is-deferred)'s: the leftovers of the item's own stack
are the session's to clear, never the person's.

### A resource whose tree is gone

**Where `resources_running` is stated, the sweep below asks it once, after the trees**, so a
resource left running by a tree that no longer exists is found: `resource_up` is asked about a tree,
and a removed tree is in no list of trees to ask about. A project stating none has none asked, and
its sweep is unchanged.

- **It prints one running resource per line: the tree's path, a tab, and the resource.** A relative
  path is read against the main checkout, where it runs. A line with no tab is named as unread,
  never guessed at.
- **A resource whose path is no longer there is named on the event that opens a session**, with
  the path and what became of it. It is asked after the removals, so a tree the same sweep removed
  counts as gone. ⚠️ A path that is still there is never gone, whatever repository it belongs
  to: a listing that reaches the whole machine names another clone's live work too.
- **A listing that fails, cannot be started or does not finish in `10` seconds is reported as
  unanswered**, never as nothing running.
- **Nothing is stopped unless `resource_stop` is stated.** Where it is, it runs once per resource
  found, at the main checkout, with the tree in `MJOLNIR_TREE` and the resource in
  `MJOLNIR_RESOURCE`. Only a path one level under `tree_dir` is stopped, that being where a
  tree this procedure cut sat; a gone path anywhere else is named and left. A stop that exited
  zero is read back: the listing is asked again, and a resource it still names is reported as
  still up. A stop that fails is reported with its exit and the end of what it printed.
- **The stop has to be repeatable.** Every session that opens runs the sweep, so two opening at
  once can each stop the same resource.
- **Each command runs inside the sweep's own bound**, and one there is no time left for is not
  started and is named as not run.

### The resource a merged change's tree holds

**Where `stop_on_merge` is stated, a merge the session makes stops what the merged change's tree
holds, and keeps the tree.** A session merges from inside the tree it is working in, and the rules
below keep that tree, so neither the teardown nor the resource check is reached: what the tree
started holds its ports and its place until the tree is released or swept. A second session's
claiming call is meanwhile refused or kept waiting on a resource whose change has landed.

```yaml
branch_model:
  stop_on_merge: true
```

- **It runs only after the host confirms the merge**, on the same event, the same grammar and the
  same read of the host's record as [`prune_on_merge`](#pruning-a-tree-whose-branch-has-landed).
  The call finishing is not the confirmation, so a merge queued behind the host's automatic merge
  stops nothing. A merge a person makes on the host fires no such event, so the finishing role runs
  the same stop once the host reports it merged, by
  [§ The loop → A merge a person makes on the host](03-the-loop.md#a-merge-a-person-makes-on-the-host).
- **The tree is the one holding the merged branch**, one level under `tree_dir`. A merge whose
  branch no such tree holds stops nothing and says nothing.
- **What that tree holds is what `resource_up` prints for it**, asked as the resource check above
  asks it. Nothing is read off a machine-wide listing, so a resource another tree holds is never
  named and never stopped. A check that goes unanswered stops nothing and says so.
- **Each resource it prints is stopped by `resource_stop`**, run as the gone-tree stop above runs:
  at the main checkout, with the tree in `MJOLNIR_TREE` and the resource in `MJOLNIR_RESOURCE`. A
  stop that fails is reported with its exit and the end of what it printed.
- **The stop is read back** by asking `resource_up` again. A resource it still prints is reported
  as still up.
- **Only once nothing is up is the place released**: every lease on an
  [exclusive resource](#exclusive-resources) held under `subject: tree` by that tree or a directory
  below it is given back, whichever session took it and whether or not its call was put in the
  background, on a resource several projects share as on this repository's own. A tree that held
  nothing up when first asked gives its places back the same way. ⚠️ A place held under
  `subject: call` names no tree, so it is left to the exits
  [§ 7](10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it) states.
- **A removal gives them back too**: once `resource_up` has printed nothing and the tree is gone,
  the release and the sweep return what that tree held. ⚠️ Where no `resource_up` is stated nothing
  says the resource is down, so a backgrounded place there counts until its work ends or its `ttl`.
- **The tree stays.** Stopping is not removing: the tree, its branch and its claim are the
  release's and the sweep's, unchanged.
- **It says what it did**, resource by resource, since it answers an act the person has just taken.
- **Off unless stated.** `false`, or the key unwritten, stops nothing. It is read only under
  `kind: worktree`, and only beside both `resource_up` and `resource_stop`, there being nothing to
  ask or nothing to stop with otherwise; the reader refuses it elsewhere with the key named.
  It is independent of `prune_on_merge`, and where both are stated the stop runs first.

### Pruning a tree whose branch has landed

**A tree whose branch has landed is removed, and there are two carriers: the merge, and the event
that opens a session.** The first drops the tree in the pass that merged; the second **sweeps**
every case the first cannot reach — a change merged in the host's web interface, in another session,
or before this rule existed. Without the sweep trees accumulate, each holding a checkout of the
repository
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#pruning-a-tree-whose-branch-has-landed)).
Procedure with
no key, like § 7's invocation rule and the claim above. A third carrier, on a merge the session
makes with a bare command, is a project's to turn on, and so is a sweep that lists rather than
removes; both are stated below. The list-only sweep still runs on every open and names each tree it
would remove.

**The landed reading is [the claim's](#the-claim-on-a-work-item), and nothing here carries a second
one**: content first, then the host's own record of a merged pull request. It gets no cheaper for [§
2's stated method](05-s2-code-host.md#how-a-pull-request-lands) either: the method says which shape is ordinary and
guarantees nothing about a given ref.

The two landing shapes are on different arms. A squashed branch carries commits of its own and is
answered locally; a branch that landed as a **merge commit** is an ancestor of the integration
branch and carries none, so only the host's record recognises it. Ancestry is not the gap-filler, by
the claim's own rule: a claim taken a minute ago is an ancestor too, so a sweep keyed on it
would remove the tree of an item somebody had just started. ⚠️ Where the host cannot be asked, such
a tree therefore reads as an orphaned candidate and is kept — the accumulation becomes a disk cost
rather than a data one, and the person is asked.

The commits ahead of the integration branch, `--merged` and the patch-ids each misread such a
landing, and so does a comparison of the two trees once the integration branch has advanced.
⚠️ Comparing trees *is* decisive, but only in the window before the integration branch
advances; after that it reports the opposite of what it is read as, and it is the test a reader is
most likely to trust.

⛔ **Clean is not disposability, and the gap destroys data.** A porcelain status does not report
ignored files and a removal deletes them anyway.
So the oracle is
tracked-or-untracked changes *plus* any ignored path a rebuild does not write again, and which
ignored paths a rebuild writes again is `regenerable` below.

**A commit is not a file, and a status cannot see it.** The landed reading is taken on the ref as
the **host** carries it, so a branch pushed, landed, and then committed to once more without pushing
reads *landed* with a status that is **empty**.
**So the oracle's third half is the tree's own commits against the commit
the reading was taken on**, and divergence in either direction keeps the tree: ahead is work the
reading never saw, and behind is a tree the reading did not answer about.

⛔ **The removal is read back, and a removal that reported success while the tree is still there is
not one.** It binds the release and the sweep alike. A tree git refuses to remove — a locked one
needs the override twice — is reported as **not removed**, with git's own reason, and the command
that gives the claim up fails rather than succeeding in part. What became of the published ref is
stated beside the tree left behind, the ref going first: a ref reported gone on its own reads as a
claim given up whole. The local branch stays with the tree.

⛔ **A tree the release is told to remove is the one the claim cut, read from the same anchor.** A
relative tree path is resolved against the code root, which is where the claim cut it — never
against the directory the release happens to run from. A session that releases one item's tree
while standing in the next item's tree would otherwise look for a path that does not exist there,
remove nothing and report the claim released. A named tree that is not there, while the branch is
still checked out in another worktree, is reported as **no such tree**, naming the path looked for
and the tree holding the branch. The command fails with the claim left whole: the tree that holds
the branch is still standing, and a branch kept for that reason is never reported as kept by
choice. A branch checked out nowhere is the other case — the named tree's absence is a removal
already made, and the re-run of a half-released claim finishes it.

**A symlink is never precious, however it is ignored.** A tree preparation step that plants ignored
symlinks into every tree it prepares would otherwise leave every correctly prepared tree permanently
precious, so nothing is ever pruned — while removing the tree unlinks them and loses not a byte.

**A tree that is kept is named, and so is what kept it**: a sweep stating no reason is
indistinguishable from one that has stopped working. Every path is listed, with no bound on how many
— a report naming the first few reads as the whole of what a tree holds.

What reaches a person on the event is what somebody could act on, and the full report is everything:

| reaching the person as a session opens | named in the full report only |
|---|---|
| a landed tree **kept by the oracle**, with the paths to rescue | a branch that reads **live** — a tree somebody is working in |
| an **orphaned candidate**, with both readings and the ask the claim above requires | a tree **another session** occupies, which clears itself when that session ends |
| a reading that **failed**, naming what could not be established | the **caller's own** tree, which every session standing in one would be told about on every open |
| a removal that was **refused** | a tree the harness cut for a **helper**, which is nobody's to act on |
| trees the budget did not reach | the main checkout, which was never a candidate |

An orphaned candidate carries both readings and asks, by the claim's own rule: a sweep that reported
only the first reading would be recommending a removal it is forbidden to make. A refused removal is
said every time it is refused — the one kept state that is neither ordinary nor self-clearing. The
right-hand column is not a quiet form of § 11's rule: what those states could not establish is in
the report, and what is suppressed is the *prompting*, not the fact.

**A kept tree is re-examined on the next sweep and never remembered.** A verdict recorded once
turns a refusal with a five-minute lifetime into a tree kept forever.
A release has a remedy the sweep does not: a person is present
and can wait.

**The sweep is bounded and reports what it did not reach.** A host lookup per tree outruns the
time the event that opens a session allows, and a carrier killed on that timeout emits nothing, so a
half-finished job reads as a finished one. A count of trees not looked at is part of the answer, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish): a sweep that looked at two of nine and said
nothing has reported that nine trees are in order.

The bound reserves what one tree costs, and is not only checked between trees: a bound tested only
on entry lets a tree start with a second to spare and then spend a host lookup, a fetch and a read
of the machine, so the run is killed mid-tree and emits nothing. ⚠️ The calls a single tree makes
carry no timeout of their own, so a tree whose own lookups exceed the reserve still outruns the
event's limit; the reserve makes that the rare case, and nothing here can close it from outside
those calls.

**What the sweep may look at at all is `tree_dir`.** A registered worktree one level under that
directory is this project's; one anywhere else is not, however it was made. Read by nesting instead,
a project whose `tree_dir` is inside its checkout reads every one of its own trees as a helper's
and prunes nothing, and a worktree cut by hand beside the checkout reads as a candidate and loses
its branch and its published ref on a landed verdict. A helper's tree and a hand-cut worktree are
not trees this procedure cut, and the configured directory is the only thing that knows which
were, so the branch-to-tree resolution
two subsections up reads the same directory: one scope, asked by an enumeration here and by a single
lookup there.

The depth is part of the scope. A tree a harness cuts for a helper goes directly under the managed
root that `tree_dir` sits one level below, so *one level under `tree_dir`* separates the two
populations and *at or below it* does not.
A worktree registered at any other depth under the directory is held out by
the same comparison.

A relative `tree_dir` is anchored on the main checkout, not on the tree the sweep runs in: this
carrier runs on the event that opens a session, routinely standing *inside* one of the trees, and
joined to that tree the value makes the sweep a no-op, green and saying nothing.

The trees that are never touched, one of them a refusal rather than a skip:

| the tree | why, and what clears it |
|---|---|
| anything not one level under `tree_dir` | not a tree this procedure cut; named in the report and nobody's to act on |
| the main checkout | it is not a tree a claim was cut into, under either `kind` |
| one another live session occupies | [the claim's own occupancy reading](#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it) — another **session**, never another process |
| one the oracle above objects to | nothing clears it automatically; the report names the paths so a person can |
| the caller's own, while the caller stands in it | a **stop**, cleared by leaving and by nothing else — and where no exit is available the skip is correct and the tree is a later sweep's |

A registered worktree the harness cut for a *helper* falls under the first row: it is cut at that
harness's managed root, not one level under this project's tree directory. It is still named in the
report: a tree dropped silently is a tree nothing ever mentions.

A registration whose directory is already gone is cleared rather than reported forever: nothing is
at stake in one, and the same sentence at every session open is how a channel stops being read.

**One tree's failure is not the sweep's.** A reading that cannot be taken — an unreachable remote,
the ordinary state of this carrier on a dead network — is that tree's verdict, not the run's. A
failure unwound past the report would discard every verdict already produced, removals that had
already happened included, and tell the session nothing was examined and nothing removed. So each
tree is answered on its own, and only a failure to list the trees at all is the whole run's.

A session still pinned to its tree is the case the last row is for, distinct from a sibling's tree:
until the removal, that session is the one thing still naming the directory, so a sweep firing as a
pinned session opens leaves its tree alone and takes it on a later run.

**The branch is the other half, and the tree alone is not the release.** A removal that drops the
tree and leaves the local branch leaves the next session reading the item as taken with nothing on
disk to explain why. The two halves have the same oracle and opposite defaults: a tree is kept
wherever anything about it is uncertain, and a branch is deleted only where the item is certainly
landed — so an unmerged branch is a live claim and is never deleted by a sweep, including where the
host could not be asked.

**The published ref is [§ 2's `delete_branch`](05-s2-code-host.md#how-a-pull-request-lands) and is not reached on any
other value.** Under `host` the ref is already gone and a ref that is missing is not a failure;
under `never` neither side deletes and the sweep leaves it standing; only under `procedure` is the
deletion this carrier's. A kept ref costs the loop nothing — the claim above reads a landed claim as
spent whether or not its ref still stands — but the predicate keyed on the ref's *name* goes on
answering `taken`, the true answer about a ref that exists, which is why the item read is the one
the loop asks.

**A teardown runs inside the sweep's bound and never past it.** It is given what is left of that
bound when it starts. One with too little left is not started, one that outlasts it is stopped, and
either way the tree is kept and the person is told. A teardown that takes the whole bound leaves the
trees after it unreached, and they are named; a release has no bound and is how such a tree is
removed.

**A merge the session makes with a bare command is a third carrier's, and a project turns that one
on.** The merge carrier above is the finishing role's. A session that types the host's merge command
never reaches it, so the tree waits for the next session to open. `prune_on_merge` runs the sweep on
the event after that call, narrowed to the one branch the merge landed.

```yaml
branch_model:
  prune_on_merge: true
```

- **It runs only after the host confirms the merge.** Which call is a merge is the
  [merge guard's grammar](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads), and no second one. The
  call finishing is not the confirmation: a merge queued behind the host's automatic merge
  finishes too, so the carrier reads the host's own record of the change. Only a change the host
  reports merged has its branch's tree examined. A record that cannot be read, or that names no
  branch, examines nothing and says so.
- **The tree is decided by this subsection's rules, unchanged**: the landed reading, the oracle,
  the occupancy reading and the caller's own tree. So the tree the session stands in is never
  removed: that is the stop above, cleared by leaving, and the next sweep takes the tree. What
  that tree started is [`stop_on_merge`](#the-resource-a-merged-changes-tree-holds)'s to stop.
- **It says what it left.** This event answers an act the person has just taken, so every tree it
  examined is named, removed or kept, with what kept it. That includes the states the opening
  event's table keeps out of the message. A merge whose branch no tree holds says nothing, because
  nothing was left.
- **Off unless stated.** `false`, or the key unwritten, is the two carriers above and nothing
  else. This carrier's absence only delays a removal until the next session opens, and turning it
  on adds a host read after every merge the session makes.
- **It is read only under `kind: worktree`**, there being no tree to prune under `in_place`.

**Where a person merges on the host, the sweep releases what that merge landed.** Under
`merge.mode: person_on_host` no session makes the merge, so neither the merge carrier nor the third
one ever fires. The sweep on the event that opens a session is the carrier that remains, beside the
finishing role waiting for the merge or entered again. For a tree whose branch has landed, the
sweep stops what the tree holds where `stop_on_merge` is on, before the removal, by
[§ The loop → A merge a person makes on the host](03-the-loop.md#a-merge-a-person-makes-on-the-host).
Under every other value it stops nothing ahead of a removal.

**Under every value of `merge.mode`, the sweep brings the shared checkout up to the merges it
finds.** After the trees, it fast-forwards the shared checkout's copy of each base the landed trees'
branches landed on, once the host reports the change merged. What leaves the checkout untouched is
[§ The loop → The shared checkout after a merge](03-the-loop.md#the-shared-checkout-after-a-merge)'s.
A list-only sweep neither stops nor fast-forwards.

**A sweep can be asked what it would remove, and asking removes nothing.** The sweep run by hand
gives the verdicts on request, so a project that already holds trees can see them before the first
removal. The list-only run takes every reading a removing run takes, so each tree gets the verdict a
removing run would act on. Only the removal is skipped, with what it carries: the teardown, the
branch, the published ref, the clearing of a registration whose directory is gone, and the stop
command for a resource whose tree is gone, which is named with what a removing sweep would do about
it. The resource check the release asks is read, since it writes nothing, and a tree it would keep
is kept in the list. Where a teardown runs first, that check reads what the teardown left, so a list
that runs no teardown cannot read it: the tree is listed with that proviso stated, and never listed
as certain. What a stopped stack left is under the same proviso; where no teardown is stated it is
read and named, and never removed.

```yaml
branch_model:
  prune_on_open: list
```

- **The run by hand lists on request.** Its list-only form prints *would remove* where a removing
  run prints *removed*, and every other line is the same. One decision serves both runs, so
  the list cannot name a tree the removal would keep, or the other way round.
- **`prune_on_open: list` makes the event that opens a session list rather than remove.** Each
  tree it would remove reaches the person on every open, unlike a removal in the table above:
  nothing else will remove that tree, so it is a person's to act on.
- **Removal stays the default.** `remove`, or the key unwritten, is the sweep above. Any other
  value is refused with the key named, because a misspelt `list` read as `remove` deletes trees
  the project asked to see first.
- **The key governs that one event.** A project that also turns `prune_on_merge` on has asked
  for that removal by name, and the release removes as it always does.
- **It is read only under `kind: worktree`**, there being no tree to prune under `in_place`.

```yaml
branch_model:
  regenerable:
    - "<an ignored path a rebuild writes again>"
```

- **`regenerable`** — the ignored paths a rebuild writes again, and therefore the only ignored
  paths whose loss a removal does not have to ask about. A project fact, not a shape the
  procedure knows: a build directory, a dependency cache, an editor's directory and a log are
  four unrelated names, and a carrier shipping any of them would be this toolkit carrying a
  project's value — which
  [the check that holds this toolkit to naming none](../../../../docs/single-source-of-truth/06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project)
  refuses. `[]` is a stated absence and the safe one: a project stating it keeps every tree
  holding any ignored file at all, which costs disk rather than data.
- **Each entry is a path matched with the shell's own glob rules, anchored at the *end* of the
  path and applied to each directory above it too** — so a bare name matches wherever in the tree
  it appears, and an entry naming a directory covers everything beneath it. It is the end, not
  the start, because an ignored path arrives relative to the tree's own root: a cache four
  directories down is `a/b/c/cache`, and a rule anchored at the start would need every project to
  spell the prefix it cannot know.
- **It is read only under `kind: worktree`**, there being no tree to prune under `in_place`.

### A directory under `tree_dir` that is no longer a tree

**What `tree_dir` holds besides its trees is read by the sweep on the event that opens a session,
and an entry holding no file is removed.** The removal above and the release act on the trees git
lists, so a directory git no longer lists is outside both. Whatever recreates one after its tree is
removed leaves it there for good
([the reasons](../../../../docs/configuration-surface/75-the-reasons-behind-the-branch-rules.md#a-directory-under-tree_dir-that-is-no-longer-a-tree)).
The cause is a project's own tooling, and stopping it before a removal would also stop
the daemons other sessions use. So the carrier is a sweep over what the directory holds, which does
not depend on what recreated it.

Each entry directly under `tree_dir` is held against the registered worktrees, and it is one of
these:

| the entry | what the sweep does |
|---|---|
| a registered worktree, or a directory one is under | nothing, whatever it holds: [the subsection above](#pruning-a-tree-whose-branch-has-landed) decides it |
| not a tree, and holding no file however deep | removed, and the report names it. An empty directory tree is one, and so is one holding only symlinks, by the symlink rule above |
| not a tree, and holding any file | named with what it holds, and never removed: it may be the only copy of something, and nothing here can tell a cache from a credential |
| not a tree, and unreadable | named with the reason it could not be read, and kept |

- **The removal deletes symlinks and empty directories, and nothing else.** It works from the
  bottom up and stops at the first file, keeping what remains and naming it, so a file written in
  since the entry was read is never removed with it. A tree being cut exists before git lists it,
  which is the window this closes. The registrations are also read again at the removal, so an
  entry registered as a tree since the first reading is kept.
- **A registration whose directory git reports gone is not a tree.** A directory recreated at its
  path is a shell like any other, and the list-only sweep, which clears no registration, lists it
  as the removing sweep would remove it.
- **An entry is held against a tree by what it is, not by how its path is spelt**, so a tree
  recorded in another case on a filesystem that ignores case is still the tree.
- **A `tree_dir` that cannot be read is reported as unread, never as empty.** One that does not
  exist holds nothing: no tree was ever cut there.
- **A list-only sweep lists these entries too**, as *would remove*, and removes none.
- **It runs on the event that opens a session and on the sweep run by hand**, and not on the event
  after a merge, which answers for the one tree that merge landed.
- **It is read only under `kind: worktree`**, for the same reason as the subsection above.
