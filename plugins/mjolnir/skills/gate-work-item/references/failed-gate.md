# Gate a work item: a gate that did not pass, step 5

Contents: sorting the failures that are not defects; the one ask and its options; sending an item
back; what a repair may never touch; what the reply adds.

## First, sort the failures — some of them are not defects

4e says nothing is wrong with the item, and 4h splits. A dependency landing next week makes today's
item correct and merely early. An assignee that could not be verified is a fact about the
**configuration**, while an assignee the map contradicts is a fact about the **item**. Treating the
first as a defect sends back an item whose author has nothing to fix, and a mark that means *wait*
stops meaning anything; treating the second as merely unverified passes an item somebody else is
holding.

| what failed | what happens |
|---|---|
| **4e, or 4h with the lookup stopped, alone** | **Stop, mark nothing, write nothing.** Report what has to happen and who does it, and say that the item was deliberately not marked |
| **4h with the lookup answered and the person wrong** | a defect like any other: ask below, and *Repair it* writes the identity the lookup returned |
| **either of the first two alongside other failures** | the other failures decide it; ask below, and carry these into the report as things the answer cannot clear |

## Then ask, once

The asking form is [`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#nothing-is-deferred)'s:
the question, the options, what each costs, and which is recommended. Name every failed check in
the question, so the choice is made against the real list. It is put alone, with the header
`Gate: go?`, by [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest):
a question about how to repair the item follows only the answer that repairs it.

| option | what happens |
|---|---|
| **Send it back** | the verdict goes on the item and the item is marked. **This is the recommendation and it goes first** |
| **Report only** | nothing is written anywhere; the verdict goes to whoever ran the role |
| **Repair it** | this role fixes what it may, re-runs the whole gate, and passes the item only if nothing is left |

Sending it back leads because the author is the one who knows what the item meant. A condition this
role invents reads as agreed while being a guess at intent, and the guess is never revisited.

**Where the item is sent back, the verdict goes on the item and the item carries the mark.** The
verdict is written through `comment` or through its stated fallback
([`§ 3`](../../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)),
and which mark is
[`§ 5`](../../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#the-mark-that-says-an-item-is-not-ready-and-the-two-roles-that-read-it)'s
single statement of it — never a label this file names. Write each item of the verdict as the fix
rather than as the complaint: *add an acceptance condition saying what will be visible when this is
done*, not *no acceptance condition*. Replace an earlier run's verdict rather than stacking a second
one.

## What a repair may never touch

- **A dependency's state.** Moving another item would be forging a completion.
- **A scoping decision**, which is what splitting an item is.
- **A contradiction between two commitments** — which of them is wrong is the author's call, in
  either direction.
- **A question whose answer is a product, a commercial or a scheduling decision.** Only a question
  whose answer is already recorded fact is repairable at all.

Repairing 4h writes the identity the lookup returned, under step 5's rule in the role's body. Where
`key` says the person is a field or a label rather than an assignee, the write goes through that
carrier's own operation.

A repair rewrites the author's text, and the test is the work rather than the prose: a constraint,
a condition or a dependency the body already carried is still true unless the new material replaced
it — the discipline
[`§ 3`](../../../config/schema/06-s3-tracker-port.md#a-duplicate-is-folded-into-the-item-never-a-second-item-filed)
states for a rewritten item.

The repair is subject to the gate it is trying to pass, 4f included: a why-sentence is where a
path, an address or a credential arrives. Run it through the boundary first:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/boundary.py" write --file <the text> --surface "the item" --target-root <skills-root> --source-root <the session's opening directory>
```

An item repaired and then passed is reported as that, never as a clean pass: it is the only record
of who wrote the item's promises. The whole gate is re-run after a repair, not only what it touched.

## What the reply adds

- on sending it back: that the verdict is on the item and that the mark is set, or that the project
  configures no mark for it to set;
- on a repair: **every check repaired and what was written for it**, every check that could not be,
  and that any condition this role wrote is **its reading of the item and not the author's**.
