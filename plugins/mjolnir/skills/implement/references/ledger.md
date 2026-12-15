# Implement: the item's ledger, step 6

**Where the project writes criteria before the work, the item's ledger is opened before the first
edit.** That is `contract.scope` reading `item` or `grouping`
([§ 46](../../../config/schema/49-s46-the-settings-a-verified-loop-reads-and.md#46-the-settings-a-verified-loop-reads-and-the-default-each-one-keeps)),
and the stage is [§ 50](../../../config/schema/53-s50-an-items-legs-run-as-one-pipeline-and.md#the-stages-and-the-leg-that-carries-each)'s
contract stage, which this role carries whether or not a pipeline runs. Where `ledger.py path`
already reports a ledger kept, the criteria written then stand and nothing is opened again.
Otherwise, in this order:

1. The proposed criteria are the condition step 3 read, one bullet each, worded as the item words
   them.
2. Dispatch `mjolnir:critic` in its `contract` use, handed the item and those criteria
   ([§ 45](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#the-four-uses)). Run its probes as § 45 states, and read
   `critic.py tally`. Nothing counted ⇒ open the ledger. A counted finding is about the item's own
   wording, which is the person's, so it is a bullet whose answer is a decision: asked in step 7's
   form, and no ledger is opened over criteria a reader showed cannot be read.
3. Open it: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" init --item <the item> --criterion
   <a bullet> --root <work-root>`, with `--criterion` given once per bullet, in the item's order.

**Where the item keeps a ledger, the test each criterion is read by is not this role's to write.**
[§ 44 → The test a criterion is read by](../../../config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#the-test-a-criterion-is-read-by-and-the-context-that-writes-it)
states the steps and what refuses each. Where `ledger.py path`, read again once the contract stage
above has run, reports one kept, this role runs, per criterion with a test form:

1. The brief. The interface statement is this role's, and it says how a caller reaches the behaviour
   and nothing of how the code does it.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" brief --item <the item> --criterion <id> \
     --interface <a file stating how the behaviour is called> --path <each file to create> \
     --root <work-root>
   ```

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

   A test the critic caught is never patched here. It is removed and written again from step 1,
   with `--findings <the file>` on the brief so the writer is handed what the last test missed.
5. Whenever the tree is to be read against the criterion:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ledger.py" record --item <the item> --criterion <id> \
     --root <work-root>
   ```

⛔ **Nothing fixes when this happens in the pass**: before the work or after it, a criterion at a
time or all at once. The order changes only where step 3 takes the red.

**Where the item keeps a ledger, each criterion is tied to the tests that exercise it.**
[`§ 55`](../../../config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them) states
what a criterion may name, what refuses it, and when a criterion has to name a scenario or a
reason. This role ties them, since it knows which tests exercise the work:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ties.py" tie --item <the item> --criterion <id> \
  --test <a test's id, once per test> [--reason <why no scenario covers it>] --root <work-root>
```

A refused tie names why the suites do not hold the test, and the test or the tie is fixed. A
criterion nothing exercises is tied to a reason and no test. Then
`ties.py check --item <the item> --root <work-root>` holds every tie to the tree, and on a change
§ 15 judges a criterion naming neither a scenario nor a reason is a bullet unanswered. Running the
named tests is not this leg's: the reviewing leg launches them.
