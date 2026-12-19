---
name: finish
description: Takes a finished branch to a landed pull request, or an item answered with no change to closed, and moves its work item. Use as soon as a work item's implementation is done — the session holding the item enters this role itself, unasked — and when asked to finish a work item, or to open, land or merge its pull request.
argument-hint: "[<item number, item url, or pull request url>]"
---

# Finish a work item

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

The outcome is three facts read back from state: the change merged (or, with none, its answer
read), the item moved, the tree released. Nothing irreversible precedes what would have stopped it,
and the project's done list
([`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)),
not this role's judgement, licenses the merge; a person may answer one of its checks.

The route enters this role, not only an ask: which leg, on what, and what *handed over* and
*implemented* mean are
[`§ The loop → What carries the item forward`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s.
The first pass runs steps 1 to 6 and hands over. The second runs step 1 (a window carries no
resolution) and step 2 (a *change's* address read as an item's would land step 9's irreversible
move on another item), then resumes at step 6, not 7: the reviewing role's pushes moved the head.
Walking end to end merges a change nothing reviewed — correct only where `carriers` maps no
reviewing role, and step 8 still puts that leg's question.

## 1. Resolve, and say what was resolved

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets commit branch_model host done merge tracker language carriers
```

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s.

Facets read: trailer rule and staging entry, branch model, host runs, done list, landing and branch
deletion, closing capability, language and register, and the mapped roles — `carriers`
([`§ 7`](../../config/schema/10-s7-carrier.md#7-carrier)), read by step 6's hand-over and step 8's
ask.

⛔ Read [`references/several-roots.md`](references/several-roots.md) when § 1's collection carries
several code roots: what steps 1, 2 and 6 then do is there.

`<work-root>` is the tree the work is in, which
[`§ 10`](../../config/schema/13-s10-branch-model.md#where-the-work-happens) decides; every `git`
call names it, per § 1.

## 2. The argument and the branch must agree

The argument has to reach one item number, which is not the change's:

| the argument | where the item number comes from |
|---|---|
| a bare number | the argument itself; it is the item's own |
| an item's address | its last path segment |
| a **change's** address | ⛔ the host's record of what that change closes — **never** the last path segment, which is the *change's* number |

⛔ Read [`references/change-address.md`](references/change-address.md) when the argument is a
change's address.

An argument disagreeing with the branch is a stop printing both: *finish the item I named* and
*finish the branch I am on* are two readings, and picking one silently finishes unasked work.

| what the invocation carries | what the role does |
|---|---|
| nothing | the number is read out of the branch's name |
| an argument agreeing with the branch | proceed |
| an argument disagreeing with the branch | ⛔ stop, printing the argument's number and the branch's |
| an argument with no branch to check it against | proceed on the argument, and say that nothing confirmed it |

Where neither states a number, the port's `item_number` fallback
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does))
is the answer and a stop: a role with no number invents none.

⛔ Read [`references/no-change.md`](references/no-change.md) when the branch carries no change.

## 3, 4 and 5. The commit, the push and the pull request

⛔ Read [`references/local-checks.md`](references/local-checks.md) when this pass runs a command
locally — a test-plan line, a `local` check of step 7 — before the reference below writes the plan.
⛔ Read [`references/open-the-change.md`](references/open-the-change.md) when this pass commits,
pushes or writes the change — the first pass, or a conflict step 6 resolves. ⛔ Read
[`references/person-route.md`](references/person-route.md) before it where
`claim.py route --item <the item>` exits 0 or 4 (unread): the commits are the person's.

## 6. The host's answer about the change

Four preconditions, in order, must all hold before this reads as green, by
[`§ 2 → Reading a run's answer`](../../config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is),
which also states what a failed one is never reported as and what an environment failure is. Which
runs the host made and what each concluded are
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s
operations, never a host client invoked here.

⛔ **The change's merge state is read before any run is listed or waited on**, by
[`§ 2 → A change's merge state is read before its runs`](../../config/schema/05-s2-code-host.md#a-changes-merge-state-is-read-before-its-runs),
which states the readings and what each one sends this role to do:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke merge_state --argument <the change's number>
```

A conflicting change is reported as such, the base merged in and pushed (steps 3 and 4 again) and
the state read again, with no wait; an uncomputed one is read again. The call below makes the same
reading, so a conflict arriving while it waits is not waited through.

**The window from the push to the last conclusion is one operation, `settle`**, asked about the
commit, never the branch: from one listing, whether every run `host.checks` says reaches the change
exists and has concluded, with each reading. Asked to wait, it holds until all have:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke settle --argument <the commit this change is at> --argument <the change's number> \
  --argument <wait, or no> \
  --argument <the event's type: opened for the first head, synchronize after a push>
```

- **Asked without the wait first**, answering a change whose runs already concluded.
- **`ended: settled`** ⇒ every reached workflow has a run and every run concluded; the readings
  are under `runs`.
- **`ended: timed_out` or `not_waited`** ⇒ the reached workflows with no run are named under
  `missing`, and are precondition 2 unanswered. ⛔ Never green over the runs that were listed.
- **A merge reading other than `not_conflicting`** is reported as itself, nothing listed beside
  it. **`head_moved`**: a later push is the head, asked about instead.
- **A workflow under `not_reached`** — unplaceable against this change, or not reaching it — is
  named with its answer and not waited on.

The commit is written whole: the operation refuses anything shorter. A sleep or a poll of the role's
own is refused: the one paced reading is inside the operation, within § 29's request budget.

⛔ Read [`references/run-readings.md`](references/run-readings.md) when a capability `settle` uses
is absent or did not answer, or a reading is withheld, cancelled in the queue or retired.
⛔ Read [`references/red-run.md`](references/red-run.md) when a reached run concluded red, or a
log is to be read.

⛔ Read [`references/first-pass-reply.md`](references/first-pass-reply.md) on the first pass,
before it hands over or goes on into step 7.

## 7. What counts as done

A green gate is not done; done is the project's ordered check list,
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check),
read in step 1 with who answers each check and what each failure wants. An empty list is an answer:
completion is then the merge and step 6's verdict, said in the reply.

- **Run it whole**, as the starting role runs the readiness gate
  ([`§ 5`](../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)):
  every check asked, every verdict reported; a change failing two hears about both.

⛔ Read [`references/local-checks.md`](references/local-checks.md) when the list carries a `local`
check.
⛔ Read [`references/type-check.md`](references/type-check.md) when it carries a `type_check` check.
⛔ Read [`references/no-host-runs.md`](references/no-host-runs.md) when the host runs nothing
(`checks: []`).
⛔ Read [`references/person-checks.md`](references/person-checks.md) when it carries a check a
person answers.

- **A check that could not be answered is reported as unanswered, never as passed**
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
- **The order decides whether the next step happens.** A check before `merged` that failed, or that
  nothing could answer, is a stop: no merge, and the reply names the check and what it wants.
- **`merged` is answered by step 8, and a check standing *after* it is answered once that read-back
  is in**, by the same rules. The list is walked twice where anything follows `merged`, which § 13
  permits.

A stop here is not a failed pass and is not reported as one; what is left is named, not summarised,
and which near misses read as finished is
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#in-progress-is-not-done-and-a-role-that-stops-mid-list-says-what-is-left)'s
list.

## 8. The merge, and reading it back

⛔ Read [`references/person-on-host.md`](references/person-on-host.md) when the project states
`merge.mode: person_on_host`, before anything below. ⛔ Read
[`references/squash-subject.md`](references/squash-subject.md) when the method is `squash`, before
establishment 5 passes a subject. Under any other method the branch's own commit messages land, so
the title is corrected on the change itself or not at all.

Before the merge, each cheap now and expensive after, five things are established — the
dependents, the base, a clean tree, a tracker that answers, and what the merge closes — and the
method is checked against the host. ⛔ Read [`references/pre-merge.md`](references/pre-merge.md)
when this pass reaches the merge, before the sixth below.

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

**Then the project's merge policy, where it states one, before the ask.**
[`§ 49`](../../config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)
states what it reads and the record it writes:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_policy.py" admit --change <owner>/<repo>#<number> \
  --item <the item> --root <the tree>
```

- **It exits 3** ⇒ the project states no policy. The merge is asked as below, and the reply
  mentions no policy.

⛔ Read [`references/merge-policy.md`](references/merge-policy.md) when it exits other than 3.

Unless the policy admitted the change, the merge is then asked for; the question, that *later* is an
answer, and that only a project's merge setting replaces the ask are
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s;
the asking form is its citation of
[`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred).

⛔ Read [`references/merge-ask.md`](references/merge-ask.md) when the merge is asked, which is
whenever the policy did not admit the change.

Who deletes the remote ref is
[`§ 2 → How a pull request lands`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)'s
`delete_branch`: this role under `procedure`, the host's switch under `host` (a second attempt is
refused on a gone ref), neither under `never`. The local branch and tree are step 10's regardless.

⛔ Read [`references/branch-deletion.md`](references/branch-deletion.md) when the project states
`delete_branch: procedure`, before the merge call.

⛔ **The merge call is this role's own command**, and a merge made any other way is refused
([`§ 7`](../../config/schema/10-s7-carrier.md#a-merge-made-outside-the-finishing-roles-command-held-at-the-call)):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/land.py" --change <owner>/<repo>#<number> \
  --method <method> [--subject <subject>] --item <the item>
```

It reads the merge back from the change's state, never the exit status (a call that lands and dies
on a local step exits non-zero for a merge that is in), and never retries; its exit is the
landing's, as its usage states. Whether the remote ref still exists is read beside it, the one sign
of a server-side deletion; under `procedure` it stands for step 10. Ancestry may confirm a landing,
never contradict one: a squash or rebase rewrites the commits (a false answer once showed five
finished trees carrying nine to twenty unpushed commits).

Then take step 7's list up past `merged`: every check after it is asked here.

## 9. The item's move

Through the port, never a tracker. Two separate operations, either capability possibly absent: a
reference in the body closing the item on merge, and the tracker's automation moving it.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py"
```

⛔ Read [`references/item-move.md`](references/item-move.md) when the port reports a fallback
taken, or this role asks for an advance. ⛔ Where `--after-merge` answers `procedure`, the
terminal move is this role's, made and reported, never left for a deploy.

An item carrying more than one change advances only once all have landed, counted after this merge
(one still reporting itself open is one the merge did not complete), matching the item's own
reference, not its number: a host's search drops a convention's punctuation, so those digits answer
for another item. Where a sibling is open, **leave the item where it is and name the open changes
in the reply.**

## 10. Release the tree

What is released is [`§ 10`](../../config/schema/13-s10-branch-model.md#10-branch-model)'s; a
project's own setup and teardown are its `mechanics` pointer, never absorbed, and null runs nothing.

⛔ Read [`references/teardown.md`](references/teardown.md) when the project states a `teardown`, or
the tree started a resource or a stack.

Confirm the landing from the host first, per step 8: until then the tree and the branch are the only
copies of the work. One command releases three halves: the tree, the local branch (no host setting
reaches either), and the published ref where
[`§ 2`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)'s `delete_branch` makes it
the procedure's. A tree takes everything git does not track with it, unrecorded: read those files
out before the removal or lose them — also why
[`§ 11`](../../config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)
refuses an uncommitted in-tree store under this branch model.

**Leave the tree, then remove it — in that order.** A role cannot remove the tree it stands in;
[`§ 10`](../../config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)
states the exit as the counterpart of the starting role's entry: the harness's own operation, with
no key on the surface for either.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" release \
  --repo-root <code-root> --branch <branch> --tree <tree> --tree-dir <tree-dir>
```

`--tree-dir` is `branch_model.tree_dir` as configured, required as the tree is named; the claim is
never given up by assembling git calls. A relative `<tree>` is the code root's wherever this session
stands, by
[`§ 10`](../../config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed).

⛔ Read [`references/release-refused.md`](references/release-refused.md) when the release refuses
or fails, or no exit from the tree is available.

The reply carries the command's `status:` line as it came back; after a landing it reports nothing
asked, the move being the merge's. A claim given up with its work unlanded asks for the step back
the project rules for it, and moves nothing where it rules none —
[`§ 10`](../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item).

The command reaches the published ref too, as step 8's arm allows; under `procedure` the ref goes
here. ⛔ Read [`references/published-ref.md`](references/published-ref.md) when the project states
`delete_branch: host` or `never`, before the command runs.

The sweep of
[`§ 10 → Pruning a tree whose branch has landed`](../../config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed),
on the event that opens a session, is no licence to skip this step: it is for landings this role
never saw — merged in the host's web interface, or in another session.

### The batch this landing may close

Once the merge is read back, read whether the landing closed a batch a person is asked to QA.
[`§ 58`](../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#58-the-batch-a-person-is-asked-to-qa-and-the-verdict-recorded-per-item)
states what a batch, its closing, its ask and a verdict are; this role's are the commands and their
order. The carrier fetches nothing: fetch the code root's integration branch first, `<code-root>`
being that checkout:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_batch.py" decide --root <code-root>
```

Exit 3 ⇒ no batch QA is asked for, and the reply mentions none. 4 ⇒ no batch is closed; the reply
carries its `reason` in one line. 5 ⇒ a batch is closed, asked and waiting on the person; the reply
names its `batch` and asks nothing again. 2 ⇒ the batch went unread, said as printed. ⛔ Never *no
batch*. 0 ⇒ the ask is owed now.

⛔ Read [`references/qa-batch.md`](references/qa-batch.md) when it exits 0, when it lists an item
under `owed`, or when a person's verdict on a batch arrives.

## 11. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else).
The rest takes the form and place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes)
states. A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).
Register and language are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)'s,
with a table where the content enumerates.

⛔ Read [`references/reply.md`](references/reply.md) when a pass replies that does not hand
over at step 6 — at a stop, or after the merge — and is not a no-change pass, whose reply is its
reference's.

## What this carrier is

```yaml
# carrier: finish
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
