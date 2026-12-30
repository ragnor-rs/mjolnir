---
name: deploy
description: Puts what has landed onto one or more of the project's deploy targets and moves the items it carried. Use when asked to deploy, to release, to ship to staging or production, to publish a batch, or to put the current branch on an environment.
argument-hint: "[<the target's name> ...] [[<a target>.]<a choice>=<a value> ...]"
---

# Deploy to one or more of this project's targets

The outcome is a target carrying what was deployed, **read back rather than reported off an exit
status**, and every item the deploy carried moved exactly one role forward — with everything it did
not carry, did not verify and did not finish named in the reply.

This role states no host, no service, no credential, no build step and no health check. Every
one of those is the project's, reached through what its target states, by
[`§ What the procedure models`](../../config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).

⛔ **The facet is [`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
and this file states none of it again.**

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

## 1. Resolve, and say what was resolved

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets deploy language carriers statuses body_sections
```

⛔ In the same request as the reader, each a call of its own: step 2's `port.py`, and
`references/several-targets.md` where the invocation names more than one target. None is acted on
before the reader's `unavailable` list is read
([`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)).

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

A project stating `deploy: []` is a **stop naming that key** — it deploys nothing through this
procedure, which
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) makes a stated
configuration rather than a gap, and never an invitation to improvise a command.

What the shell holds is reported by the starting role once per item and is not re-read here;
this role reports every value it could not establish, in step 10.

## 2. Which target

**Named on the invocation** — the argument is the target's `name`, and a name the facet does not
carry is a stop listing the names it does. ⛔ **A target the entry states as `not_implemented` is a
stop too, with the entry's own reason**, which step 3's reader returns as its refusal — named and
planned, by
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by), rather than misspelled.

**Several named** — ⛔ Read [`references/several-targets.md`](references/several-targets.md)
when the invocation names more than one target, before step 3: they are one run, and the batch
advances once, after the last of them is verified.

**Nothing named** — ⛔ **ask, with the targets as the options.** A project carrying one target still
gets the question, because the ask in step 5 is about *this deploy* and a target chosen silently is
a deploy nobody named. A target is not picked by what it is called: whether it is live is the
entry's own `not_live`, read there and never inferred, and the reply says which the entry stated.

**Which repository the act is in is the entry's `code_root`**, by
[`§ 33 → Which repository a target's act happens in`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-repository-a-targets-act-happens-in)
— read off the target and never off the item, the branch or the first of § 1's roots. Every
call below that addresses a repository names it: the command root resolved in step 3, the workflow
and the ref a dispatch is made against, and the runs read in step 7. Where the project carries
one repository the entry states none, and every call names the one root there is.

⛔ Read [`references/choices-and-grouping.md`](references/choices-and-grouping.md) when the entry
declares `choices` or names a grouping. Otherwise every `--choose` and `--grouping-value` below is
omitted. `--grouping-value` is omitted on a target naming no grouping, which refuses one.

The item side comes from the port:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py"
```

Of its fallbacks
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)): where
`read_item` is unavailable the batch is reported unverified, not assembled from what the command
alone said; where `set_state` is unavailable every move is reported for whoever makes it.

## 3. Preflight, which writes nothing

⛔ **Nothing is staged, nothing is checked out and nothing on any machine is touched.** The rule and
its one exception are
[`§ 33 → What runs before the target is confirmed`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-runs-before-the-target-is-confirmed-and-what-it-may-not-do);
this step runs it.

- **What is about to be invoked is established first**, by the reader:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --deploy-target "<the entry's name>" \
    --choose "<a choice's name>=<a value>" [--grouping-value "<the grouping's own value>"]
  ```

  `--choose` is repeated per choice, and per value of a choice that takes several; it is omitted
  where the run chooses nothing. A refusal here is a **stop before the go**, naming what the target
  allows — never retried with a value nobody asked for.

  What comes back is what to run, the directory to run it in and whether that directory is there.
  A root reached through a form alone comes back `unestablished`, not absent, which is
  reported against the root and never retried at the code root. For a dispatch the same question
  is whether the workflow is one [`§ 2`](../../config/schema/05-s2-code-host.md#2-code-host)'s `checks` carries
  and whether the host's own registry answers for it. ⛔ **Absent either way is a stop with the
  thing named**, before the target is confirmed.

  No `--root` is passed: the reader reads the entry's own `code_root` and resolves the
  command in that repository ([§ 1](../../config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)).
- **Every `requires` the entry states is read.**
  [`§ 16`](../../config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)
  states what that list is; this step reports each as present or **named as absent**.
  ⛔ **An absent one is never worked around** — a store the repository may not hold is
  [`§ 28`](../../config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s shape, and a
  file written empty in its place is worse than no deploy.
- **The tree is read and left alone.** What is uncommitted is reported, and
  [`§ 10`](../../config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s rule decides what a verdict
  taken here is about. Several sessions may share one checkout, so a preflight that staged
  anything would be staging somebody else's work.
- **And held to what the entry's `tree` states**, which is
  [`§ 33 → What the tree must be`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-tree-must-be-for-the-deploy-and-for-the-advance)
  and is read by its own carrier:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_tree.py" --target "<the entry's name>" \
    --at-commit "<the commit this invocation names>"
  ```

  `--at-commit` is passed only where the invocation names a commit, and is never filled in
  with the tree's own. Exit 1 is a **stop before the go**, every condition not met named with what
  the tree held; exit 4 lets the deploy run and holds every advance, which step 5 shows and step 8
  reads again; exit 3 is a target stating no condition, reported as that and never as conditions
  met; exit 2 is a configuration that could not answer, and a stop before the go naming it.
  ⛔ **Nothing is fetched or pulled to meet a condition** — that is the project's own command,
  run before the deploy is asked for.
- **The commit this deploy serves is established, written whole**: the one the invocation names,
  where it names one, and otherwise read where the act itself reads it — the commit the entry's
  `ref` names on the host for a `dispatch` or a `by_hand` target, and the commit the code root is
  checked out at for a `command` target. It is what step 5 shows as what is being deployed and
  what step 4a hands the batch. One nothing could establish is reported unestablished, never
  guessed.
- **A command target may contend on something the project declared exclusive**
  ([`§ 10`](../../config/schema/13-s10-branch-model.md#exclusive-resources)). A refusal there is not a failure: the
  deploy is retried once one frees, and the reply says it waited.
- **Where the entry carries a live data step, its own plan is taken here** — read-only, by
  § 35's own carrier, because establishing what is about to be invoked reaches those commands as it
  reaches the entry's:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/live_data.py" plan --target "<the entry's name>" \
    --choose "<a choice's name>=<a value>" [--grouping-value "<the grouping's own value>"]
  ```

  `--choose` is exactly what this step was handed above, and every call to the carrier below takes
  the same flags: a step whose side is a choice is resolved by them, and a reading taken under one
  selection licenses no write handed another
  ([`§ 35`](../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-side-chosen-for-one-run-and-the-go-that-names-it)).

  It runs none of them. It exits 3 where this target writes no live data, the ordinary case: the
  deploy is what § 33 states, step 5a does not run, and the reply says the target states no step,
  not that the step found nothing to do. A step the configuration could not be read for is a
  **stop before the go**, named with the key.

## 4. The batch, what the item side of it is, and what the changes owe

**4a. The batch.** ⛔ **Two sources and neither alone is the batch**, by
[`§ 33 → The batch`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong):
the entry's `batch` command names the candidates, and each candidate's **role is read from the
tracker at the point it is advanced** in step 8 — never from a value read here.

- **The command is run through the carrier and never by hand**, because what it is handed is
  § 33's and the match is mechanical
  ([`§ 33 → What the batch command is handed`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against)):

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/batch.py" run --target "<the entry's name>" \
    --commit "<the commit this deploy serves>" --choose "<a choice's name>=<a value>" \
    [--grouping-value "<the grouping's own value>"]
  ```

  `--choose` is exactly what step 3 was handed, so the batch is asked about the values the go
  shows; `--commit` is the object name step 3's preflight established, and it is omitted only
  where nothing was established — a command placing `{deploy:commit}` is then refused, which is a
  stop before the go, not a value to supply.
- **Each purpose's answer is reported as it came back**: what was handed, what was carried, every
  item handed and not returned (in the role, and not in what this deploy carries) with its title,
  every identifier returned and not handed, and every one the port could not place. Where the
  backlog went unread the reply says the command is the only source of candidates, so that
  *nothing owed* and *nobody looked* are not one sentence; a backlog read at its bound is
  reported as possibly short.
- **A refusal or a failed run is a stop before the go**, named as it came back: a command that
  failed is an unread batch and never an empty one.
- A candidate the tracker does not answer about is reported **unanswered**, never dropped.
- **An entry whose `advances` is `none` still has a batch worth reporting** where the project
  states a command, and has none where it does not — in which case the reply says the deploy
  carried no readable set, not that it carried nothing.

⛔ Read [`references/grouping-and-precondition.md`](references/grouping-and-precondition.md)
when the entry names a grouping or states a `requires_role` other than `none`: the publishing
set and the precondition, both read before step 5's go. ⛔ Read it too where the entry states
`excludes`, under any `requires_role`: the reply names what that left out.

**4b. What the changes in the batch owe this target**, where
[`§ 20`](../../config/schema/23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry) puts it: a section
one role writes and this one collects out of every change the batch carries, then performs where
each entry's `when` puts it —
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-change-in-the-batch-owes-this-target-and-where-the-step-falls)
states which. A project whose `body_sections` is `[]` has nothing to collect, which is a stated
configuration, not a change that owed nothing.
⛔ Read [`references/collect-sections.md`](references/collect-sections.md) when the project's
`body_sections` is not `[]`.

**Then the `before` steps are performed, and this is the last thing that happens before the go.**
⛔ **Nothing is invoked while one stands unperformed**, by § 33's own table:

| the entry says | what this step does |
|---|---|
| `answered_by: procedure` | runs what the section states, as the section states it, and reports what it printed — ⚠️ **no key places a step's own command**, so a section stating one states where it runs ([`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-change-in-the-batch-owes-this-target-and-where-the-step-falls)) |
| `answered_by: human` | ⛔ **asks**, showing the step, the change it came out of and the target — and ⛔ **silence is not a yes**: the step stays unperformed |

⛔ Read [`references/before-steps.md`](references/before-steps.md) when the collecting reading
reports a `before` step.

**The `after` steps are not performed here** and are carried to step 7, which is where § 33 puts
them — reported now so that step 5's ask shows what the deploy still owes once it has run.

## 5. Ask, once, where the act is the person's

⛔ **One question, for this deploy, and the entry's `not_live` decides whether it is put.**
The test is
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s —
whether the act is the person's — and
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live) is where this role reads the
answer. An approval obtained for another ref, another input or another batch is not one for this.

| the entry says | what this step does |
|---|---|
| `not_live: false` | **asks**, and silence is not a yes: nothing happens, and the reply says the question went unanswered |
| `not_live: true` | **does not ask** — the session is the only user of what it is about to touch, and a question there is the interruption § The loop retired |
| any target reached by `dispatch` | **asks regardless**, because § 29's refusal sits on the operation and reads no facet |

⛔ Read [`references/the-go.md`](references/the-go.md) when the table above has this step ask.

Inside a run of [`§ 63`](../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-fix-the-new-deploy-and-the-go)
this role is entered once for each round of fixes and asks each time: ⛔ a go given for an earlier
round does not cover this deploy, and neither does the start of the run. Outside one it asks as
above, for the one deploy. ⛔ This role never enters
[`skills/check-and-fix-deploy/`](../check-and-fix-deploy/) after a deploy: the reply may name it, and
a person starts it.

## 5a. The live data step, where the target carries one

⛔ Read [`references/live-data.md`](references/live-data.md) when the entry carries a live data
step, which step 3's `live_data.py plan` ran for and answered with a plan rather than exit 3.

## 6. Invoke what the target states

⛔ **Whichever shape `invoke` states, and this role chooses none of them**
([`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by)).

| the entry says | what happens here |
|---|---|
| `command` | the command **step 3 printed** is run **whole**, in the directory it printed; nothing is prefixed to it, nothing is read out of it, and ⛔ no choice is put into it by hand. Where the entry states a background run, it is started as below instead |
| `dispatch` | the run is asked for through the port, against the entry's `ref` and carrying every input step 3 printed |
| `by_hand` | ⛔ **nothing is run.** The workflow, the ref and every input are handed over, and the reply reports **no deploy made** |

⛔ Read [`references/background-run.md`](references/background-run.md) when step 3's resolution
carries a `background` block: the command is then not run here at all.

⛔ Read [`references/dispatch.md`](references/dispatch.md) when the entry's `invoke` is
`dispatch`, or when any call in this step or step 7 goes to the runs port.

## 7. Verify, then perform the `after` steps step 4b collected and the target's own

⛔ **What came back is not what was delivered.** A command that exited zero, a build the host
reported successful and a run that concluded green are each a fact about the invocation —
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#a-dispatch-and-a-re-run-are-the-only-writes-and-each-carries-its-own-go) states it
for a dispatch and
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-deploy-verifies-and-what-it-reports) states it for this role.
What a run delivered is read from its **log**, through the port's own operation, and reported
**unverified** where there is none.

- **What is read is the project's and is named, not described.** Where the verification is a
  suite, which tiers ran is
  [`§ 31`](../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s
  classification and launching them is never this role's
  ([`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)):
  report which ran, by name, and report one that skipped as *the gate did not run*, not as *the
  gate passed*.
- ⛔ Read [`references/figures.md`](references/figures.md) when the target states `figures`.
  Where it states none, every outcome goes to `--advance-for` below unchanged.
- **Then whether the verification holds the advance, which is the carrier's verdict.** Every check
  the delivery was read for is handed over with its outcome, in the vocabulary
  [`§ 33 → What an advance requires`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-an-advance-requires-and-what-holds-it)
  states, and a check the target requires that nothing reported is handed over as nothing,
  never as `passed` — the carrier reads it as `unread`:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" \
    --advance-for "<the target>" --reading "<check>=<outcome>" --reading "<check>=<outcome>"
  ```

  **What it reports holding is held**: the target is deployed either way, and what is withheld is
  the advance of the batch, never the target and never the grouping's mark. Which checks a target
  requires, and the default where it names none, are § 33's.
- ⛔ Read [`references/after-steps.md`](references/after-steps.md) when step 4b collected an
  `after` step.
- ⛔ Read [`references/after-verified.md`](references/after-verified.md) when the entry states
  `after_verified`.

## 8. Advance the batch

⛔ **In a run naming several targets this step runs once, after the last of them**, as
[`references/several-targets.md`](references/several-targets.md) states.

⛔ **An entry whose `advances` is `none` moves nothing, and this step does not run.** The batch is
still reported, and the reply says the target writes nothing on an item.

⛔ Read [`references/advance.md`](references/advance.md) when the entry's `advances` is anything
but `none`.

## 9. Mark the grouping released, where the entry publishes one

⛔ **A target whose `publishes` is `false` marks nothing, and this step does not run** — the reply
says the target publishes no grouping.

⛔ Read [`references/release-mark.md`](references/release-mark.md) when the entry's `publishes`
is `true`.

## 10. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else). What this section
lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states
for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

Register and language are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)'s, with a table where the
content enumerates. The reply also carries what a reference read names.

- **the verdict, as the outcome sentence** — deployed · deployed with items held · deployed with
  the grouping still open · handed over · stopped, and on what;
- **the target by name, and whether the entry states it live** — never the name alone;
- what was resolved — the project, the configuration file, and **which of
  [`§ 1`](../../config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s repositories this
  target's act is in, read off the entry's own `code_root`** and named with the repository slug it
  resolved to. Where the project carries one, that it states none and there is one answer;
- **what was invoked**, in the shape the entry states, and for `by_hand` **that no deploy was
  made** along with everything handed over;
- **every choice, the value taken, whether it was chosen or is the default, and any warning declared
  for it** — which on a target asked for no go is the only place they are shown;
- **how the delivery was established** — what was read, and from where. Never an exit status
  standing in for it;
- **every tree condition the entry states, whether it was met, what the tree held and what it
  stopped** — or that the entry states none;
- **every item advanced**, and **every item in the batch that was not**, with what held it —
  including every item left alone because the tracker already held it at or past that role;
- **every candidate the batch command named that the tracker answered differently about**, every
  item it was handed and did not return, and **where the backlog went unread, that the command is
  the batch's only source of candidates**;
- **the grouping this target was scoped to, and whether it was read** — never its length alone;
  the value it was read at, and where that value came from (the tracker's own mark, or this role's
  invocation);
- **whether the grouping was marked released** — marked, **refused** with the writer named, or
  **still open with the step and the address handed over**, which is the capability absence and
  not a failure. Reported beside the items' own outcome and never folded into it;
- **the precondition, where the entry states one** — the role required, and **every item short of
  it with the role it stands in**, plus every item the answer could not place. Where the entry
  states `requires_role: none`, that there was none, not that one passed;
- **every item the target's `excludes` left out**, with the label or type that left it out, as
  neither held against the bar nor advanced — or, where the backlog went unread, that nothing it
  would leave out could be found;
- **every step collected out of a change** — the section it came from and which change, where its
  entry placed it, who its entry says answers it, and whether it ran, is still running with its
  readings, was answered, or is **unperformed**. Unanswered is reported as unanswered, and
  **a section the collecting reading reported `unheld` is reported as a step this role could not
  establish either way**;
- **every step the target runs after its verification** — its name, who performed it, and its
  outcome, or that it did not run and why: the verification not clean, or an earlier step that
  stopped the sequence. A step that failed is reported with what it left standing and never as a
  failed deploy; where the entry states no `after_verified`, that it states none;
- **what a `before` step stopped, where one did** — the step, the change, and that nothing was
  invoked, which is not a deploy that failed; and **which items an `after` step is holding**,
  with what each waits on;
- **what was not verified**, named rather than omitted
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)): every skipped
  scenario, every tier that did not run, and everything a log did not cover;
- **every check's figures**, as `figures.py` returned them — each figure's value beside its
  check's outcome, each one unread named as unread with why, which figures carry a bound, and
  every outcome a bound lowered; and where the target states no `figures`, that none were read
  rather than that no check reported any;
- **whether the verification held the advance** — every check `--advance-for` reported, its
  outcome, whether the target requires it, and which hold; and where the target names no check,
  that § 33's default governed, not that every check passed;
- **the live data step, where the target carries one** — that the dump was verified and by what, or
  that the step takes none and why, whether a preview ran and where its output is, whether a
  rehearsal ran at all, what its output was read as, which order was taken and whether the
  configured one was overruled, and whether the write ran or was handed over — per step, by name,
  where the target lists several, with the writes made and not made. A target stating no step says
  so, by
  [`§ 35`](../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under),
  and is never left out;
- **what the deploy left standing** — a version spent, a branch ahead of what the target serves,
  work queued behind the command that queued it, and **what a live store is left holding** where
  the write ran and failed;
- anything that needs the person running this, **asked with the options**
  ([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)): a target that could not
  be chosen, a precondition nobody can supply, a batch nothing could assemble.

## What this carrier is

```yaml
# carrier: deploy
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
