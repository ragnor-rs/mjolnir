# Implement: a change to the kept test plan or a written scenario, steps 6 and 7

What stands, what needs the person's go and what does not are
[`§ 47`](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-kept-test-plan-and-a-written-scenario-change-only-on-the-persons-go)'s,
cited and not restated. It applies as soon as the work shows that a planned line or a scenario is
wrong, and wherever `research.py changed` exits 1.

1. **Write the proposal, and nothing that rests on it.** For a line, keep the test plan again with
   the new wording. For a scenario, edit its file. For a criterion the person corrected, keep the
   condition and then the test plan again, by [`issue-correction.md`](issue-correction.md).
2. **Read what waits.** Each change is printed with its `id`, what stands and what is proposed:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" changed --item <the item> --root <work-root>
   ```

3. **State a repair**, for a scenario file whose edit changes no step and no expected result, or
   only adds a scenario beside those already there. ⛔ Never for an edit that makes a failing
   expectation pass:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" repair --item <the item> --path <the file> \
     --why "<what was repaired>" --root <work-root>
   ```

4. **Put every other change to the person at once**, before any edit that rests on it. The command
   composes the question:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" ask-change --item <the item> --change <its id> \
     --why "<why the change is needed>" --root <work-root>
   ```

   Where it printed `message`, the two texts are only there: write it whole first. Then
   hand `question` to the harness's question tool as it is. It is a design question, by
   [`§ The loop`](../../../config/schema/03-the-loop.md#a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-question-none),
   and its rejection starts no deeper round.
5. **Record what they answered**, in their words and under their name:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" answer-change --item <the item> --change <its id> \
     --as approved|kept|rejected --given "<their words>" --by "<who answered>" --root <work-root>
   ```

   - **`approved`** ⇒ the proposed text stands, and the work goes on from it.
   - **`kept`** ⇒ the plan's lines are put back by the command. A scenario is put back by this role
     from the copy printed under `from`. The work is then made to meet it.
   - **`rejected`** ⇒ propose another text, or put back what stands. The same text is not put again.

⛔ **Where no person can be reached, the pass stops here**: put back nothing, record no answer, and
name the change in the reply. A leg of the pipeline returns the question to it instead, by
[`pipeline-leg.md`](pipeline-leg.md).

An exit of 2 is a reading that could not be taken, named. It is settled and run again, and never
read as nothing waiting.

The reply names each change with both texts and the answer given, and each repair with what it
changed.
