# Start: an item whose change may already have merged, step 2

Taken before the gate and before any claim, where a comment opens on the hold marker or the item
asks for a figure over later sessions or later merges.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" read --item <the item>
```

- **Exit 1** ⇒ the hold is unread. An auto-picked item is passed over and named so; a named one is
  a stop.
- **Exit 0 or 3** ⇒ no criterion waits for a deploy target. Go on.
- **Exit 4** ⇒ `unread` lists the criteria held on a deploy target. `readings` lists each one's
  readings in order. ⛔ One whose latest reading is `fail` is work left: the item goes on to step 3
  and the claim, stepped back first where the tracker keeps a status, by
  [`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#what-a-failing-criterion-does-and-the-step-this-facet-does-not-invent).
  One with no reading is the accepting role's, never read here and never work left. Go on.

⛔ **A figure over later sessions or later merges is waited for by nothing**, a row under `retired`
included, by
[`§ 41`](../../../config/schema/44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge).
No session is counted, and no figure is read.

**Whether the change landed is read off the host**:
`gh pr list --state merged --head <the item's claim branch> --json number,mergedAt,url`.

- **None merged** ⇒ the item goes on to step 3 and the claim, and its merge closes it.
- **Merged** ⇒ read against the base each criterion that is neither such a figure nor held on a
  deploy target. One that is not answered there, or that could not be read, is work left: the item
  goes on to step 3 and the claim like any other.
  ⛔ So does the umbrella item of a run of
  [`§ 63`](../../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item), named by that run, whose
  latest round added a criterion the base does not answer, whatever it is still held on.
- **Merged, with no such figure** in the item's text or under `retired` ⇒ this reference closes
  nothing. An item whose held criterion has no reading waits for the accepting role: an auto-picked
  one is passed over and named so, and a named one ends the pass. Any other goes on to step 3.

**Merged, with such a figure and no work left** ⇒ the item is closed in place of a claim:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/held.py" close --item <the item> \
  --change <the merged change's address> --criterion "<the figure, as the item words it>" […]
```

| exit | what this role does |
|---|---|
| 0 | the item is closed. Where the answer reads `ask_for_last_status: true`, the tracker keeps a status: ask the port for the last one with `--advance-to terminal` and one `--path` for each path the change touched, and report a refusal with the writer it names |
| 4 | a deploy-target criterion is unread, or the host says that the change has not merged: the item stays open, nothing is claimed, and the reply says which |
| 1 or 2 | the item was not closed: the reply says what was printed, and whether the comment was written |

After it, an auto-picked start goes to the next candidate, and a named one ends the pass. The reply
names the item, the change that merged and each figure that was not read.
