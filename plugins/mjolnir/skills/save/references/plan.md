# Save: a plan the person stated for the next session, step 7

**Where the person has stated a plan for the next session, it is recorded as a plan**, whether or
not an artifact store is carried —
[`§ 24 → The plan a person stated for the next session`](../../../config/schema/27-s24-session-restore--the-readings-a-pass-is.md#the-plan-a-person-stated-for-the-next-session):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/save.py" plan --standing-in <the tree or checkout the plan is for> \
  --step "<the first step, in their words>" --step "<the next>" … --stated <when they said it>
```

One `--step` per step, in the person's order and in their words, never summarised. `--stated` is
when the person said it, read off the transcript, and never this save's own time. A plan this
session inferred is not a plan the person stated, and nothing is recorded for it. The plan is kept
per branch: one stated for the project is recorded from the main checkout, and one for an item
from that item's tree. What comes back names where it went and, under `replaced`, the plan it
replaced. ⛔ Only the person's stated word drops a plan, never this session judging it stale, which
it asks about; a new plan goes through `plan`. The word is recorded by `save.py retire-plan
--standing-in <the same place> --said <when they said it> --word "<verbatim>"`.
