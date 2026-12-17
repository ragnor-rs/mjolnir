---
name: finish
description: Takes a finished branch to a landed pull request, or an item answered with no change to closed, and moves its work item. Use as soon as a work item's implementation is done — the session holding the item enters this role itself, unasked — and when asked to finish a work item, or to open, land or merge its pull request.
argument-hint: "[<item number, item url, or pull request url>]"
---

# Finish a work item

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

The outcome is three facts, and each is read back from state: the change is merged (or, with none,
its answer read), the item has moved, and the tree is released. Everything below is ordered so that
nothing irreversible happens before what would have stopped it. What licenses the first of the
three is not this role's judgement but the project's own statement of what counts as done
([`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)),
one of whose checks may be a person's to answer.

This role is entered by the route and not only by being asked. Which leg enters it, what each leg
is entered on, and what *handed over* and *implemented* mean are
[`§ The loop → What carries the item forward`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
— named here and not restated: a route written in one role's skill is a second authority for the
other. This file holds where each of its two passes begins and ends: the first runs steps 1 to 6
and hands over; the second runs steps 1 and 2 again, then resumes at step 6 — not step 7.

- **Step 1** because a pass may be a new window, and nothing carries a resolution across one.
- **Step 2** because the second pass is usually handed a *change's* address, whose number read as
  an item's would land step 9's move on whatever item shares it — the step that cannot be taken
  back.
- **Step 6** because the head has moved: the reviewing role pushes its fixes, so the runs the first
  pass read are not the runs that answer for what is about to merge, and step 6 is the only place
  this file states how a run is read. Step 7's empty-list arm cites step 6's verdict.

Where a reviewing role is mapped, a pass that walks this file end to end merges a change nothing
reviewed, the failure step 6's hand-over exists to prevent. Where one is not, walking it through is
correct, and that is read from `carriers`, not from this role finding no review; the question that
leg asks still does not move, and step 8 puts it.

## 1. Resolve, and say what was resolved

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py"
```

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

The facets read here: the trailer rule and this role's own staging entry the commit runs under, the
branch model that decides which tree every later step addresses, the host's own runs and what each
mirrors, what this project counts as done and who answers each of those checks, how a pull request
lands here and what deletes the branch once it has, the closing capability behind the port, the
language and register the pull request is written in, and which roles this project maps at all —
`carriers` ([`§ 7`](../../config/schema/10-s7-carrier.md#7-carrier)), which step 6's hand-over and step 8's ask
both read.

⛔ Read [`references/several-roots.md`](references/several-roots.md) when § 1's collection carries several code roots: what
steps 1, 2 and 6 then do is there.

Throughout, `<work-root>` is the tree the work is in — which
[`§ 10`](../../config/schema/13-s10-branch-model.md#where-the-work-happens) decides — and every `git` call names it,
per § 1.

## 2. The argument and the branch must agree

The argument resolves three ways and each has to reach one item number, which is not the same
number as the change's:

| the argument | where the item number comes from |
|---|---|
| a bare number | the argument itself; it is the item's own |
| an item's address | its last path segment |
| a **change's** address | ⛔ the host's record of what that change closes — **never** the last path segment, which is the *change's* number |

A change's address can end in a live item number — change 132 closed item 76 — so the
segment finishes an item nobody named, and the stop below only catches the arm with a branch to
check. Where keys aren't integers no segment is an item key.

Reading what a change closes is a capability and not a given
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)). Where it is
unavailable this role says so and asks for the item number.

An argument that disagrees with the branch is a stop printing both: *finish the item I named* and
*finish the branch I am on* are two readings, and picking one silently finishes unasked work.

| what the invocation carries | what the role does |
|---|---|
| nothing | the branch is the statement, and the number is read out of its name |
| an argument agreeing with the branch | proceed |
| an argument disagreeing with the branch | ⛔ stop, printing the argument's number and the branch's |
| an argument with no branch to check it against | proceed on the argument, and say that nothing confirmed it |

Where neither the argument nor the branch states a number, the port's `item_number` fallback
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)) is the answer
and a stop: a role with no number invents none.

⛔ Read [`references/no-change.md`](references/no-change.md) when the branch carries no change.

## 3, 4 and 5. The commit, the push and the pull request

⛔ Read [`references/local-checks.md`](references/local-checks.md) when this pass runs a command locally — a test-plan line, a
`local` check of step 7 — before the reference below writes the plan.
⛔ Read [`references/open-the-change.md`](references/open-the-change.md) when this pass commits, pushes or writes the change — the
first pass, or a conflict step 6 resolves. ⛔ Read [`references/person-route.md`](references/person-route.md)
before it where `claim.py route --item <the item>` exits 0 or 4 (unread): the commits are the person's.

## 6. The host's answer about the change

Four preconditions, in order, all required before any of this reads as green —
[`§ 2 → Reading a run's answer`](../../config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
states them, what a failed one may not be reported as, and what separates an environment failure
from a finding. The reviewing role reads the same runs from it.

Which runs the host actually made, and what each concluded, are
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s operations — never a host client
invoked here.

⛔ **The change's merge state is read before any run is listed or waited on**, by
[`§ 2 → A change's merge state is read before its runs`](../../config/schema/05-s2-code-host.md#a-changes-merge-state-is-read-before-its-runs),
which states the readings and what each one sends this role to do:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke merge_state --argument <the change's number>
```

A conflicting change is reported as conflicting, the base merged into this branch and pushed —
which is step 3 and step 4 again — and the merge state read again; no wait begins on it. An
uncomputed one is read again. The call below is handed the change too, so the same reading is made
inside it and a conflict that arrives while it waits is not waited through.

**The window from the push to the last conclusion is one operation, `settle`**, asked about the
commit and never about the branch. It answers whether every run `host.checks` says reaches the
change exists and has concluded, with each run's reading, from one listing rather than one read per
run. Asked to wait, it holds until they all have:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke settle --argument <the commit this change is at> --argument <the change's number> \
  --argument <wait, or no> \
  --argument <the event's type: opened for the first head, synchronize after a push>
```

- **Asked without the wait first.** It is one pass, and a change whose runs already concluded
  is answered without a wait.
- **`ended: settled`** ⇒ every reached workflow has a run and every run concluded; the readings
  are under `runs`.
- **`ended: timed_out` or `not_waited`** ⇒ the reached workflows with no run are named under
  `missing`, and are precondition 2 unanswered. ⛔ Never green over the runs that were listed.
- **A merge reading other than `not_conflicting`** is reported as that reading, with nothing
  listed beside it. **`head_moved`** means a later push is the change's head, which is asked
  about instead.
- **A workflow under `not_reached`** is one the facet could not place against this change, or
  one that does not reach it, named with its answer. It is not waited on.

The commit is written whole: the operation refuses anything shorter. A capability that is absent
reports the fallback the port states — the listing through `runs_for_ref`, the reached set through
`covers` and each run through `conclusion` — and a capability that is present and did not answer is
a *failed* outcome; neither is *no run*, and a role says which of the three it had. A sleep and a
poll of the role's own are each refused by the rule: the one paced reading is inside the
operation, within the request budget § 29 states.

The host's own conclusion word never reaches this role, by
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does): one word arrives on
two of the four readings. A reading the operation withheld is a precondition reported unanswered —
a step count the host does not state is precondition 3, and a run it has not concluded is
precondition 4.

Two of the four readings are *no answer* and neither is a red — a job cancelled in the queue having
started nothing, and a run a newer one retired. This role merges on neither of those, nor on a
withheld reading: the queue is waited for, the retired run is read on the successor the answer
names, and a precondition nothing could answer is reported as the step it was.

⛔ Read [`references/red-run.md`](references/red-run.md) when a reached run concluded red, or a log is to be read.

The first pass ends here, and this role enters the reviewing role itself — the leg and what it is
entered on are
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s.
Not only on a red: the hand-over is on the change being *open and unreviewed at its head*. Where
the project maps no reviewing role, that section's absent-leg rule applies and this pass continues
into step 7 instead — read from `carriers`, never from this role finding no review on the change,
since a review nobody has done yet and a role nobody installed are the same silence. Where this
pass runs as a leg of
[`§ 50`](../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#50-an-items-legs-run-as-one-pipeline-and-the-session-that-owns-it)'s
pipeline, it returns the change and its head to the pipeline instead, which enters the reviewing
role. The second pass, and the merge ask in it, is the session holding the claim's.

⛔ Read [`references/first-pass-reply.md`](references/first-pass-reply.md) on the first pass, before it hands over or goes on
into step 7.

## 7. What counts as done

A green gate is not a definition of done, and which checks are is the project's statement —
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check),
read in step 1: the checks, who answers each, what each failure wants and their order. An empty
list is an answer, not a gap: completion is then the merge and step 6's verdict, said in the reply.

- **Run it whole**, the way the starting role runs the readiness gate on the way in
  ([`§ 5`](../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)): every check asked,
  every verdict reported, and a change failing two of them hears about both.

⛔ Read [`references/local-checks.md`](references/local-checks.md) when the list carries a `local` check.
⛔ Read [`references/type-check.md`](references/type-check.md) when it carries a `type_check` check.
⛔ Read [`references/no-host-runs.md`](references/no-host-runs.md) when the host runs nothing (`checks: []`).
⛔ Read [`references/person-checks.md`](references/person-checks.md) when it carries a check a person answers.

- **A check that could not be answered is reported as unanswered, never as passed**
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
- **The order decides whether the next step happens.** A check standing before `merged` that
  failed, or that nothing could answer, is a stop — the merge does not happen, and the reply names
  which check and what it wants.
- **`merged` is answered by step 8, and a check standing *after* it is answered once that read-back
  is in**, by the same rules as the ones before it. The list is therefore walked twice where
  anything follows `merged`; § 13 permits entries on either side of it.

Stopping here is not a failed pass and is not reported as one; what is left is named rather than
summarised. Which near misses read as finished is
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#in-progress-is-not-done-and-a-role-that-stops-mid-list-says-what-is-left)'s
own list, and this file does not carry a second copy of it.

## 8. The merge, and reading it back

⛔ Read [`references/person-on-host.md`](references/person-on-host.md) when the project states `merge.mode: person_on_host`,
before anything below. ⛔ Read [`references/squash-subject.md`](references/squash-subject.md) when the method is `squash`,
before establishment 5 passes a subject. Under any method that is not `squash` there is no such
subject to pass — the branch's own commit messages are what lands — so the title is corrected on
the change itself or not at all.

These are established before the merge, because each is cheap now and expensive after.

1. **Whether anything is based on this branch.** Retarget-on-merge does not fire reliably:
   deleting the head branch closes every change based on it instead of moving it to this one's
   base. Recovering one is not a reopen — a host refuses to reopen a change whose base ref no
   longer exists, so the branch has to be pushed back at its old tip, the change reopened,
   retargeted, and the branch deleted again. **Retarget the dependents first, then delete.**
2. **That the merge target is the change's own base**, which is not necessarily the default
   branch. A change based on the wrong one is a mistake to report, not to merge.
3. **That the tree is clean here too**, so
   [`§ 6`](../../config/schema/09-s6-commit-behaviour.md#6-commit-behaviour)'s dirty-tree derivation applies at the merge
   and not only at the commit. Step 10 removes the tree and takes everything git does not track with
   it, and the merge is what makes that step reachable.
4. **That the tracker answers at all.** A merge whose item never moved is invisible work, and step 9
   comes after the irreversible act. So the port is reached for a read before the merge, and an
   unreachable tracker holds it; `§ 3`'s fallback covers a capability that is *absent*, which is
   different from a host that is not answering.
5. **That what the merge closes is what was meant**, by
   [`§ 3 → What a merge closes`](../../config/schema/06-s3-tracker-port.md#what-a-merge-closes-and-the-comparison-that-holds-it),
   which states which items are meant, what each answer does, and why a commit message is read too:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --closing-of <the change> \
     --intend <each item meant> --landing-text <the squash subject, where one is passed>
   ```

   A difference withdraws the merge ask, and the reply names each item with the text the command
   printed. Exit 3 is *unread* and never *the same*: `failed` is false where the capability is
   absent and true where the host did not answer.
6. **That the evidence the person is shown is the evidence at this head**, by
   [`§ 48`](../../config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds).
   Write the body as the host holds it to a file, and hand over the head commit the host reports,
   whole:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa.py" ask --item <the item> --body <the body file> \
     --head <the change's head commit> --root <work-root>
   ```

   ⛔ **Only an exit of 0 lets the ask be put.** Read
   [`references/evidence-withdrawn.md`](references/evidence-withdrawn.md) when it exits 1 or 2.

**Then the project's merge policy, where it states one, and before the ask.**
[`§ 49`](../../config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)
states what it reads and the record it writes:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_policy.py" admit --change <owner>/<repo>#<number> \
  --item <the item> --root <the tree>
```

- **It exits 3** ⇒ the project states no policy. The merge is asked as below, and the reply
  mentions no policy.

⛔ Read [`references/merge-policy.md`](references/merge-policy.md) when it exits other than 3.

Then, unless the policy admitted the change, the merge is asked for, with those established and
before the merge call. The question, that *later* is an answer rather than a failure, and that the
ask is the default only a project's merge setting may replace are
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s,
and the asking form is the same section's citation of
[`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred).

⛔ Read [`references/merge-ask.md`](references/merge-ask.md) when the merge is asked, which is whenever the policy did not
admit the change.

The method is named in the merge call and read from the configuration, never inferred —
[`§ 2 → How a pull request lands`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands), which states
the values and why no reader derives one from the shape of the integration branch. No count of them
is carried here. The stated method is checked against what the host permits before the merge, one
way only: a method the host forbids is a stop naming both, while a host permitting more than the
project lands by is no finding. It is a read of the repository rather than of the change — a pull
request carries no merge-permission field, so nothing read in step 6 answers it.

Who deletes the branch is that section's `delete_branch`. Under `procedure` this role deletes it;
under `host` it must not, the host's own switch having already done it, and a second attempt is
refused on a ref that is gone; under `never` neither acts. The key is about the remote ref — the
local branch and the tree are step 10's release regardless of it.

⛔ Read [`references/branch-deletion.md`](references/branch-deletion.md) when the project states
`delete_branch: procedure`, before the merge call.

⛔ **The merge call is this role's own command**, and a merge made any other way is refused
([`§ 7`](../../config/schema/10-s7-carrier.md#a-merge-made-outside-the-finishing-roles-command-held-at-the-call)):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/land.py" --change <owner>/<repo>#<number> \
  --method <method> [--subject <subject>] --item <the item>
```

It reads the merge back from the change's state, never the exit status, and never retries: a
call that lands and dies on a local step exits non-zero for a merge that is in. Its exit is the
landing's, as its usage states. Whether the remote branch ref still exists is read beside
it, the one sign of a server-side deletion; under `procedure` it stands for step 10.

Ancestry answers in one direction only. A true answer proves the content landed; a false answer
proves nothing, because a squashed or rebased merge rewrites the commits and the branch's tip is
then in no ancestry of the base. Trusting the false answer reported five finished trees as
carrying nine to twenty unpushed commits. So ancestry may confirm a landing and may never
contradict one; the state read above settles whether the change is in.

Then take step 7's list up where it continues past `merged`: every check standing after it is
answerable now and is asked here.

## 9. The item's move

Through the port, and never through a tracker. The two operations are separate and either
capability may be absent: a reference in the body that closes the item on merge, and the tracker's
own automation moving it off the merge.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py"
```

[`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does) states each
operation's fallback and the port reports which one was taken. The role improvises nothing here:
where the closing reference is unavailable the body carries none and the item moves separately;
where the advance is unavailable the role asks for it; where that is unavailable too, the move is
reported for whoever does make it. Say which fallback was taken, rather than reporting the item as
moved.

An advance this role asks for is asked by role, with `--advance-to`, and where that status states
several writers
([`§ 4.2`](../../config/schema/07-s4-work-item-facets.md#a-status-several-writers-reach-a-class-of-item-each)) it carries
`--path <path>` once per path the item's changes touched. A refusal there is reported with the writer
it names, or with the reason it names none.

⛔ **The terminal move is this role's where `port.py --after-merge <item> --path <each path>`
answers `procedure`**: make it with `--advance-to terminal --argument <item>` and the same paths, and
report it. It is never left for a deploy: no deploy writes that status for this item
([`§ 4.2`](../../config/schema/07-s4-work-item-facets.md#a-status-several-writers-reach-a-class-of-item-each)).

An item carrying more than one change does not advance until all of them have landed. The count is
taken after this merge — the change just merged no longer answers, and one that reports itself still
open is one the merge did not complete. Match the item's own reference rather than searching for
its number: a host's search normalises away the punctuation a convention relies on, so a branch
whose name contains those digits answers a search for a different item entirely. Where a sibling is
open, **leave the item where it is and name the open changes in the reply.**

## 10. Release the tree

What is released once the work has landed is [`§ 10`](../../config/schema/13-s10-branch-model.md#10-branch-model)'s, and
a project's own setup and teardown are its `mechanics` pointer, named here and never absorbed. Where
it is null there is nothing to run, and that is an answer.

⛔ Read [`references/teardown.md`](references/teardown.md) when the project states a `teardown`, or the tree
started a resource or a stack.

Confirm the landing from the host before removing anything, per step 8 — the tree and the branch
are the only copies of the work until the merge is read back. This step releases the tree and the
local branch, which no host setting reaches, and the published ref where
[`§ 2`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)'s `delete_branch` makes it the
procedure's — three halves and one command.

A tree takes everything git does not track with it, and nothing records what that was. Read those
files out before the removal or lose them; this is also why
[`§ 11`](../../config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) refuses an uncommitted
in-tree store under this branch model.

**Leave the tree, then remove it — in that order.** A role cannot remove the tree it is standing
in, and
[`§ 10`](../../config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)
states the exit as the counterpart of the entry the starting role performs: the harness's own
operation, with no key on the surface for either.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" release \
  --repo-root <code-root> --branch <branch> --tree <tree> --tree-dir <tree-dir>
```

`--tree-dir` is `branch_model.tree_dir` as the configuration states it, and it is not optional
here because the tree is named.

One command gives the claim up, and this role does not assemble it out of git calls. A relative
`<tree>` is the code root's, wherever this session is standing, and a named tree that is not there
while the branch is checked out elsewhere fails the command rather than reading as released — both
by [`§ 10`](../../config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed).

⛔ Read [`references/release-refused.md`](references/release-refused.md) when the release refuses or fails, or no exit from the
tree is available.

The command's `status:` line says what became of the item's status, and the reply carries it as it
came back. After a landing it reports that nothing was asked, the item's move being the merge's.
A claim given up with its work unlanded asks for the step back the project rules for it, and moves
nothing where it rules none — [`§ 10`](../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item).

The command reaches the published ref too, and which of step 8's three arms applied decides whether
it may. Under `procedure` this is where the ref goes, step 8 having left it standing; under `host`
it is already gone by then, and the half reports what was gone rather than failing on it. A ref
still standing when this step begins is therefore the configuration working, not a deletion that
failed. Under `never` the ref is kept deliberately, and this step does not reverse that —
`--keep-ref` gives up the tree and the local branch and leaves the ref standing. A landed claim
claims no work item, so the item is takeable again with the ref still standing; the branch *name*
goes on answering *taken*, which is the true answer about a ref that exists.

What then removes it is the other carrier of the same rule, named here and not performed: under
[`§ 10 → Pruning a tree whose branch has landed`](../../config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed)
a tree whose branch has landed is reaped on the event that opens a session as well as on the merge.
That is not a licence to skip this step: the sweep exists for the landings this role never saw — a
change merged in the host's web interface, or in another session.

### The batch this landing may close

Once the merge is read back, this role reads whether the landing closed a batch of work a person is
asked to QA. [`§ 58`](../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#58-the-batch-a-person-is-asked-to-qa-and-the-verdict-recorded-per-item)
states what a batch is, what closes one, what the ask carries and what a verdict has to be. What is
this role's is the commands and their order. The carrier fetches nothing, so the code root's copy
of the integration branch is fetched first, and `<code-root>` is that checkout:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_batch.py" decide --root <code-root>
```

- **It exits 3** ⇒ the project asks for no batch QA, and the reply mentions none.
- **It exits 4** ⇒ no batch is closed. The reply carries its `reason` in one line.
- **It exits 5** ⇒ a batch is closed, already asked, and waiting on the person. The reply names it
  by its `batch` and asks nothing again.
- **It exits 2** ⇒ the batch went unread, and the reply says so as it printed it. ⛔ Never *no
  batch*.
- **It exits 0** ⇒ the ask is owed now.

⛔ Read [`references/qa-batch.md`](references/qa-batch.md) when it exits 0, when it lists an item under `owed`, or
when a person's verdict on a batch arrives.

## 11. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else). What this section
lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states
for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

Register and language are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)'s, with a table where the
content enumerates. The reply carries:

- the three read-back facts: the merge, the item's move, the release — each with what was read
  rather than what was attempted, and for the merge **both** reads: the change's state and whether
  the branch ref is gone; and for the release, that the tree was left before it was removed, or
  that no exit was available and the tree is therefore reported rather than released;
- found work with its fixing commits, by [`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred);
- every one of § 2's preconditions that ran, and its verdict;
- **every check the project's done list carries**, by name, with its verdict, who answered it and
  — for one carrying a command — the command and the tree it ran in; every check that could not be
  answered said as unanswered, and an empty list said as empty rather than passed over;
- which of step 8's pre-merge establishments held, and what each found — the dependents, the base,
  the tree, whether the tracker answered, and what the merge closes against what was meant;
- **how the merge ask was answered**, where that answer was recorded, and what the reviewing role's
  record said was read and not read — the depth quoted rather than summarised, a reading nothing
  could take named with what stopped it, and the fact that this pass wrote that record itself where
  the project maps no reviewing role; an ask nothing answered is reported as unanswered and the
  change as still open;
- that this was the only verification question put to a person, said plainly, together with any
  ask another section owned that this pass also made, named with its section;
- the method the merge was performed with and that it was read rather than inferred, with what the
  host was found to permit; and which of the three `delete_branch` arms applied;
- which port fallback was taken, where one was, and any sibling change that is holding the item
  where it is;
- where the project asks for batch QA, what `qa_batch.py decide` read: the batch and why it is
  open, the ask put whole, the batch named as waiting, or that it went unread; and every item
  still owed a follow-up, with what was done about it;
- anything that could not be established, named rather than omitted
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish));
- anything needing the person running this, asked with the options. The pass is not finished while
  a question it raised is open.

## What this carrier is

```yaml
# carrier: finish
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
