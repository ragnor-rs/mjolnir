# File a work item: the grouping

Contents: what each answer of `--grouping-default` other than the refusal makes this role do, and
where the value goes in `create_item`.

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

  `position` back ⇒ its `value` goes into the grouping's place in `create_item` (below), and
  the report names the rule and any `fallback` the answer carries. `none_open` ⇒ nothing is filed,
  and the reply says a grouping has to be created first. `ask` ⇒ asked for as below, with every
  open grouping the answer lists.
- **`order`** ⇒ the project works its groupings one after another, and the item goes into the first
  open one. Which one that is comes from the same `port.py --default-of` command as above. `order`
  back ⇒ its `value` goes into the grouping's place in `create_item` (below) with no question, and
  the report says which one and why, in the words of the answer's `report`. `none_open` ⇒ as above.
  `ask` ⇒ asked for as below, with the reason and every open grouping the answer lists; ⛔ never the
  next one in the order.
- **`ask`** ⇒ the grouping is asked for, with the answer's reason, before anything is written.
- **`discoverable`** ⇒ the tracker names the current grouping, and it is read there, through
  [`§ 3`](../../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s
  `read_current_grouping`:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --current-of [<the grouping's name>]
  ```

  One open value ⇒ its `value` goes into the grouping's place in `create_item` (below), and
  the report names it by its `name`. None or several ⇒ the answer's `ask` says why, and the
  grouping is **asked for** with every open value listed by name; ⛔ never the first one. A
  capability that is absent takes its stated fallback, and the grouping is asked for the same way.

**The grouping's place in `create_item`**: where the grouping is a milestone, the port's
`--grouping-value "<the value>"` beside `--invoke create_item`, which the port requires where every
grouping the project carries is a milestone and refuses where none is; otherwise the grouping's
field in the create's own fields.
