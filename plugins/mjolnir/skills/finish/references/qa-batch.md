# Finish: a batch the landing closed, step 10

- **It exits 0** ⇒ the ask is owed now, and it is put in this reply:

  ```bash
  gh pr view <number> --repo <owner>/<repo> --json body --jq .body > <a file per item>
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_batch.py" checklist --root <code-root> \
    --evidence <item>=<its merged change's body> [--grouping-qa <what milestone.py qa-read printed>]
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_batch.py" asked --root <code-root> --batch <the batch>
  ```

  `--evidence` is given once per item whose merged change this role can read, through whatever
  reads a change's body on this project's host, and names the item as `decide` listed it; an item
  given none is shown with its evidence unread, and a name the batch does not hold is refused.
  The reply carries the checklist's `ask` whole, and `asked` is run once it has.

**The person's answer is recorded as they gave it**, in the pass it arrives in, by
[`§ 58 → The verdict`](../../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-verdict-a-person-gives-on-each-item). Write it in the form
`qa_batch.py form` prints, one entry per item with their own words, and hand it over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_batch.py" record --root <code-root> --file <the verdicts>
```

- ⛔ **A refusal is fixed by asking, never by filling in.** An item the person said nothing about is
  asked about, or recorded as `not_checked` in their words where they say they did not look.
- ⛔ **A run that cannot reach a person stops with the ask put**, and records nothing.
- **An item owing `record` is one a failed write did not reach**: the same verdict file is handed
  to `record` again, and nothing is asked of the person a second time.
- **Every item `record` or `decide` lists under `owed` is followed up in the same pass**, by
  [`§ 58 → What a failed item becomes`](../../../config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#what-a-failed-item-becomes). Where it
  owes `step_back`: `qa_batch.py follow --root <code-root> --item <N> --step-back`. Where it owes
  `file`, or the step back was refused: ask the person to reopen the item on the tracker, and
  record it with
  `qa_batch.py follow --root <code-root> --item <N> --reopened`. Where they
  type a request to file it instead, the filing role at [`skills/file-work-item/`](../../file-work-item/)
  files the failure from their words, and
  `qa_batch.py follow --root <code-root> --item <N> --filed <the new item>` names it.
