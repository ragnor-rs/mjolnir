# Implement: a deeper round, after the person rejects every proposal, step 7

**The person chose a design question's option rejecting every proposal** ⇒ the round
[§ 47 → A deeper round](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected)
states runs before the question is put again, and before the first edit. What it reads, why and
how it ends are that section's; what is here is the order of the commands.

1. Keep what was rejected, with the reason where one was given:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" reject --item <the item> --file <the rejection> --root <work-root>
   ```

   The rejection's form is `research.py form`'s `rejection`.
2. Read which workers run, keep the plan as `mode: deeper` with every one of them, and dispatch
   each with the arguments its raise prints, the effort the last round ran at handed over —
   the session's own effort where the first round ran in this window:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" decide --point implement --deeper
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" dispatch --agent <the worker> --model "<this session's model>" --raise-effort <the last round's effort>
   ```

   A raise exiting 5 is asked first, as every dispatch is. The research is kept from what the
   workers return, as [`research-workers.md`](research-workers.md) states.
3. Hold the round's outcome to the rejected set, and keep it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" outcome --item <the item> --file <the outcome> --root <work-root>
   ```

   A refusal is fixed and handed over again, never put to the person as it stands.
4. Put the question again: the new options as a design question with its rejection option, or the
   dead end's question asking for the direction it is missing. Keep the option the person chooses
   with `research.py answer --item <the item> --option "<the option>"`, and the implementation plan
   is kept again from this round's research.

The reply names each round: what was rejected, the workers it ran and the effort, and how it ended.
