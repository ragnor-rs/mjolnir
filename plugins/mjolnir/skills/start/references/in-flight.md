# Start: an item this session already holds, step 1

What *in flight* means, and what each answer rests on, is
[`§ 10 → An item in flight in the session`](../../../config/schema/13-s10-branch-model.md#an-item-in-flight-in-the-session-and-the-start-it-stops)'s.

| `claim.py in-flight` exits | What this role does |
|---|---|
| 1, an item is held | ⛔ stops before step 2: choose no item, try no other candidate, put no plan question and run no `take`. Read the held item's title through the port's `read_item`. The reply names the item by identifier and title, its branch and its tree, says how to resume it as the refusal printed it, and carries each `unread` line |
| 1, and the item named is the one held | the same stop, said as this session's own claim: there is no second claim to take, and the reply points at resuming it |
| 3, unread | goes on to step 2. The reply carries the line as it came back, ⛔ never as *nothing in flight* |
| any, naming a branch with no issue behind it | that claim stops nothing: this role does what the exit's own row says, and the reply names the branch and the tree |
| 1 with a refusal of `--grouping-run` | the project runs no set of a grouping's items: the grouping reference answers it, as `milestone.py decide` does there |
| any other exit | the carrier failed: a stop, reported as it printed it |

⛔ The held item is not released or handed over, and its tree is not entered, to get past the stop:
whether it is resumed, handed over or given up is the person's. Handing it over keeps its ref, tree,
branch and open change for the session that goes back to it next, and is run on the person's word:
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/holder.py" hand-over --root <code-root> --item <number>`.
