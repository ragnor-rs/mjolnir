# Implement: the item's ledger, step 6

Contents: the contract critic before the planner; opening the ledger and classifying each criterion
as the test plan reads it; the brief, the writer, the red and the critic for each test criterion;
tying each criterion to what exercises it.

**Where the project writes criteria before the work, the contract critic reads them before the
planner is dispatched, and the item's ledger is opened from the test plan before the first edit.**
That is `contract.scope` reading `item` or `grouping`
([§ 46](../../../config/schema/49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)),
and the stage is
[§ 50](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-stages-and-the-leg-that-carries-each)'s
contract stage, which this role carries whether or not a pipeline runs. Where `ledger.py path`
already reports a ledger kept, the criteria written then stand and nothing is opened again.
Otherwise, in this order:

1. The proposed criteria are the condition step 3 read, one bullet each, worded as the item words
   them.
2. Dispatch `mjolnir:critic` in its `contract` use, in the background, handed the item and
   those criteria
   ([§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)). Run
   its probes as § 45 states, and read `critic.py tally`. Nothing counted ⇒ keep the condition with
   the findings, `research.py condition … --contract <the findings>`, and dispatch the planner. A
   counted finding is about the item's own wording, which is the person's, so it is a bullet whose
   answer is a decision: asked in step 7's form, since this stage runs before the first edit ([§ The
   loop](../../../config/schema/03-the-loop.md#a-design-question-is-asked-before-the-first-edit-and-never-after-it)),
   and no condition is kept over criteria a reader showed cannot be read.
3. Open the ledger once the test plan is kept:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" init --item <the item> --criterion <a bullet> --root <work-root>`, with `--criterion` given once
   per bullet, in the item's order.
4. ⛔ Classify every criterion before any writer is dispatched, in the form the test plan gives it,
   by [§ 44 → The form a criterion is read
   in](../../../config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#the-form-a-criterion-is-read-in).
   A criterion planned with a scenario or a unit test is a `test`; otherwise one planned with a
   check is a `check`, with the plan's command and source; otherwise one planned with a person's
   reading is a `reading`, its reason naming the person and what they look at. One planned with a
   reason alone is a `test` that `ledger.py uncover` then stands uncovered. A form that disagrees
   with the plan is refused, and the plan is changed first where the plan is what is wrong.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" classify --item <the item> --criterion <id> \
     --form test|check|reading [--command <the check> --source <where the repository runs it>] \
     [--reason <who reads it, and where>] --root <work-root>
   ```

   A `check` is recorded by `ledger.py record` like a test, with no writer, red or critic, and is
   tied, by § 55 below, to a reason naming the check and where it runs. A `reading` stands
   uncovered with its reason and is tied to that reason.
5. Keep each answer the person gave before the first edit for the QA critic, which reads it as
   settled ([§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)):
   `qa.py settle --item <the item> --answer "<the answer>" --record "<where it was given>"
   --by "<who gave it>" --root <work-root>`, before any reading is taken. ⛔ A choice a role took by
   [the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked)
   is not one of them, and the command refuses it.

**Where the item keeps a ledger, the test each criterion is read by is not this role's to write.**
[§ 44 → The test a criterion is read by](../../../config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)
states the steps and what refuses each. Where `ledger.py path`, read again once the contract stage
above has run, reports one kept, this role runs, per criterion classified `test`:

1. The brief. The interface statement is this role's, and it says how a caller reaches the behaviour
   and nothing of how the code does it.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" brief --item <the item> --criterion <id> \
     --interface <a file stating how the behaviour is called> --path <each file to create> \
     [--comment-asked "<what is asked for, once per ask>"] --root <work-root>
   ```

   The brief carries the rule on comments in code. Pass each comment the person, the item or a
   stated practice asks for, since the writer can read none of them.

   A path this criterion's earlier brief handed out, or its registered test holds, is given back:
   `brief` removes it and names it under `replaced`, so the writer, which can only create a file,
   writes it again. Any other path the tree holds is refused, and is not removed by hand to get past
   the refusal.

2. Dispatch `mjolnir:test-writer` with the brief as its whole prompt, its definition held first by
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" writer`.
3. The red, taken with `--base <the branch the claim was cut from>` where the work is already in the
   tree:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" test --item <the item> --criterion <id> \
     --file <each file it wrote> --command <its command> --root <work-root>
   ```

4. Dispatch `mjolnir:critic` in its `test` use, handed the criterion, the brief, the test and the
   red's output. Run its probes as
   [§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced) states, then:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" confirm --item <the item> --criterion <id> \
     --findings <the file> --root <work-root>
   ```

   Only a firing finding refuses the test. A dormant one, a mutation the test would miss where the
   tree has no such defect, is kept on the confirmation and named in the reply, never chased. A
   test a firing finding caught is never patched here. It is written again from step 1, with
   `--findings <the file>` on the brief so the writer is handed what the last test missed firing,
   and `brief` gives its old file back.
5. Whenever the tree is to be read against the criterion:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" record --item <the item> --criterion <id> \
     [--self-contained] [--input <a file>]… [--key <a configuration key>]… --root <work-root>
   ```

   Evidence taken after a commit, with `--self-contained`, holds at a later commit that changes none
   of its inputs. ⛔ The flag states that the command starts everything it drives, builds it from the
   tree, keeps nothing from an earlier run and clones no file; leave it out where any of that is not
   so
   ([§ 44](../../../config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#evidence-held-at-a-later-commit-and-what-its-inputs-are)).
   Run `ledger.py read` first, and record again only a criterion it reads stale.
   ⛔ Where the answer carries `withheld` with a `status` other than 0, read that run's output: a
   red that no withheld variable explains is a fault of the test or the work, and is fixed.

⛔ **Nothing fixes when this happens in the pass for a unit test**: before the work or after it, a
criterion at a time or all at once. The order changes only where step 3 takes the red. A planned
end-to-end scenario is written and recorded before any other edit, by
[`scenarios.md`](scenarios.md).

**Where the item keeps a ledger, each criterion is tied to the tests that exercise it.**
[`§ 55`](../../../config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them) states
what a criterion may name, what refuses it, and when a criterion has to name a scenario or a
reason. This role ties them, since it knows which tests exercise the work, and a tie that leaves the
test plan is refused:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ties.py" tie --item <the item> --criterion <id> \
  --test <a test's id, once per test> [--reason <why no scenario covers it>] --root <work-root>
```

A refused tie names why the suites do not hold the test, and the test or the tie is fixed. A
criterion nothing exercises is tied to a reason and no test. Then
`ties.py check --item <the item> --root <work-root>` holds every tie to the tree, and on a change
§ 15 judges a criterion naming neither a scenario nor a reason is a bullet unanswered. Where the
project states `merge.mode: auto_when_proven` and has an end-to-end suite, each criterion is tied to
a scenario or a reason whatever the change touches, or the merge is asked
([`§ 49`](../../../config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-end-to-end-reading-and-when-a-reading-does-not-apply)).
Running the named tests is not this leg's: the finishing role runs the end-to-end ones before the
change is opened, and the reviewing leg launches the rest.
