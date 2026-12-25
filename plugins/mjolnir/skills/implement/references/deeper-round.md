# Implement: a deeper round, after the person rejects every proposal

**The person chose a design question's option rejecting every proposal** ⇒ the round
[§ 47 → A deeper round](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected)
states runs before the question is put again, and before the first edit. What it reads, why and
how it ends are that section's; what is here is who runs which command.

1. **The session** keeps what was rejected, with the reason where one was given, in the form
   `research.py form` prints under `rejection`:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" reject --item <the item> --file <the rejection> --root <work-root>
   ```

2. **The session** reads which workers run, and the raised arguments of each, asking what a raise
   exiting 5 asks. A planner cannot run the second command:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" decide --point implement --deeper
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" dispatch --agent <the worker> --model "<this session's model>" --raise-effort <the last round's effort>
   ```

   **Whoever runs the design steps** — a fresh planner, its brief carrying the rejection and those
   arguments for each worker, or this session where that dispatch cannot be made — then runs step 2
   of [`design-steps.md`](design-steps.md) as a deeper round. It keeps the plan as `mode: deeper`
   with every one of the workers, and dispatches each with its arguments.

   The research is kept from what the workers return, as [`research-workers.md`](research-workers.md)
   states, and the new options, or the dead end, come back as the round's outcome.
3. **The session** holds the outcome to the rejected set, and keeps it:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" outcome --item <the item> --file <the outcome> --root <work-root>
   ```

   A refusal is handed back to whoever ran the round, never put to the person as it stands.
4. **The session** puts the question again: the new options as a design question with its rejection
   option, or the dead end's question asking for the direction it is missing. The option the person
   chooses is kept with `research.py answer --item <the item> --option "<the option>"`, and the
   implementation plan and the test plan are written from this round's research, as step 3 of
   [`design-steps.md`](design-steps.md) states.

The reply names each round: what was rejected, the workers it ran and the effort, and how it ended.
