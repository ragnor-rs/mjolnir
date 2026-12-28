# Review: how much the change can break, steps 4b and 5

Read where `levels.py radius show` did not exit 3, so the project reads a change's radius
([`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)
states the readings, what each moves and the points).

**Before the critic's dispatch, and after every push of a fix**, with the base and the head the host
reports:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" radius read --item <the item> --at diff \
  --base <the base's ref> --head <the change's head> --root <work-root>
```

What it prints is the largest reading taken for the item:

- **`critics`** is how many critics read the diff. They are dispatched side by side, by
  [`§ 45`](../../../config/schema/48-s45-the-critic-and-the-reader-that-judges.md#how-many-critics-run).
- **`radius`** goes on each one's dispatch, as `--radius <it>` beside the other arguments of
  `levels.py dispatch --agent critic`.

⛔ **The review does not end short of the reading its last push gives.** Where `radius` is larger
than the one the critics ran at, dispatch what is missing before step 9:

| What the critics that ran were | What is dispatched now |
|---|---|
| fewer than `critics` | the missing ones, at the level this radius gives |
| as many as `critics`, none of them at the level this radius gives | one more at that level |
| as many as `critics`, one or more at that level | nothing |

Where the project gives critics areas, one dispatched here takes the areas no report covers, by
[`areas.md`](areas.md). Where each is covered, it takes every needed area. Either way its
line is the `brief_line` `critic.py covered` prints.

⛔ **A larger reading can owe more end-to-end scenarios too**, by
[`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break). They run at the last push, by
[`fix-and-push.md`](fix-and-push.md), before the merge is asked.

Their findings are reproduced, counted and fixed as the first ones were. A critic that ran at an
earlier head counts here: this rule is about depth, and a finding is held to its head by `tally`.

- **Exit 2** ⇒ the reading was not taken. ⛔ It is never read as `small`: the critics run as the
  largest reading kept says, or as configured where none is, and the reply and the record name it
  unread.
- **The change's body carries `line` as printed**, in place of the one it held. The reply carries it
  too, with each `report` line of the dispatches and, where a level could not be applied, what the
  critic ran at instead.
