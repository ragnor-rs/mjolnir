# Start: an item routed to the person, step 7

The route answer's `kind` is `person`: the project gives this item's work to the person, by hand.
[`§ 7 → An item routed to the person`](../../../config/schema/10-s7-carrier.md#an-item-routed-to-the-person)
states the rule; what is this role's is below.

Steps 1 to 5 have already run unchanged: the gate whole, the claim by the same command, the tree
cut and entered, and the upstream checked. On this route:

- ⛔ **Neither the implementing role nor a pipeline is entered.** `orchestrate.py decide` is not
  read, and no agent is dispatched for the work.
- No design stage runs, so ⛔ **no test plan is owed for the item**, and the reply says so
  ([§ 47](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit)).
- ⛔ **Nothing is written into the tree** by this pass: no file, no plan and no commit.
- The pass ends on the person's working brief, printed from the tree and the branch the claim
  reported, never composed again here:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" brief --repo-root <code-root> --item <the item> \
    --branch <the branch the claim reported> --tree <the tree the claim reported> \
    --skills-root <skills-root>
  ```

  It exits 0 with a brief carrying every line § 7 names. It exits 1 where the brief it printed
  lacks one, which is a stop naming what is missing.

The reply carries the brief as printed, below the opening and step 6's lines. ⛔ Before it is
sent, the reply is written to a file and held to the brief by the same command, which refuses one
missing the tree's path or any line by name:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/claim.py" brief --repo-root <code-root> --item <the item> \
  --branch <the branch> --tree <the tree> --reply <the reply file>
```

The `assignee:` and `status:` lines go in as the claim command printed them. In step 6's place for
*the work itself is under way*, the reply says the work is the person's by this route and names the
label or type that routed it. ⛔ The reply is not a hand-back: it offers no session to start the
work, since none is this route's to do.
