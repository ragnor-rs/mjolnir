## A grouping named on the invocation, run as a set

Where the invocation names a grouping value rather than an item — *start sprint 4*, *run the 0.3
milestone* — this role reads whether the project runs a grouping's items as a set:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/milestone.py" decide
```

- **It exits 3** ⇒ the project runs none, and the reply says so and asks for an item by number, as
  step 2 does where the ordering is absent. ⛔ No item of the grouping is started on the strength of
  being in it.
- **It exits 1 or 2** ⇒ a stop, reported as `decide` printed it.
- **It exits 0** ⇒ this session owns the chain
  [§ 51 → The run](../../../config/schema/54-s51-a-groupings-contract-and-the-run-that.md#the-run-a-chain-of-workflows-split-at-every-ask) states,
  and `milestone.py plan --value <the value>` lays it out. Every step below repeats until `batch`
  reads `done`:

1. **The contract**, where the grouping keeps one: `milestone.py contract-read --value <the value>`
   exits zero, or the pass stops and names the filing role, whose § 0b agrees it with the person.
   ⛔ This role writes no criterion and records no agreement.
2. **The batch**: `milestone.py batch --value <the value> --root <the code root>`, with `--held
   <N>` once for each item this run claimed in an earlier link and that is still open, and
   `--landed <N>` once for each item whose merge the finishing role read back in an earlier link
   of this run. Exit 3 with
   `done` false means nothing may start now: the reply names every skipped item with its reason.
   Exit 3 with `done` true goes to the QA below.
3. **The claims**: steps 2 to 4 of SKILL.md for each new item the batch named — the ingestion
   step, the gate run whole, the claim taken with `--grouping-run "<the value>"`, which no take
   outside such a run carries — and ⛔ **not step 5's entry, and not step 7**: the
   session stands in one tree at a time, and the work is the link's. An item whose gate or claim
   refuses is left out of the link and named, and so is one that
   [`relies.md`](relies.md) finds something missing for, its question put with the link's asks. An
   item the batch names under `resumed` is already this run's claim and is not claimed again.
4. **The link**: start one workflow with what `milestone.py script --value <the value> --item
   <N>=<its tree>` prints, `--item` given once per item and `--change <N>=<owner>/<repo>#<number>`
   once per resumed item that has an open change, its name and its `args` passed as they came back.
   Each comment in code the person asked for goes over as `--comment-asked "<their words>"`.
   `script` refuses more items than the width; the refusal is a stop, never a reason to drop items
   by hand.
5. **The asks**: for every item the link handed back, its outcome is acted on here — `merge_ask`
   ⇒ the finishing role's second pass for that item, with `orchestrate.py records` read into it
   as step 7 states for one item; `ask` ⇒ the harness's question tool, one that can end
   an item's work first and alone, its header ending in "go?", by
   [§ The loop](../../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest);
   `stopped` ⇒ reported. ⛔
   The next link starts only once every ask of this one is put.

**Once `batch` reads `done`**, the grouping's QA, where it keeps a contract: at a tree standing
where the grouping's items landed, each criterion read with `milestone.py qa-take --value <the
value> --criterion <id> --command <the reading> --root <that tree>` or stood uncovered with
`milestone.py qa-uncover … --reason <why>`, and then `milestone.py qa-read` reported whole —
every criterion with its evidence, uncovered with its reason, or open.

**Then the batch the run landed**, where the project asks for batch QA:
`qa_batch.py decide --grouping-done <the value>`, and on exit 0 the ask: `qa_batch.py checklist`
with the same flag, each item's merged change handed over as `--evidence <item>=<its body>` and
what `milestone.py qa-read` printed as `--grouping-qa`, its `ask` put whole in the reply, and then
`qa_batch.py asked --batch <the batch>`
([§ 58](../../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-ask-made-once)). The answer is recorded as
[§ 58 → The verdict](../../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-verdict-a-person-gives-on-each-item) states.

⛔ **Then the pass ends with the deploy, the release and the acceptance named as the person's.**
None of them is entered here, by § 51 → What stays the person's: each is its own role and asks its
own go.
