# Implement: a correction to the item's own text, design stage

What is corrected and what is asked is
[`§ The loop`](../../../config/schema/03-the-loop.md#what-an-acceptance-condition-is-written-as)'s, and
the record is
[`§ 47`](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-correction-to-the-items-own-text)'s.
Both are cited here and not restated. In order:

1. **Read the record**: `ask` lists each correction waiting on the person, `write` each that may be
   written.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" corrections --item <the item> --root <work-root>
   ```

   A correction the planner reported and the record lacks is recorded first, with
   `research.py correction`, in the form `research.py form` prints. Where its quote was refused and
   you quote the item otherwise, the planner's quote goes under `reported`.
2. **Put each one under `ask` to the person** through the harness's question tool, as a design
   question: the old text, the proposed text and the evidence, with the options to write the
   proposal, to leave the item as it is, and last the one that rejects the proposals. Record what
   they answered, in their words and under their name:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" answer-correction --item <the item> --id <its id> \
     --as proposed|own|declined --given "<their words>" --by "<who answered>" [--text "<their own text>"] --root <work-root>
   ```

   ⛔ Where no person can be reached, stop here and name the correction. Never record an answer
   nobody gave.
3. **Write them onto the item**:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" write-corrections --item <the item> --root <work-root> \
     --outcome "<the item's outcome heading>" --acceptance "<its acceptance heading>"
   ```

   ⛔ The two headings are read off the item, never off the record: they are what shows that the
   planner named the right sections. Leave out one the item has no section for.

   - **Exit 0** ⇒ none is open.
   - **Exit 1** ⇒ one is still open, under `ask` or `write`; or one was closed, under `gone`,
     because the item no longer carries its old text; or the write was refused with the reason
     printed. Read the item for each one under `gone`: where it is still wrong in other words,
     record that as a new correction.
   - **Exit 3** ⇒ somebody edited the item since. Nothing was written. Put the printed `body`
     through the ingestion step and read it, then run the command again with `--read <the digest>`.
     Where the edit left an old text standing more than once, record the correction again with a
     longer quote, which takes the open one's place.
4. **Then the plans.** Where every correction was a fact, keep the two drafts the planner named with
   `research.py write`, the implementation plan with `--kind implementation` and then the test plan
   with `--kind tests`. Where one was asked about, keep the condition again with `research.py
   condition`, each criterion as the item now words it and the contract critic's findings with it
   where the first keeping needed them, then dispatch a fresh planner whose brief carries the
   answers and that condition. Where a test plan was already kept, what stood for each corrected
   criterion is then put to the person by [`test-change.md`](test-change.md).

The reply names each correction, the old text and the new one, who answered where one was asked,
and whether it was written onto the item, added as a dated section or left as a comment.
