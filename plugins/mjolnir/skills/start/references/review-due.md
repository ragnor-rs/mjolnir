# Start: a review of Mjolnir's own records is due, step 1

[`§ 61`](../../../config/schema/68-s61-the-review-of-what-mjolnir-recorded.md#61-the-review-of-what-mjolnir-recorded)
states the review: its limits, its sample and where a finding goes. This is the order it is run in,
once step 1's other answers are read and before step 2. ⛔ Where one of those answers stops this
start, the review is not run: it stays due. ⛔ No log and no transcript is opened here, and none is
quoted: this session reads what the commands print.

1. **Collect.** The records are read, earlier fixes are looked at, and a sample is drawn:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/retro.py" collect --root <skills-root>
   ```

   - **Exit 3** ⇒ nothing to say. The review is done, and the reply does not mention it.
   - **Exit 4** ⇒ the reply names what is listed under `unread`, and the start goes on.
   - **Exit 0 with a `sample`** ⇒ step 2.
   - **Exit 0 with no `sample`** ⇒ step 4, on what it printed.
   - **Any other exit** ⇒ the reply names the refusal, and the start goes on.

2. **Have the sample judged.** `retro.py form --root <skills-root>` prints the brief. Dispatch
   `mjolnir:critic` with it, whole, and with the arguments
   `levels.py dispatch --agent critic --model "<this session's model>"` prints. ⛔ This session does
   not judge a case itself: it made some of those calls. Where the harness does not make the
   dispatch, the reply says so and the start goes on, with the review still due.

3. **Take the verdicts.** `<the kept report>` is the path the hand-back names as `kept:`.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/retro.py" judged --file <the kept report> --root <skills-root>
   ```

   Its exits read as those of `collect`. A refused report is asked for once more from a fresh
   critic, and after that the review is left due and the reply says so.

4. **Put what was found to the person.** Each entry under `earlier fixes` goes in the reply. The
   entries under `questions` go through the harness's question tool, together, each with its text
   and its options as printed. ⛔ None is recommended, and none is added. `left over` and `unread`
   go in the reply.

5. **Keep each answer**, one command for each finding:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/retro.py" answer --finding <its id> --accepted|--declined \
     --root <skills-root>
   ```

   An answer in the person's own words that is neither is asked about once more, never guessed.

6. **File what has a place to go.** ⛔ Only where the answer printed `file at`: the filing role at
   [`skills/file-work-item/`](../../file-work-item/) is entered on the printed `title` and `text`, in
   that root's tracker and no other. Then its identifier is kept, so a later review can say whether
   the fix worked:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/retro.py" filed --finding <its id> --item <the identifier> \
     --root <skills-root>
   ```

   ⛔ An answer that printed `kept` goes nowhere else: no issue, no message and no other project is
   told of it.

Then the start goes on at step 2 of its own file. The reply carries each finding with its figures
and its answer, each issue filed, and each earlier fix with its before and after.
