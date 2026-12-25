# Implement: a correction or a preference a person gives, design stage

**On a return, and wherever the person corrects the design in the session, the correction is
recorded with the fix this role writes for it** —
[`§ 59 → A correction a person gives`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-correction-a-person-gives-and-where-it-goes)
states what counts as one and how it is worded:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" record --rule "<the rule, as one sentence>" \
  --applies-to "<its subject, in a few words>" --case "<the case it came from>" \
  --given-on "<the change or the item>" [--replaces "<the rule it changes>"] --root <work-root>
```

It exits 3 where the project keeps no record, and the reply then names the rule in its notes.

**A preference on how things are built is kept without a mistake to correct**, by
[`§ 59 → A preference the person states up front`](../../../config/schema/65-s59-the-practices-a-projects-software-is.md#a-preference-the-person-states-up-front-and-where-it-goes).
Read the record's list first, with `practices.py list --root <work-root>`.

- **The person asks for it, or says it holds for every item** ⇒ it is written in this pass.
- **An answer about this item reads as general** ⇒ ⛔ nothing is written yet. Once the design
  questions are answered and before the first edit, put **one** closed question through the
  harness's question tool, naming each such answer: keep it for every item, or for this item only.
  None is recommended. Only a yes to every item is written.
- **An answer about the product, or about this item alone** ⇒ not written here: the section's table
  says where it goes.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/practices.py" record --rule "<the rule, as one sentence>" \
  --applies-to "<its subject, in a few words>" --case "<what it governs and rules out>" \
  --stated <YYYY-MM-DD> --said "<the person's own words that make it hold for every item>" \
  [--replaces "<the rule it supersedes>"] --root <work-root>
```

`--replaces` overwrites the one entry it names, so the record never holds both. Exit 3 is a project
that keeps no record: the reply gives the `entry` it printed and names `practices.record`.

**An entry in conflict with the specification or a check** comes back among the planner's
`questions`, both texts in it. Put it with no option recommended, then carry the answer into the
fresh planner's brief. Where the answer changes the entry, write it with `--replaces` before that
planner is dispatched. Where it changes the specification or the check, that change is this item's.

The reply carries every rule recorded from a correction or a stated preference, with its wording and
the entry it replaced, or that the project keeps no record and the rule it would have held.
