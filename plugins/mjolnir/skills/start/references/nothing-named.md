# Start: a start with nothing named, step 2

One command answers which case of
[`§ 12 → A start with nothing named`](../../../config/schema/15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated)
this is, and what the start does:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_first.py" read --root <skills-root>
```

| Exit | What this step does |
|---|---|
| 0 | `take` is the item, and it enters step 3 as the start's own pick. Where the gate stops it, or its claim is refused, the next of `fall_through` is taken with no question, each one passed over **named in the reply** with why. With `fall_through` spent, the start ends, naming each |
| 3 | ⛔ the start ends: nothing is claimed and nothing is asked. The reply carries `report` as printed, titles kept (§ 8). The start proposes nothing beside it |
| 4 | the project keeps no ordering: say so and ask for an item by number |
| any other exit | the carrier failed: a stop, reported as it printed it |

- `report` goes in the reply at exit 0 too: the plan with its date, the step followed or why it was
  not, and the command that retires the plan. ⛔ That command is run on the person's word only.
- **Read the ordering; never re-derive it**, and never choose past `take` and `fall_through` — not
  from tiers, relations or backlog position. A second derivation is a second answer to a question
  the project has already answered.
- A free item that asks for a figure over later sessions or later merges, or carries a hold, is read
  by [`held-reading.md`](held-reading.md) first. The next candidate is taken where it was closed.
