---
name: deploy
description: Puts what has landed onto one of the project's deploy targets and moves the items it carried. Use when asked to deploy, to release, to ship to staging or production, to publish a batch, or to put the current branch on an environment.
argument-hint: "[<the target's name>] [<a choice>=<a value> ...]"
---

# Deploy to one of this project's targets

The outcome is a target carrying what was deployed, **read back rather than reported off an exit
status**, and every item the deploy carried moved exactly one role forward — with all it did not
carry, verify or finish named in the reply.

This role states no host, service, credential, build step or health check: each is the project's,
reached through what its target states, by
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

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

A project stating `deploy: []` is a **stop naming that key** — a stated configuration by
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes),
not a gap, and never an invitation to improvise a command.

What the shell holds is the starting role's report, once per item, and is not re-read; what this
role could not establish goes in step 10.

## 2. Which target

**Named on the invocation** — the argument is the target's `name`; one the facet does not carry
is a stop listing those it does. ⛔ **A target the entry states as `not_implemented` is a
stop too, with the entry's own reason**, which step 3's reader returns as its refusal — named and
planned, by
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by), rather than misspelled.

**Nothing named** — ⛔ **ask, with the targets as the options.** A project carrying one target still
gets the question, because the ask in step 5 is about *this deploy* and a target chosen silently is
a deploy nobody named. Whether a target is live is the entry's own `not_live`, never inferred from
its name, and the reply says which the entry stated.

**Which repository the act is in is the entry's `code_root`**, by
[`§ 33 → Which repository a target's act happens in`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#which-repository-a-targets-act-happens-in)
— never the item, the branch or the first of § 1's roots — and every call addressing a repository
names it. A project carrying one repository states none, and every call names that root.

⛔ Read [`references/choices-and-grouping.md`](references/choices-and-grouping.md) when the entry
declares `choices` or names a grouping. Otherwise every `--choose` and `--grouping-value` below is
omitted, and a target naming no grouping refuses the latter.

The item side comes from the port:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py"
```

Of its fallbacks
([`§ 3`](../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)): with
`read_item` unavailable the batch is reported unverified, not assembled from what the command
alone said; with `set_state` unavailable every move is reported for whoever makes it.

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

  `--choose` is repeated per choice, and per value of a choice taking several. A refusal is a
  **stop before the go**, naming what the target allows — never retried with another value.

  It returns what to run, where, and whether that directory is there; a root reached through a
  form alone is `unestablished`, not absent, and never retried at the code root. For a dispatch
  the question is whether [`§ 2`](../../config/schema/05-s2-code-host.md#2-code-host)'s `checks`
  carries the workflow and the host's own registry answers for it. ⛔ **Absent either way is a
  stop with the thing named**, before the target is confirmed.

  No `--root` is passed: the reader resolves the command in the entry's own `code_root`
  ([§ 1](../../config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root)).
- **Every `requires` the entry states**
  ([`§ 16`](../../config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran))
  is reported present or **named as absent**.
  ⛔ **An absent one is never worked around** — a store the repository may not hold is
  [`§ 28`](../../config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s shape, and a
  file written empty in its place is worse than no deploy.
- **The tree is read and left alone** — sessions may share a checkout. What is uncommitted is
  reported, and
  [`§ 10`](../../config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s rule decides
  what a verdict taken here is about.
- ⛔ Read [`references/tree-condition.md`](references/tree-condition.md) when the entry states a
  `tree`. A target stating none is reported so, never as conditions met.
- **The commit this deploy serves is established, written whole**: the one the invocation names,
  else the one the entry's `ref` names on the host (`dispatch`, `by_hand`) or the code root's
  checked-out commit (`command`). Step 5 shows it; step 4a hands it to the batch. One nothing
  established is reported unestablished, never guessed.
- **A command target refused on an exclusive resource**
  ([`§ 10`](../../config/schema/13-s10-branch-model.md#exclusive-resources)) has not failed: it is
  retried once one frees, and the reply says it waited.
- ⛔ Read [`references/live-data-plan.md`](references/live-data-plan.md) when the entry carries a
  live data step. A target carrying none skips step 5a.

## 4. The batch, what the item side of it is, and what the changes owe

**4a. The batch.** ⛔ **Two sources and neither alone is the batch**, by
[`§ 33 → The batch`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong):
the entry's `batch` command names the candidates, and each candidate's **role is read from the
tracker at the point it is advanced** in step 8 — never from a value read here.

- **Run through the carrier, never by hand**: what it is handed is § 33's, the match mechanical
  ([`§ 33 → What the batch command is handed`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-batch-command-is-handed-and-what-its-answer-is-matched-against)):

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/batch.py" run --target "<the entry's name>" \
    --commit "<the commit this deploy serves>" --choose "<a choice's name>=<a value>" \
    [--grouping-value "<the grouping's own value>"]
  ```

  `--choose` is what step 3 was handed; `--commit` is the object name step 3 established, omitted
  only where none was — a command placing `{deploy:commit}` is then refused, a stop before the go.
- **Each purpose's answer is reported as it came back**: handed, carried, every item handed and
  not returned (with its title), every identifier returned and not handed, every one the port
  could not place, every one the tracker did not answer about (**unanswered**, never dropped). A
  backlog read at its bound is possibly short.
- **A refusal or a failed run is a stop before the go**: an unread batch, never an empty one.
- **`advances: none` still reports its batch** where a command is stated; with none, the reply
  says the deploy carried no readable set, not that it carried nothing.

⛔ Read [`references/grouping-and-precondition.md`](references/grouping-and-precondition.md)
when the entry names a grouping or states a `requires_role` other than `none`: the publishing
set and the precondition, both read before step 5's go. ⛔ Read it too where the entry states
`excludes`, under any `requires_role`: the reply names what that left out.

**4b. What the changes in the batch owe this target**, where
[`§ 20`](../../config/schema/23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry)
puts it; `body_sections: []` is a stated configuration, not a change that owed nothing.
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

**The `after` steps wait for step 7**, where § 33 puts them; step 5's ask shows them as owed.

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
`dispatch`.

## 7. Verify, then perform the `after` steps step 4b collected and the target's own

⛔ **What came back is not what was delivered.** A command that exited zero, a build the host
reported successful and a run that concluded green are each a fact about the invocation —
[`§ 29`](../../config/schema/32-s29-the-hosts-run-operations.md#a-dispatch-is-the-only-write-and-it-carries-its-own-go) states it
for a dispatch and
[`§ 33`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-a-deploy-verifies-and-what-it-reports) states it for this role.
What a run delivered is read from its **log**, through the port's own operation, and reported
**unverified** where there is none.

- **What is read is named.** For a suite, which tiers ran is
  [`§ 31`](../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all)'s
  classification, launching them the reviewing role's
  ([`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)):
  a skipped one is *the gate did not run*, not *the gate passed*.
- ⛔ Read [`references/figures.md`](references/figures.md) when the target states `figures`.
  Where it states none, every outcome goes to `--advance-for` below unchanged.
- **Whether the verification holds the advance is the carrier's verdict.** Every check read is
  handed over with its outcome, in
  [`§ 33 → What an advance requires`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-an-advance-requires-and-what-holds-it)'s
  vocabulary; a required check nothing reported is handed over as nothing, never `passed`:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" \
    --advance-for "<the target>" --reading "<check>=<outcome>" --reading "<check>=<outcome>"
  ```

  **What it reports holding is held**: the target is deployed either way; what is withheld is the
  batch's advance, never the grouping's mark. Required checks and their default are § 33's.
- ⛔ Read [`references/after-steps.md`](references/after-steps.md) when step 4b collected an
  `after` step.
- ⛔ Read [`references/after-verified.md`](references/after-verified.md) when the entry states
  `after_verified`.

## 8. Advance the batch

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
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else).
What this section lists takes the form and place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes)
states. A go is asked for in the pass and a wait waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).
Register and language are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)'s,
with a table where the content enumerates. The reply also carries what a reference read names.

- **the verdict, as the outcome sentence** — deployed · deployed with items held · deployed with
  the grouping still open · handed over · stopped, and on what;
- **the target by name, and whether the entry states it live** — never the name alone;
- what was resolved — the project, the configuration file, and **which of
  [`§ 1`](../../config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository)'s
  repositories the act is in, off the entry's `code_root`**, with the slug it resolved to — or,
  where the project carries one, that it states none;
- **what was invoked**, in the entry's shape, and for `by_hand` **that no deploy was made** with
  everything handed over;
- **every choice, its value, whether chosen or default, and any warning declared for it** — on a
  target asked for no go, the only place they are shown;
- **how the delivery was established** — what was read, and from where; never an exit status;
- **every item advanced**, and **every item in the batch that was not**, with what held it —
  including every item the tracker already held at or past that role;
- **every candidate the tracker answered differently about**, every item handed and not returned,
  and **where the backlog went unread, that the command is the batch's only source of candidates**;
- **every step collected out of a change** — its section and change, placing, answerer, and whether
  it ran, is running (with its readings), was answered, or is **unperformed**; **an `unheld`
  section as a step this role could not establish either way**; **which items an `after` step
  holds**, and on what;
- **whether the verification held the advance** — each check `--advance-for` reported, its
  outcome, whether required, which hold;
- **what the entry states none of, said as that and never as a check that passed** — no tree
  condition, `requires_role: none`, no `figures` (none read, not none reported), no
  `after_verified`, no check named (§ 33's default governed), and no live data step, by
  [`§ 35`](../../config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under),
  never left out;
- **what was not verified**, named rather than omitted
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)):
  every skipped scenario, every tier that did not run, everything a log did not cover;
- **what the deploy left standing** — a version spent, a branch ahead of what the target serves,
  work queued behind the command that queued it;
- anything that needs the person running this, **asked with the options**
  ([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)): a target that
  could not be chosen, a precondition nobody can supply, a batch nothing could assemble.

## What this carrier is

```yaml
# carrier: deploy
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
