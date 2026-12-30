# File a work item: a deeper round, after the person rejects every proposal

**The person chose the option rejecting every proposal** on the split, the fit ask or an open
question ⇒ the round
[§ 47 → A deeper round](../../../config/schema/50-s47-an-items-research-and-the-read-only.md#a-deeper-round-after-every-proposal-is-rejected)
states runs before that question is put again, and before anything is filed. No item's research
exists yet, so the record is kept against this role and the session:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" reject --role file --session <this session's id> --file <the rejection> --root <code-root>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" decide --point file --deeper
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" dispatch --agent <the worker> --model "<this session's model>" --raise-effort <the last round's effort>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/research.py" outcome --role file --session <this session's id> --file <the outcome> --root <code-root>
```

Each worker listed is dispatched in the background wherever the harness offers the choice ([§
2](../../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background)),
with the arguments its raise prints, a raise exiting 5 asked first. Each new option cites where its
finding was read, and `outcome` holds that to the workers' reports kept since the rejection, since
no research document holds them. A refused outcome is fixed and handed over again, never put to the
person as it stands. Before any later design question in the same session, `research.py rejected
--role file --session <this session's id>` is read, and no option it lists is offered. The option
the person chooses is kept with `research.py answer`.

The reply names each round: what was rejected, the workers it ran and how it ended.
