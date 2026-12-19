# Implement: a correction a person gives to the design, design stage

**On a return, and wherever the person corrects the design in the session, the correction is
recorded with the fix this role writes for it** —
[`§ 59 → A correction a person gives`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-correction-a-person-gives-and-where-it-goes)
states what counts as one and how it is worded:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" record --rule "<the rule, as one sentence>" \
  --case "<the case it came from>" --given-on "<the change or the item>" --root <work-root>
```

It exits 3 where the project keeps no record, and the reply then names the rule in its notes.

The reply carries every rule recorded from a correction, or that the project keeps no record and
the rule it would have held.
