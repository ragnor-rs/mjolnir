# Start: a label that yields once its grouping is exhausted, step 3

[`§ 5 → A label that yields once its grouping is exhausted`](../../../config/schema/08-s5-readiness-gate--an-ordered-predicate.md#a-label-that-yields-once-its-grouping-is-exhausted)
states the rule and what counts as takeable, cited and not restated. What is this role's is the
reading and what it does with it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/yields.py" read --root <skills-root> --code-root <code-root> \
  --item <the item> [--grouping-value "<the value the item carries>" [--grouping <name>]]
```

The value is the one the item carries, read off it as step 4 reads it for `--grouping-value`; an
item carrying none is run without it.

- **It exits 0** ⇒ every yielding label the item carries yields, and the entry is answered as
  passed. The reply names the label and the reading that showed the grouping exhausted.
- **It exits 3** ⇒ a label holds, and the entry fails with its own stop and `on_fail`, as any
  `label_absent` does, and the start stops there as step 3 does on any failed entry. The reply
  names the item the reading found takeable instead.
- **It exits 2** ⇒ a reading could not be taken, so the label holds: the entry fails, and the reply
  names what went unread, never that the grouping is exhausted.
- **It exits 1** ⇒ the configuration or the command was refused, and the entry is unanswered.
