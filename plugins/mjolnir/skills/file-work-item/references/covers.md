# File a work item: what a blocked item still needs, section 4b

The rule is
[`§ 3 → What a blocked item needs`](../../../config/schema/06-s3-tracker-port.md#what-a-blocked-item-needs-read-before-its-blocker-is-related-and-before-it-starts).

**Write the reading.** `covers.py form` prints its fields. Start from what `owed` printed: its
`pairs`, `exclusions` and `mirrors` go in as they stand, the item being filed named `draft`, and each
row takes one answer.

- ⛔ An answer is what was found, never what was meant. Where nothing covers a criterion the answer
  is `gap`, and an exclusion that is this role's own idea carries neither `said` nor
  `not_exclusion`.
- An item `owed` lists as `unread` keeps no rows. Where the reason is that no heading of it is known,
  and one of those it carries does state its criteria, run `owed` again with
  `--heading <the item>=<that heading>`.
- A text `owed` lists under `beside` stands next to an item's list and is not read as a criterion.
  Where it states a condition, give it a row of its own.
- For a mirror, list the original's parts from its code, each with its path, before looking at the
  mirror.

**Hold it**, naming the same items, and none left standing under `named_and_not_related` that this
one unblocks or waits on:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/covers.py" check --file <the reading> \
  [--blocks <an item>]… [--blocked-by <an item>]…
```

| exit | what this role does |
|---|---|
| 0 | keeps the reading for section 5, and its `table` for the reply |
| 1 | fixes what `refused` names, and runs it again |
| 2 | a stop, reported as printed |
| 5 | puts each question it leaves open, as below |

**On exit 5**, put the question of each open entry through the question tool exactly as printed, one
to a call, then run `check` again: it reads the answer from the session's own record. An entry
carrying `answered` says what is left to do on an answer already given. ⛔ A pick stands until the
person types otherwise: no other answer closes what they chose to cover.

- **Covered in the item being filed** ⇒ the body is written again with it, held again by section 4,
  and the row answers with the new words.
- **Covered in an existing item** ⇒ only after that answer, its body is replaced through the port's
  `write_body`, then a comment on it says what was added and that the person asked for it. ⛔ Where
  the question said that work on it is under way, the reply names the branch, so the session holding
  it can be told.
- **Another item covers it** ⇒ find it, and answer with its words. The blocker is not widened.
- **A run with no person** ⇒ it stops here. Nothing is filed, no relation is written and no item
  changes, and the report carries the open entries.
