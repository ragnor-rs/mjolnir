# Review: the running work read per criterion, step 8b

### 8b. The running work, read per criterion, where the item keeps a ledger

1. **Take a reading for every criterion of the ledger** — through the tiers step 8 launches,
   against the running work stood up from this tree by step 6's source, or, for a criterion an
   end-to-end scenario shows, `scenarios.py` with `read --item <the item> --root <work-root>
   --scenario <each scenario>`, which runs nothing — each with a command
   that prints
   [`§ 16`](../../../config/schema/19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s
   `executed` line for what it exercised. Where a criterion is about behaviour, the command writes
   an artifact outside the tree and names it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa.py" take --item <the item> --criterion <id> \
     --command <the reading> [--artifact <a file it writes outside the tree>] \
     [--self-contained] [--input <a file>]… [--key <a configuration key>]… --root <work-root>
   ```

   Commit first: evidence over uncommitted work holds at no later commit. ⛔ Pass `--self-contained`
   only where the command starts everything it drives, builds it from the tree, keeps nothing from
   an earlier run and clones no file ([§
   44](../../../config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#evidence-held-at-a-later-commit-and-what-its-inputs-are)).
   Name what it depends on and does not read with `--input` and `--key`. Where the reading is the
   criterion's own test and the ledger holds its passing run here, nothing is run again.

   A criterion no reading can establish is stood uncovered with the reason, and never left blank:
   `qa.py uncover --item <the item> --criterion <id> --reason <why> --root <work-root>`.
2. **Dispatch `mjolnir:critic` in its `qa` use**, handed the criteria from `ledger.py read`, the
   bundle from `qa.py read`, and the head. Where that read lists criteria under `critic.owed`, hand
   it those alone. The brief asks it to judge, for each reading whose inputs are known, whether the
   command is self-contained as stated. ⛔ The dispatch is made in the background wherever the
   harness offers the choice
   ([§ 2](../../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background)),
   and carries the arguments
   `levels.py dispatch --agent critic --model "<this session's model>"` prints, its exit 5 asked
   first, and each `unapplied` and `report` line goes in the reply
   ([§ 57](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)). Write the id the harness returned for the dispatch into
   its findings as `agent`
   ([`§ 45`](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#a-finding-counts-only-where-it-was-reproduced)), as it came
   back: a merge policy reads it against the harness's own record of that critic ending
   ([`§ 49`](../../../config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-critic-is-not-the-implementing-session)), and a pass naming
   none is read as one this session wrote itself. Put its probes through the ingestion step, run
   them with `critic.py reproduce`, and record its pass:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa.py" confirm --item <the item> --findings <the file> --root <work-root>
   ```

   The brief carries the settled answers `qa.py read` prints. A firing finding that counted is
   step 5's to fix, and one of § 2's fix cycles. ⛔ After the fix is committed, run `qa.py read`
   first and take again only the readings it refuses, then dispatch the critic over the criteria it
   lists as owed: a reading whose inputs the fix left alone still holds. ⛔ A dormant finding does
   not refuse the pass, and it is still step 5's to fix before the merge
   ([§ 48](../../../config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass)):
   in a commit of its own, then the readings `qa.py read` refuses again, `critic.py reproduce` over
   the findings file of the pass that kept it and `confirm` over that file again, with no new critic,
   even where the pass still holds. Where `confirm` refuses there, it names why
   a new pass is owed. One naming a settled answer is kept on the pass and not acted on.
   Where the person decides a counted finding in the conversation, or to leave a dormant one, keep
   their decision against it with `qa.py settle --item <the item> --finding <its id> --answer
   "<their words>" --record "<where they gave it>" --by "<who gave it>" --root <work-root>`, and run
   `confirm` again over the same pass. ⛔ Never offer to leave a dormant finding: where its fix needs
   the person's decision, stop and put that finding to them.
   ⛔ Where `confirm` says the pass cap is reached, stop and ask the person, naming each open
   finding, whether to keep going or to carry them to the merge ask; record the answer with
   `qa.py at-cap --item <the item> --answer keep|carry --by <who answered> --root <work-root>`,
   and on `carry` run `confirm` again over the pass they were shown.
3. **Run exactly the tests the item names**, as part of this step's launch, where the item ties
   its criteria ([`§ 55`](../../../config/schema/58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them)):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ties.py" check --item <the item> --root <work-root>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ties.py" run --item <the item> --root <work-root> \
     [--against-target <the target this change is verified on>]
   ```

   A tie that does not hold is step 5's to fix, and no run is taken over it. A suite reported not
   run names why — a refusal, a need unestablished, or a command § 19 says spends — and is never
   folded into a green. An end-to-end test is not launched by it: its result is the one step 8 read
   from the scenarios' record. A fix pushed after this moves the head, and the run is taken again.
4. **Read the bundle**: `qa.py read --item <the item> --root <work-root>`. ⛔ Only an exit of 0 is a
   bundle that holds. A criterion open, a reading refused as stale and a pass not confirmed are each
   reported as they came back, and none is folded into a green.
5. **Render it into the change's body**, whatever the read returned, by step 8b of
   this role's own file. A fix pushed after this moves the head, so the bundle is read again, what
   it refuses is taken again, and the section is rendered again.

⛔ **No reading here is taken against a live environment.** The carrier refuses the shapes it can
read, and a target this change is verified on is the accepting role's at
[`skills/accept/`](../../accept/), never a reading of this step.
