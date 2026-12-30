# Finish: the commit, the push and the pull request, steps 3 to 5

Contents: step 3, the commit and what the branch admits; the tests and the checks run between the
commit and the push; step 4, the push and the upstream hazard; step 5, the pull request — its title,
its base, the criteria held past the merge, the closing reference, the summary, the change's own
plan as driven, the open items, the `Evidence` section, the outward check on the body, and
`open_change.py`, the one command the change is opened through. The item's end-to-end scenarios are
run between the checks and the push.

## 3. The commit

Entirely [`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#6-commit-behaviour)'s — staging, the message mechanism, the
style, and the authorship rule that
[binds every author field](../../../config/schema/09-s6-commit-behaviour.md#authorship-is-procedure-not-configuration).

The message is held by a rail as well as by the rule,
[`§ 6 → The rail`](../../../config/schema/09-s6-commit-behaviour.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach):
a `commit-msg` hook takes tool attribution out of the message as it is written. It is not a reason
to write the message any other way, and it reaches nothing in step 5 below.

The staging mode read is this role's own entry and never another role's
([`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#what-staging-is-per-and-the-two-rules-that-hold-regardless)). This
commit rides an item's branch into a pull request, which is why this role's entry is usually the
stricter one.

Then ask what the branch admits, with the staged paths, before the commit
([`§ 6 → What a commit may contain on a given branch`](../../../config/schema/09-s6-commit-behaviour.md#what-a-commit-may-contain-on-a-given-branch),
which states every verdict and what each one does):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --commit-rule-for <the staged paths> --on-branch <the item's branch> \
  --ahead <every path the branch's unpushed commits carry>
```

`--ahead` is given with no path where nothing is unpushed. This role's push puts the change in
front of review, so it reads `push_for_review` rather than `push`: both commits are pushed where it
is true, and where it is false the push is not made, which is a stop naming the rule.

The reply names every path it left out. A `stop` is a stop of this pass, with those paths named.

A dirty tree here is **derived** from the branch model rather than configured, which is § 6's
derivation over [`§ 10`](../../../config/schema/13-s10-branch-model.md#10-branch-model)'s key. Report what was found,
state plainly that nothing was stashed or moved, and leave it alone.

## The tests the change affects, and then the checks this push starts

⛔ **The tests are run on this machine once the change is committed, and no change is opened until
they are green**, by
[`§ 31 → The tests a session runs on its own machine`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine).
They start in the background, by
[`§ 2 → A check run and a wait for one are started in the background`](../../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_tests.py" --skills-root <skills-root> run --root <work-root>
```

- **It exits 0** ⇒ every covered suite passed, or the change affects no test. Go on.
- **It exits 1** ⇒ a suite failed or executed nothing, or the run moved the tree. Nothing is pushed
  and nothing is opened: return to the implementing role with what the run printed, and run it again
  over the new commit.
- **It exits 2** ⇒ a stop, reported as it printed it.
- **It exits 3** ⇒ nothing failed, and a suite was not answered. One reading `run before the push` is
  answered by the next command: go on. So is a project no covered suite is stated for, which the
  output says: it owes no such test. ⛔ Any other suite left unanswered opens nothing, by
  [`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened):
  a stop naming the suite, why, and what the project has to configure. Never written as passed.
- **It exits 4** ⇒ the branch conflicts with its base, in the files named. Nothing failed. Do what
  [`§ 2 → A branch in conflict with its base`](../../../config/schema/05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
  lists, then run this again over the new commit.

Each line of `reply` goes in the reply as printed, with the sentence saying that no affected-tests
command is stated where one says it. The change's own plan carries each command with its count and
the commit.

⛔ **Then the checks the push would start are run on that commit**, for the change's first push and
for a base merged in alike. A suite they mirror runs whole here and was not run whole above. The
order, what each result is worth and what stops the loop are [`§ 18 → The checks a push starts, run here before it`](../../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)'s. Start it in the
background and go on when it ends:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_checks.py" run --root <work-root> --skills-root <skills-root>
```

- **It exits 0** ⇒ push. That is also the answer where the project turned the setting off.
- **It exits 1** ⇒ the output names each failed check and what it printed. Fix it in this change,
  run that check alone with `--check <check>`, whose exit is that check's alone, commit, and
  take the pass again.
- **It exits 2** ⇒ something could not be read, named; the push would be refused on the same
  reading.
- **It exits 3** ⇒ a check did not finish or got no place. Run it again: what passed is not
  repeated.
- **It exits 4** ⇒ the branch conflicts with its base, as above: the base is merged in first, and
  the pass is taken on the commit that resolves it.

The lines `local_checks.py report` prints, with the same two options, go in the reply and in the
change's own plan as they come: a check named there as not run is written as not run, with its
reason, and one left out by the change's radius with the radius and the reason, never counted as
passed. ⛔ A unit suite named there as not run lets the push go and opens nothing, as one that
printed no count does.

## The item's end-to-end scenarios, before the change is opened

A change with no item behind it has none planned, and this step is skipped for it.

⛔ **The item's end-to-end scenarios are run at the same commit, and no change is opened until they
pass**, by
[`§ 31 → The end-to-end scenarios a change runs before it is opened`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened). It
starts in the background, and this role goes on when it ends:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scenarios.py" --skills-root <skills-root> run --item <the item> --root <work-root>
```

Where the change carries a second item, the command is run for that one too, with `--carried-by <the
item the branch is cut for>`.

| Exit | What this role does |
|---|---|
| 0 | goes on: pushes, and opens the change |
| 1 | opens nothing. A missing scenario or a failed one goes back to the implementing role with what was printed; the code is what changes there. The command runs again over the new commit |
| 2 | a stop, reported as printed. A host run still going, or one not made yet, is waited for by running the command again |
| 3 | goes on, and says why nothing was owed only where the project has an end-to-end suite |
| 4 | pushes the branch, then runs the command again before opening anything |
| 5 | for a suite that costs money, makes the printed `--spends` call whole, its `--radius` included, which itself asks the person; for a workflow started by hand, puts the printed question and makes the call it names with the answer. A no is passed as `--refused`, and a later yes is passed the same way as a first one |
| 6 | a stop: the printed reason, and each way on it names, go to the person as a question |
| 7 | the branch conflicts with its base: the base is merged in first, as on exit 4 of the tests above |

Where the project reads how much a change can break, `run` reads it over the commit first and runs
more scenarios for a larger one, by [`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break):

- **The lines under `reply` go in the reply and in the change's own plan as printed**: the radius
  and why, a file no scenario covers, a missing smoke set, and how many scenarios did not run.
- **A no to the wider run leaves the change's own scenarios owed.** `--refused` keeps it, and the
  command goes on to those, asking about them on their own. ⛔ A scenario under `declined` is written
  as not run, declined by the person, and never as passed.
- ⛔ **`--refused` is passed on the person's word only**, never to make a run shorter.

⛔ Opening a draft is not a way on from any of them: a draft is an open change. A start by hand is
asked about each time.

The change's own plan carries each scenario with its count, its commit and where it ran, and names
each touched file the answer lists as reaching no scenario.

## 4. The push, and the upstream hazard

Check the branch's upstream before any push. A branch cut without tracking disabled tracks the
base, so a bare push writes to the base. The cut is the starting role's and the push is this one's,
so the check belongs here.

```bash
git -C <work-root> rev-parse --abbrev-ref --symbolic-full-name @{upstream}
```

- **No upstream** is the wanted state. The first push names its own remote branch explicitly and
  sets tracking then.
- **An upstream pointing at the base** is the hazard. Clear it before pushing, and say in the reply
  that it was found set.

The commit and the push are made in the item's tree. What the shared checkout takes instead is
[`§ 7 → A commit in the shared checkout with no claim`](../../../config/schema/10-s7-carrier.md#a-commit-in-the-shared-checkout-with-no-claim-held-at-the-call)'s.

⛔ **A conflict step 6 found, or a base that moved ahead, is taken by merging the base into the
item branch and pushing.** Never a rebase of the pushed branch and a force push, which the guard
refuses: [`§ 2 → Which way history moves`](../../../config/schema/05-s2-code-host.md#which-way-history-moves-between-an-item-branch-and-its-base).
A base that changed a file the change or its documents touch puts the reading of the documents out
of date: take [`product-documents.md`](../../implement/references/product-documents.md) again over
the merged tree, before the push.

## 5. The pull request

The rules are [`§ 6 → The pull request title and
body`](../../../config/schema/09-s6-commit-behaviour.md#the-pull-request-title-and-body) — the
summary and the change's own plan as driven, the closing reference and when it is withheld, what the
title opens with, the language and register, the authorship rule, and the body being held to
[*Nothing is deferred*](../../../config/schema/03-the-loop.md#nothing-is-deferred). What this file
carries is the shape those rules leave open.

The body carries no generated-by marker and credits no tool, and this role is the only thing holding
that. The rail under step 3 is a `commit-msg` hook, no git hook is given a pull request body, and
the host offers no equivalent — so the marker is not written here.

What the title opens with is read through the one consumer, never composed by eye. The form is
[`§ 2`](../../../config/schema/05-s2-code-host.md#what-a-pull-request-title-opens-with)'s and the gate that refuses a
title reads the same derivation; its refusal lands on the host as a red check on the change.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/title_form.py" render --item <the item's number> \
  --rest <the rest of the title>
```

- **It exits 3 where the project states no form**, which is a title that opens with no reference
  and is the ordinary case: write the title as prose and say so.
- **It exits 1 where this project's own form could not render the title asked for** — more than
  one identifier on a form admitting one, for instance — and names which.
- A change closing more than one item passes `--item` more than once, in the order the references
  are to read; the form decides whether that is allowed and the refusal says so.
- The title is held to the form again by the command that opens the change, below, and the
  title the host holds is read back by it: what the host holds is what the gate will read.

**The base is the branch the claim was cut from**, derived by the command that opens the change
from the claim's branch and the grouping value the item carries, by the same derivation that cut
the claim, and never left to the host's default —
[`§ 10`](../../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item). A refusal naming two
branches is a base the claim was cut from that the derivation no longer answers, its cause in the
refusal: the base is put to the person, and nothing is opened on either.

**A criterion only a deploy target can answer is held on the item before the change is opened,
and is never a line of its plan**, by
[`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge).
Name each one off the item's condition — a reading that needs the served stack, live traffic or a
target's data — and hold them in one call:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" hold --item <the item> \
  --criterion "<the criterion, as the item words it>" --on "<the target it is read on>" […]
```

⛔ **A figure over later sessions or later merges is held by nothing**, whatever the item asks for:
the merge closes the item, and the merge ask, or the reply where none is put, says that the figure
is not read.

Exit 4 is held with no role reading it, which the merge ask says; exit 1 and 2 are a stop naming
what it printed. An item with none holds nothing, and this step writes nothing.

**The closing reference is what `held.py closing --item <the item>` prints** — the port's
`link_for_close`, or nothing where it exits 4 because § 41 withholds it, and the body then carries
no closing reference and the reply says why. Exit 1 is the hold unread: no reference is written
until it is read.

**The summary** is what changed and why it is the answer to the item — not a list of the files
touched, which the diff already states better. One paragraph, where one will do. ⛔ It states each
design decision the route settled or carried after the first edit, in the form
[`§ The loop`](../../../config/schema/03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it)
gives. ⛔ A choice taken by
[the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
is not one of those decisions: it is listed in its own section below, and the summary does not
state it as open.

**Where the project reads how much a change can break, the summary ends on that reading**, by
[`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break).
Take it over the commits just pushed, and copy its `line` into the body as printed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" radius read --item <the item> --at diff \
  --base <the branch the claim was cut from> --root <work-root>
```

Exit 3 is a project that reads none, and the body says nothing of it. Exit 2 is a reading not taken,
and the body says so.

**The change's own plan is driven, not published.** Every line is something that was actually run,
carrying its verdict and the tree it ran in, which is
[`§ 10`](../../../config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s rule: a check
run where another tree's build is bound answers about code this branch does not contain, in the
direction that passes. A step that was not run is written as not run.

⛔ **A check a `host.checks` workflow mirrors is answered by the host's run on the pushed commit,
and its line quotes that run** — the check, the commit and the reading `settle` gave it. The
pass before the push and step 3's local tests are written beside those lines, as each was printed,
and never in the place of one. Any other local line is written only for a command no workflow
mirrors, or for a run
[`§ 18`](../../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)'s escape admits.

**The open items section states that there are none, and that statement is read back.** By
*Nothing is deferred* the count is taken where the items were raised — this body, and every thread
on the change the host can report unresolved — and the gate refuses the merge while one stands. The
section carries what the count returned.

**The `Evidence` and `Choices taken without asking` sections are rendered into the body by one
command, never written by hand**, by
[`§ 48`](../../../config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds).
Write the rest of the body to a file first, then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa.py" render --item <the item> --into <the body file> --root <work-root>
```

`--item` is given once for each item the change carries, and `--no-item` in its place where no item is
behind it, such as a change that writes a version. ⛔ The same form goes to every command below that
takes it. The section shows what each planned test showed at the commit, by
[`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened),
so it is rendered after the commit's tests, checks and scenarios have run, and any later commit
renders it again. Where the item keeps a ledger, its readings are taken later by the reviewing role,
which renders the section again. ⛔ A body that leaves a recorded choice out is refused before the
change opens.

The body goes through the outward check before it is written, which is
[`§ 14`](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#nothing-credential-shaped-leaves-for-a-surface-outside-the-project)'s
refusal. A driven plan quotes what was actually run, and a command that was actually run
carried whatever the shell handed it.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/boundary.py" write --file <the body> --surface "the change" \
  --target-root <skills-root> --source-root <the session's opening directory>
```

The same run refuses another project's names and the person's
([§ 14](../../../config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#an-outward-text-names-only-the-project-that-owns-the-surface-and-the-toolkit)),
by kind and position; the body is rewritten in general terms.

A refusal names the kind and the position and never the value, so the refusal is quotable in the
reply. What replaces it is the fact without the value — a run report naming the variable, never its
contents.

**A change that edits a rules file is read for lost text first**, off the commits just pushed. A
change that is no split passes at once and says so:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rules_files.py" check --root <work-root> \
  --base <the branch the claim was cut from> --skills-root <skills-root>
```

⛔ Exit 1 or 2 is a stop: a unit of text missing or unreached, or a reading that did not answer.
The merge is refused on the same reading, by
[`§ 7`](../../../config/schema/10-s7-carrier.md#a-rules-files-split-that-lost-text-holds-the-merge),
so it is fixed here, by
[`rules-split.md`](../../implement/references/rules-split.md). The lines naming a moved document go
in the body, for the reviewer to read whether each says when to read it.

⛔ **The change is opened through `open_change.py`, and never by a create typed here.** It carries
the base, the head, the title and the body, and nothing else, by
[`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#the-pull-request-title-and-body); a create
made by hand is refused at the call, by
[`§ 7`](../../../config/schema/10-s7-carrier.md#a-change-opened-outside-the-finishing-roles-command-held-at-the-call).

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/open_change.py" --repo <owner>/<repo> \
  --branch <the claim's branch> --title "<the rendered title>" --body-file <the body> \
  --repo-root <code-root> --source-root <the session's opening directory> \
  --skills-root <skills-root> [--grouping-value "<the value the item carries>" [--grouping <name>]] \
  --item <the item> [--item <an item the change also closes>]…
```

⛔ `--item` names each item the change carries, so that its test plan, its results and its reading of
the project's documents
([`§ 62`](../../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-is-refused-while-an-answer-is-missing))
are held, and `--no-item` stands in its place for a change with none.

It holds what the change's tests have shown, by
[`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened),
derives the base, holds the title to the form and the title and body to the outward check
before it writes, makes the create once and reads the change back.

- **It exits 0** ⇒ the change is open: its number and address are what step 6 and the merge ask
  name. Each field under `unstated` — a milestone, labels, assignees, requested reviewers or a
  draft state the host reads as set — is named in the reply and in the merge ask, and each under
  `differs` is a base, head or title the host holds other than the one given.
- **It exits 1** ⇒ refused before anything is sent to the host: a test result the change owes that
  has not passed at the commit, each named with the command that takes it; an `Evidence` section
  that is not the render, which is rendered again; the base, the title, the body; or a change to
  the kept test plan or a scenario with neither the person's go nor a stated repair, named with
  its lines ([`§ 47`](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go)), which goes back to the implementing role. Nothing is opened; fix what it
  names and run it again.
  A reading of the project's documents that is missing, incomplete or out of date is refused the
  same way: take [`product-documents.md`](../../implement/references/product-documents.md) again,
  and commit and push what it corrects. The reading is kept for each item the change carries. Where
  the refusal names a file left out of the commit, keep it with the `--commit` it prints.
- **It exits 4** ⇒ read back as not opened, the client's own output named.
- **It exits 2** ⇒ whether it opened could not be read back. ⛔ It is never run again until
  `gh pr list --head <the claim's branch>` is read: a create the host took and a read that failed
  look the same from here.
