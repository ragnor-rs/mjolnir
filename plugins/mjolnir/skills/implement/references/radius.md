# Implement: how much the change can break, step 3

Read where `levels.py radius show` did not exit 3, so the project reads a change's radius
([`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)
states the readings, what each moves and the points).

**Before the planner is dispatched**, read the item's own text, written to a file as step 3 read it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" radius read --item <the item> --at item \
  --file <the item's title and body> --root <work-root>
```

The planner's dispatch then takes `--radius <the radius it printed>` beside its other arguments:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" dispatch --agent planner \
  --model "<this session's model>" --radius <that radius>
```

A fresh planner dispatched with a person's answer takes the same radius.

**Once the implementation plan is kept**, and again wherever it is kept again:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" radius read --item <the item> --at plan --root <work-root>
```

⛔ A larger reading here runs no planner again. It stands for the item, so the review starts from it.

- **Exit 2** ⇒ the reading was not taken. The planner is dispatched as configured, with no
  `--radius`, and the reply says which reading is missing and why. ⛔ Never `small` in its place.
- The reply carries `line` as the last reading printed it, and each `report` line of the dispatch.
  Where the harness refused the dispatch, or a level could not be applied, the reply says what the
  planner ran at instead.
