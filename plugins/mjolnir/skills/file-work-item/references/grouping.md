# File a work item: the grouping

Contents: the order § 4.8 states, the command that answers it, and what each answer other than the
refusal makes this role do.

**Which grouping the item goes into is read through one command, never decided here.**
[`§ 4.8`](../../../config/schema.md#48-grouping--what-a-set-of-items-is-planned-into) states the
order: a value given on the request wins, then the project's stated map from another facet, and
otherwise the grouping is asked for.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --grouping-default [--grouping <name>] \
  [--from-value <the item's value of the mapped facet>] [--given <the grouping on the request>]
```

- **`--from-value` is the value handed or already on the item**, never one worked out — a map
  from the tier is not a licence to rank the work.
- **`map`** ⇒ the item goes into that grouping, and **the report names the rule** the answer
  carries, so the reader of the item can see the value was the project's map and not a choice.
- **`position`** ⇒ the map names a position among the open groupings rather than a grouping, and
  the position is counted over the tracker's own order by the port rather than here:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --default-of [<the grouping's name>] \
    [--from-value <the item's value of the mapped facet>] [--given <the grouping on the request>]
  ```

  `position` back ⇒ its `value` goes into the grouping's field in `create_item`'s own fields, and
  the report names the rule and any `fallback` the answer carries. `none_open` ⇒ nothing is filed,
  and the reply says a grouping has to be created first. `ask` ⇒ asked for as below, with every
  open grouping the answer lists.
- **`ask`** ⇒ the grouping is asked for, with the answer's reason, before anything is written.
- **`discoverable`** ⇒ the tracker names the current grouping, and it is read there, through
  [`§ 3`](../../../config/schema.md#the-operations-and-what-an-absent-capability-does)'s
  `read_current_grouping`:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --current-of [<the grouping's name>]
  ```

  One open value ⇒ its `value` goes into the grouping's field in `create_item`'s own fields, and
  the report names it by its `name`. None or several ⇒ the answer's `ask` says why, and the
  grouping is **asked for** with every open value listed by name; ⛔ never the first one. A
  capability that is absent takes its stated fallback, and the grouping is asked for the same way.
