# Implement: a level stated for this role, step 1

Where a `levels.stated` entry raises this role, the session is read against that level before any
edit, and the work runs in an agent dispatched at it where the session falls short. Nothing asks
the person to change the session; a dispatch on a family above the session's asks first, as
[`§ 57`](../../../config/schema/60-s57-the-model-and-the-reasoning-effort-a.md#what-a-role-does-with-its-level)'s
exit 5 states, whose `implement` row also states which half the agent does and which this
session keeps:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" check --role implement \
  --model "<the model the harness told this session it runs on>"
```

Where an entry names the role's `edits` part, the edits are read against that part's level, which
is the one level § 57 dispatches on below the session's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/levels.py" check --role implement --part edits \
  --model "<the model the harness told this session it runs on>"
```

- **It exits 3** ⇒ the edits and the local runs that drive them run in one fresh agent dispatched
  with the arguments under `dispatch`, from step 6 on, the tree named as the one it works from. The
  brief carries the kept implementation plan, the test plan, whose scenarios this session has
  already written and recorded by [`scenarios.md`](scenarios.md), the condition read in step 3,
  every decision settled before the first edit, and the rules the work is held to, the rule on
  comments in code among them, whole as the command below prints it, with each comment the person,
  the item or a stated practice asks for. The session keeps the design stage, every question, the
  ledger's and the critics' dispatches, and every write to the tracker or the host, and reads what
  the agent changed against the condition in step 7 itself.
- **It exits 5** ⇒ the dispatch would name a family above the session's, whether the part's entry
  or the role's states it. The `question` is put as § 57's exit 5 states, the check is run again
  with `--answer`, and that exit decides: 3 dispatches the edits as above.
- **It exits 0 or 4** ⇒ the edits run in this session, as that exit's row in § 57 says.

The rule on comments in code, for that brief:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/surface.py" \
  a-comment-in-code-is-written-where-somebody-asked-for-it-or-a-tool-reads-it \
  --root <work-root>
```

The reply carries the `ran_at` line the check printed for the edits, and its `report` lines.
