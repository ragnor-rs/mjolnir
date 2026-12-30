# Review: fixing and pushing, step 5

## A design correction the conversation carried, step 3

**A design correction the person gave anywhere in the conversation step 3 read, and that the
project's record does not already carry, is recorded in this pass with the fix step 5 writes
for it**, by
[`§ 59 → A correction a person gives`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-correction-a-person-gives-and-where-it-goes), which
states what counts as one. The rule is appended to the project's record in the tree and committed
with the fix under step 5, so the person reads its wording in the same diff:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" record --rule "<the rule, as one sentence>" \
  --applies-to "<its subject, in a few words>" --case "<the case it came from>" \
  --given-on "<the change>" [--replaces "<the rule it changes>"] --root <work-root>
```

The record is read first, since the implementing role may have written the same correction on a
return. It exits 3 where the project keeps no record, and the reply then names the rule in its
notes.

## 5. Fix what it found, and push it

⛔ **Under this item, in this pass.** [*Nothing is
deferred*](../../../config/schema/03-the-loop.md#nothing-is-deferred) rules it: a finding is fixed in this change,
firing or dormant, and whatever outcome it could be argued to belong to. A dormant finding the QA
critic's pass kept is fixed in a commit of its own, and only the person's own decision leaves one,
by [`§ 48`](../../../config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass). ⛔ **This role never
enters the filing role for a finding of its own**, and no exception admits one. A change can merge
carrying its own list of open items, which is why the completeness statement is read back by a gate
rather than asserted here.

- **Only what the review flagged.** No adjacent refactor, no reformatting, no speculative
  abstraction — the minimum change that answers the finding. This bounds the findings and not the
  reds: a check that fails is fixed wherever it lives, which is step 8's rule.
- **A finding disagreed with is answered, not dropped.** Say why on its thread and let whoever
  raised it close the thread; silence reads as agreement and leaves the record wrong.
- ⛔ **A finding with two readings is settled or carried to the merge ask, never asked mid-fix**, by
  [`§ The loop → A design question is asked before the first edit`](../../../config/schema/03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it).
  Picking one silently is the same defect as deferring it. It is held first to
  [the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked),
  by `research.py choice` with `at` reading `edit`: one that passes is taken and listed.
- ⛔ **A fix that changes a planned line or a written scenario** is settled as the implementing role
  settles one, by [`test-change.md`](../../implement/references/test-change.md), before it is
  pushed, and `research.py changed` exits 0 on the fix commit.
- **A finding that no check would have caught is a gap in the plan**, not only a defect in the
  change: the plan gains the check it should have had.

The commit is entirely [`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#6-commit-behaviour)'s — staging, the message
mechanism, the style, and the [authorship
rule](../../../config/schema/09-s6-commit-behaviour.md#authorship-is-procedure-not-configuration) that bars a generated-by
marker from the message as it bars one from the change's body. The staging mode read is this
role's own entry, staging being per role
([`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#what-staging-is-per-and-the-two-rules-that-hold-regardless)). ⛔
**Once the branch is pushed, a fix is a second commit** — never an amend and a force push.
⛔ **A conflict, or a base that moved ahead, is taken by merging the base into the item branch
and pushing** — never a rebase, which rewrites the change's commits and needs a force push the
guard refuses ([`§ 2 → Which way history moves`](../../../config/schema/05-s2-code-host.md#which-way-history-moves-between-an-item-branch-and-its-base)).
Rewriting an open change's history is not implied by *review this*.

Before each fix commit, ask what the branch admits, with the staged paths
([`§ 6 → What a commit may contain on a given branch`](../../../config/schema/09-s6-commit-behaviour.md#what-a-commit-may-contain-on-a-given-branch)
states the verdicts):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --commit-rule-for <the staged paths> --on-branch <the change's branch> \
  --ahead <every path the branch's unpushed commits carry>
```

`--ahead` is given with no path where nothing is unpushed. This role's push puts the change in
front of review, so it reads `push_for_review` rather than `push`: both commits are pushed where it
is true, and where it is false the push is not made, which is a stop naming the rule.

A path left out is named on the reply. A `stop` is a finding this pass cannot commit, and the reply
names its paths.

⛔ **A fix, or a base merged in, that changed any file the change or its documents touch puts the
reading of the documents out of date**, by [`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-the-result-is-bound-to). Before the fix commit, or after the merge,
take [`product-documents.md`](../../implement/references/product-documents.md) again over the tree and keep the result for each item the change
carries; after it, read the documents again by [`diff.md`](diff.md) and keep this role's own reading.

⛔ **Then the checks this push would start are run on that commit, before it is pushed**, for a fix
and for a base merged in alike, by [`§ 18 → The checks a push starts, run here before it`](../../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it). Start
it in the background and go on when it ends:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_checks.py" run --root <work-root> --skills-root <skills-root>
```

Where a check fails, fix it and run it by itself with `--check <check>` before the next commit.
Its exits are those [the opening role reads](../../finish/references/open-the-change.md#the-tests-the-change-affects-and-then-the-checks-this-push-starts). What `local_checks.py report` says is quoted in this
pass's reply.

⛔ **Then the tests the change affects and the item's end-to-end scenarios are run at that commit,
before it is pushed**: the fix put every kept result out of date, and the merge is not offered until
they are taken again
([`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)).
The tests first, started in the background, with the exits [the opening role
reads](../../finish/references/open-the-change.md#the-tests-the-change-affects-and-then-the-checks-this-push-starts):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_tests.py" --skills-root <skills-root> run --root <work-root>
```

For the scenarios, the command and what each exit means are [the opening role's](../../finish/references/open-the-change.md#the-items-end-to-end-scenarios-before-the-change-is-opened),
with the push in place of opening the change; on 1 this pass fixes the code and commits again. Where
the project reads how much a change can break, the command reads it again over the fix and runs what
it now owes. A no the person gave at an earlier commit does not hold at this one. On
4 the host's run needs the push: push the fix, then run the command again before this review ends.

⛔ **Then push, and check the upstream before doing it.** A branch cut without tracking disabled
tracks the **base**, so a bare push writes to the base. This role pushes to a branch somebody else
published, which is the case where the hazard is least expected:

```bash
git -C <work-root> rev-parse --abbrev-ref --symbolic-full-name @{upstream}
```

An upstream naming this branch's own remote branch is the wanted state. One naming the base is the
hazard — clear it, push by naming the remote branch explicitly, and say in the reply it was found
set. A fix that is committed and not pushed is a fix the host cannot see, and step 8's second
precondition then answers about the commit before it.

A local check reads the working tree, which is not what gets committed: edits made after files were
staged pass every local check and are left out of a commit that takes the index. ⛔ **So the tree
the checks ran against is the tree that is committed**: nothing unstaged when they run, or the
verdict belongs to [`§ 10`](../../../config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s wrong tree one
level down.

⛔ Where the project reads a change's radius, it is read again after the push, by
[`radius.md`](radius.md): a fix that reaches further than the change did can owe another critic
before the review ends. Where the project gives critics areas, the areas are read again too, by
[`areas.md`](areas.md).

⛔ **Then each listed choice is read again at the new head**, by [`diff.md`](diff.md), and **the
`Evidence` and `Choices taken without asking` sections are rendered again and written back to the
change**, by step 8b, before this review ends: the ones on the change answer the commit before the
fix.

A fix invalidates every observation made before it, because it changed the thing they were made
against — which is why step 6 re-runs **from the top** rather than only over what the fix touched:
the check a boundary fix breaks is the one the finding never named (4b).
