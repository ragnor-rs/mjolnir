# Review: a level stated for this role, step 1

Where a `levels.stated` entry raises this role, the session is read against that level before the
diff is read, and the reading and the fixes run in an agent dispatched at it where the session
falls short. Nothing asks the person to change the session; a dispatch on a family above the
session's asks first, as [`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)'s exit 5
states, whose `review` row also states which half the agent does and which this session keeps:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" check --role review \
  --model "<the model the harness told this session it runs on>"
```

The brief of the agent that reads and fixes carries the rule on comments in code whole, as this
prints it, with each comment the person, the item or a stated practice asks for:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/surface.py" \
  a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it \
  --root <work-root>
```
