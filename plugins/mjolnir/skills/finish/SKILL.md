---
name: finish
description: Takes a finished branch to a landed pull request, or an item answered with no change to closed, and moves its work item. Use as soon as a work item's implementation is done — the session holding the item enters this role itself, unasked — and when asked to finish a work item, or to open, land or merge its pull request.
argument-hint: "[<item number, item url, or pull request url>]"
---

# Finish a work item

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

⛔ Where the window was compacted after this file was loaded, read this file again whole, with each
reference the current step names, before the next step: the harness puts back only its start.

The outcome is three facts read back from state: the change merged (or, with none, its answer
read), the item moved, the tree released. Nothing irreversible precedes what would have stopped it,
and the project's done list
([`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)),
not this role's judgement, licenses the merge; a person may answer one of its checks.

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

⛔ Read [`references/base-conflict.md`](references/base-conflict.md) when a check run, a wait or a message
names a conflict of this branch with its base, whichever step is running, before anything else is
done.

## 1. Resolve, and say what was resolved

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets commit branch_model host done merge tracker language carriers
```

⛔ On the first pass — nothing on the invocation or in this session names a change already open for
the branch — read [`references/open-the-change.md`](references/open-the-change.md) whole in the same
request as the command above, with [`references/local-checks.md`](references/local-checks.md) unless
it is settled that this pass runs no command locally, each a call of its own. Neither
is acted on before the reader's `unavailable` list is read
([`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)),
and steps 3, 4 and 5 say when each reference applies.

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s.

The facets read here: the trailer rule and this role's own staging entry the commit runs under, the
branch model that decides which tree every later step addresses, the host's own runs and what each
mirrors, what this project counts as done and who answers each of those checks, how a pull request
lands here and what deletes the branch once it has, the closing capability behind the port, the
language and register the pull request is written in, and which roles this project maps at all —
`carriers` ([`§ 7`](../../config/schema/10-s7-carrier.md#7-carrier)), which step 6's hand-over and
step 8's ask both read.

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
| nothing | the branch is the statement, and the number is read out of its name |
| an argument agreeing with the branch | proceed |
| an argument disagreeing with the branch | ⛔ stop, printing the argument's number and the branch's |
| an argument with no branch to check it against | proceed on the argument, and say that nothing confirmed it |

Where neither states a number, the port's `item_number` fallback
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does))
is the answer and a stop: a role with no number invents none. ⛔ A change this role was told has no
item behind it, such as the one that writes a version, is no stop: it goes on with `--no-item`
where a command below takes it, by
[`§ 7`](../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).

⛔ Read [`references/no-change.md`](references/no-change.md) when the branch carries no change.

## 3, 4 and 5. The commit, the push and the pull request

⛔ Read [`references/local-checks.md`](references/local-checks.md) when this pass runs a command
locally — a line of the change's own plan, a `local` check of step 7 — before the reference below
writes the plan, and step 1 did not read it or the window was compacted since. ⛔ Read
[`references/open-the-change.md`](references/open-the-change.md) when this pass commits, pushes or
writes the change — the first pass, or a conflict step 6 resolves: the change is opened through
`open_change.py` there, and never by a create typed here. ⛔ The tests the change affects, and the
item's end-to-end scenarios, are run there first, and a failure opens nothing. It is read here where
step 1 did not read it, or the window was compacted since. ⛔ Read
[`references/person-route.md`](references/person-route.md) before acting on it where `claim.py route
--item <the item>` exits 0 or 4 (unread): the commits are the person's.

The references above whose conditions already hold are read in one request, and each is acted on
where its own sentence places it
([`§ 11`](../../config/schema/14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request)).

## 6. The host's answer about the change

Four preconditions, in order, all required before any of this reads as green —
[`§ 2 → Reading a run's answer`](../../config/schema/05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is)
states them, what a failed one may not be reported as, and what separates an environment failure
from a finding. The reviewing role reads the same runs from it.

Which runs the host actually made, and what each concluded, are
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s
operations — never a host client invoked here.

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
run. Asked to wait, it holds until they all have, and is made in the background, by
[`§ 2 → A check run and a wait for one are started in the background`](../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --port host.runs.kind \
  --invoke settle --argument <the commit this change is at> --argument <the change's number> \
  --argument <wait, or no> \
  --argument <the event's type: opened for the first head, synchronize after a push>
```

⛔ On a pass that goes on into step 7, where `done` carries a `type_check` check, read
[`references/type-check.md`](references/type-check.md) whole in the same request as this call.

- **Asked without the wait first.** It is one pass, and a change whose runs already concluded
  is answered without a wait.
- **`ended: settled`** ⇒ every reached workflow has a run and every run concluded; the readings
  are under `runs`. ⛔ Each check under `failed` and `not_run` is named in the reply and on the
  change by its own name, never by the job it shares, and one under `not_run` is not green.
- **`ended: timed_out` or `not_waited`** ⇒ the reached workflows with no run are named under
  `missing`, and are precondition 2 unanswered. ⛔ Never green over the runs that were listed.
- **A merge reading other than `not_conflicting`** is reported as that reading, with nothing
  listed beside it. **`head_moved`** means a later push is the change's head, which is asked
  about instead.
- **A workflow under `not_reached`** is one the facet could not place against this change, or
  one that does not reach it, named with its answer. It is not waited on.

The commit is written whole: the operation refuses anything shorter. A sleep or a poll of the role's
own is refused: the one paced reading is inside the operation, within § 29's request budget.

The host's own conclusion word never reaches this role, by
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does):
one word arrives on several of the five readings.

⛔ Read [`references/run-readings.md`](references/run-readings.md) when a capability `settle` uses
is absent or did not answer, or a reading is withheld, cancelled in the queue or retired.
⛔ Read [`references/red-run.md`](references/red-run.md) when a reached run concluded red, or a
log is to be read.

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

### The first pass's reply

⛔ This applies on the first pass, before it hands over or goes on into step 7.

A first pass that hands over writes no reply of its own: what it owes goes in the one reply the
turn ends on, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role).
Step 11 is every other pass's, at a stop or after the merge. Steps 3, 4 and 6 owe the person a
fact that nothing else will print, and the next role reads the change rather than that reply. What
the first pass adds to it:

- what was resolved, and the item and change it resolved to;
- what the commit took, and the dirty-tree finding of step 3 if there was one, as found and not
  acted on;
- the upstream check of step 4, and that it was found set if it was;
- the merge state step 6 read, and where it was conflicting, that the base was merged in and
  pushed before any run was waited on;
- every one of the preconditions that ran in step 6, each with its verdict, and every one that
  could not be answered, said as unanswered;
- that the reviewing role is being entered, and on what — or that the project maps none and this
  pass is continuing to step 7 instead;
- anything that could not be established, and each design decision the change carries for the
  merge ask, named and not asked, by
  [`§ The loop`](../../config/schema/03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it).

## 7. What counts as done

A green gate is not done; done is the project's ordered check list,
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check),
read in step 1 with who answers each check and what each failure wants. An empty list is an answer,
not a gap: completion is then the merge and step 6's verdict, said in the reply.

- **Run it whole**, as the starting role runs the readiness gate
  ([`§ 5`](../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)):
  every check asked, every verdict reported; a change failing two hears about both.

⛔ Read [`references/local-checks.md`](references/local-checks.md) when the list carries a `local`
check, and no earlier step of this pass read it or the window was compacted since.
⛔ Read [`references/type-check.md`](references/type-check.md) when it carries a `type_check` check
and step 6 did not read it, or the window was compacted since.
⛔ Read [`references/performance.md`](references/performance.md) when it carries a `performance` check,
or the change touches the project's configuration file.
⛔ Read [`references/no-host-runs.md`](references/no-host-runs.md) when the host runs nothing
(`checks: []`).
⛔ Read [`references/person-checks.md`](references/person-checks.md) when it carries a check a
person answers.

Those whose conditions hold are read in one request
([`§ 11`](../../config/schema/14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request)).

- **A check that could not be answered is reported as unanswered, never as passed**
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)).
- **The order decides whether the next step happens.** A check before `merged` that failed, or that
  nothing could answer, is a stop: no merge, and the reply names the check and what it wants.
  `human_verification` that the merge offer carries is answered in step 8 and stops nothing here.
- **`merged` is answered by step 8, and a check standing *after* it is answered once that read-back
  is in**, by the same rules. The list is walked twice where anything follows `merged`, which § 13
  permits.

A stop here is not a failed pass and is not reported as one; what is left is named, not summarised,
and which near misses read as finished is
[`§ 13`](../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#in-progress-is-not-done-and-a-role-that-stops-mid-list-says-what-is-left)'s
own list, and this file does not carry a second copy of it.

## 8. The merge, and reading it back

⛔ Read [`references/person-on-host.md`](references/person-on-host.md) when the project states
`merge.mode: person_on_host`, before anything below, and under any other value once the merge ask
is answered that the person merges on the host.

⛔ When this pass reaches the merge, read in one request
([`§ 11`](../../config/schema/14-s11-session-context.md#reads-that-do-not-depend-on-each-other-go-in-one-request))
those of these whose condition holds: [`references/pre-merge.md`](references/pre-merge.md) always,
[`references/squash-subject.md`](references/squash-subject.md) where the method is `squash`,
[`references/branch-deletion.md`](references/branch-deletion.md) where the project states
`delete_branch: procedure`, and [`references/merge-ask.md`](references/merge-ask.md) where
`merge.mode` is neither `auto_when_proven` nor `person_on_host`. Reading one acts on nothing: each
pointer below says when its own applies, and is followed where this request missed it.

⛔ Read
[`references/squash-subject.md`](references/squash-subject.md) when the method is `squash`, before
establishment 5 passes a subject. Under any method that is not `squash` there is no such subject
to pass — the branch's own commit messages are what lands — so the title is corrected on the change
itself or not at all.

Before the merge, each cheap now and expensive after, five things are established — the
dependents, the base, a clean tree, a tracker that answers, and what the merge closes — and the
method is checked against the host. ⛔ Read [`references/pre-merge.md`](references/pre-merge.md)
when this pass reaches the merge, before the sixth below.

6. **That the evidence the person is shown is the evidence at this head**, by
   [`§ 48`](../../config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds).
   Write the body as the host holds it to a file, and hand over the head commit the host reports,
   whole, and the change's address:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa.py" ask --item <each item the change carries> --body <the body file> \
     --head <the change's head commit> --change <owner>/<repo>#<number> --facts <the ask's text> --root <work-root>
   ```

   `--item` repeats, and `--no-item` stands in its place for a change with no item behind it.
   `--facts` is a file holding the text of the ask, by
   [`references/merge-ask.md`](references/merge-ask.md): where the change lists a choice a role took
   by [the test § The loop states](../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked),
   the ask is withdrawn while that text leaves one out, and while the review has not
   read one at this head. The lines to copy are the ones `research.py choices --item <the item>`
   prints. ⛔ Under `merge.mode` `auto_when_proven` or `person_on_host` no ask is written yet, so
   `--facts` is left out here. With
   a ledger or without one, it withdraws on each test result the change owes that has not passed
   at the head, by [`§ 7`](../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened). It reads the change on the host too, and withdraws on every done check
   a person answers before `merged` that has no passing answer at the head, on a `performance`
   check there that no clear measuring comment answers, and on a configured try-it target's run
   missing there, by [`§ 7`](../../config/schema/10-s7-carrier.md#a-done-check-a-person-answers-holds-the-merge-before-the-ask-does). It withdraws where the reading of the project's documents, or the
   review's own, is missing or out of date there, and while a finding in it is open, by [`§ 62`](../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-is-refused-while-an-answer-is-missing).
   `human_verification` with no answer there withdraws nothing: `offer: true` says that the merge
   is asked as the offer carrying it, by [`references/merge-ask.md`](references/merge-ask.md). It withdraws as well where
   the newest run at the head of a gate reading the body has not concluded green, or started
   before the body's last edit — a body this pass edited after step 6 included — by [`§ 7`](../../config/schema/10-s7-carrier.md#the-newest-run-of-a-body-reading-gate-holds-the-merge-beside-the-done-checks). ⛔
   **Only an exit of 0 lets the ask be put.** Read [`references/evidence-withdrawn.md`](references/evidence-withdrawn.md) when it
   exits 1 or 2.

**Then the project's merge policy, where it states one, before the ask.**
[`§ 49`](../../config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes)
states what it reads and the record it writes:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_policy.py" admit --change <owner>/<repo>#<number> \
  --item <the item> [--item <another the change carries>]… --root <the tree>
```

- **It exits 3** ⇒ the project states no policy. The merge is asked as below, and the reply
  mentions no policy.

⛔ Read [`references/merge-policy.md`](references/merge-policy.md) when it exits other than 3.

**Then an approval the person gave in advance, unless the policy admitted the change**, by
[`§ The loop`](../../config/schema/03-the-loop.md#an-approval-the-person-gives-in-advance). The body
and the head are precondition 6's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/merge_ahead.py" admit --change <owner>/<repo>#<number> \
  --item <each item the change carries> --head <the change's head commit> --body <the body file> \
  --root <work-root> --criteria-met
```

- **It exits 3** ⇒ no such approval covers the change. The merge is asked as below, and the reply
  mentions none, except where its `detail` says that the session's record could not be read.

⛔ Read [`references/merge-ahead.md`](references/merge-ahead.md) when it exits other than 3, or when
this pass read a criterion of the item as failing or the change's body carries a design decision
nobody settled, each of which changes the call.

Then, unless the policy or that approval admitted the change, the merge is asked for, with those
established and before the merge call. The question, that *later* is an answer rather than a
failure, and that the ask is the default, which only a project's merge setting or that approval may
replace, are
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s,
and the asking form is the same section's citation of
[`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred).

⛔ Read [`references/merge-ask.md`](references/merge-ask.md) when the merge is asked, which is
whenever neither the policy nor an approval given in advance admitted the change.

Who deletes the branch is
[`§ 2 → How a pull request lands`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)'s
`delete_branch`. Under `procedure` this role deletes it; under `host` it must not, the host's own
switch having already done it, and a second attempt is refused on a ref that is gone; under `never`
neither acts. The key is about the remote ref — the local branch and the tree are step 10's release
regardless of it.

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

⛔ Read [`references/item-move.md`](references/item-move.md) when the port reports a fallback
taken, or this role asks for an advance. ⛔ Where `--after-merge` answers `procedure`, the
terminal move is this role's, made and reported, never left for a deploy.

An item carrying more than one change does not advance until all of them have landed. The count is
taken after this merge — the change just merged no longer answers, and one that reports itself still
open is one the merge did not complete. Match the item's own reference rather than searching for
its number: a host's search drops the punctuation a convention relies on, so a branch carrying
those digits answers for another item. Where a sibling is open, **leave the item where it is and
name the open changes in the reply.**

## 10. Release the tree

What is released once the work has landed is
[`§ 10`](../../config/schema/13-s10-branch-model.md#10-branch-model)'s, and a project's own setup
and teardown are its `mechanics` pointer, named here and never absorbed. Where it is null there is
nothing to run, and that is an answer.

⛔ Read [`references/teardown.md`](references/teardown.md) when the project states a `teardown` or a
`resource_left`, or the tree started a resource or a stack.

Confirm the landing from the host before removing anything, per step 8 — the tree and the branch
are the only copies of the work until the merge is read back. This step releases the tree and the
local branch, which no host setting reaches, and the published ref where
[`§ 2`](../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)'s `delete_branch` makes it
the procedure's — three halves and one command.

A tree takes everything git does not track with it, and nothing records what that was. Read those
files out before the removal or lose them; this is also why
[`§ 11`](../../config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)
refuses an uncommitted in-tree store under this branch model.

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

⛔ Read [`references/release-refused.md`](references/release-refused.md) when the release refuses
or fails, or no exit from the tree is available.

The command's `status:` line says what became of the item's status, and the reply carries it as it
came back. After a landing it reports that nothing was asked, the item's move being the merge's.
A claim given up with its work unlanded asks for the step back the project rules for it, and moves
nothing where it rules none —
[`§ 10`](../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item).

The command reaches the published ref too, and which of step 8's three arms applied decides whether
it may. Under `procedure` this is where the ref goes, step 8 having left it standing. ⛔ Read
[`references/published-ref.md`](references/published-ref.md) when the project states
`delete_branch: host` or `never`, before the command runs.

What then removes it is the other carrier of the same rule, named here and not performed: under
[`§ 10 → Pruning a tree whose branch has landed`](../../config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed)
a tree whose branch has landed is reaped on the event that opens a session as well as on the merge.
That is not a licence to skip this step: the sweep exists for the landings this role never saw — a
change merged in the host's web interface, or in another session.

### The shared checkout after the merge

Once the release was tried, whether or not it succeeded, the shared checkout is brought up to the
merge, under every `merge.mode` and whoever merged, by
[`§ The loop → The shared checkout after a merge`](../../config/schema/03-the-loop.md#the-shared-checkout-after-a-merge).
`<skills-root>` is the shared checkout's own now, the tree being gone:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prune.py" host-merged forward --change <owner>/<repo>#<number> --skills-root <skills-root>
```

The reply carries its line as it came back. ⛔ An exit of 1, 2 or 4 is the checkout's own outcome:
the landing, the item's move and the release stand as they were read. A `--local` landing runs none
of it.

### The batch this landing may close

Once the merge is read back, this role reads whether the landing closed a batch of work a person is
asked to QA.
[`§ 58`](../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#58-the-batch-a-person-is-asked-to-qa-and-the-verdict-recorded-per-item)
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

⛔ Read [`references/qa-batch.md`](references/qa-batch.md) when it exits 0, when it lists an item
under `owed`, or when a person's verdict on a batch arrives.

### The landing's artifact

A landing is an occasion a save is owed at, and this role writes it, so no separate save is owed
after a clean landing. ⛔ Read [`references/landing-artifact.md`](references/landing-artifact.md)
when step 8 read the merge back, once the release and the batch reading are in, before the reply.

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
