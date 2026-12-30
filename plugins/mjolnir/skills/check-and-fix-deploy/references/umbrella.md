# Check and fix a deploy: the one umbrella item, step 6

The rule is
[`§ 63`](../../../config/schema/70-s63-the-check-and-fix-of-a-deploy.md#the-one-umbrella-item)'s. The
entries of the round, with the two criteria each one gives the item, come from the carrier:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> entries --run <the run>
```

## The run has no umbrella item yet

Enter [`skills/file-work-item/`](../../file-work-item/) with the entries as the request. It searches
for duplicates, takes the grouping and drafts the body as for any item, and its own reference for
this case says what changes. ⛔ **One item, never one for each defect**: the split it proposes on
other requests is not made here. The item carries the `title` the answer printed, one entry for each
defect, and the two criteria of each as its acceptance condition. The create carries the run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --deploy-check <the run> \
  --invoke create_item --argument "<the title>" --argument "<the body>"
```

- **Refused over the run** ⇒ what it names is done first. ⛔ The item is never created another way.
- **Refused because no start of the person's could be read** ⇒ the same command again with
  `--asked "<the message they started this with>"`, in their own words.
- **Exit 5** ⇒ the person has to say. The question it printed is put to them, exactly as printed and
  alone, and the same command is run again.

## The run has one

The entries of this round are added to its body through the port's `write_body`, beside the ones
there: an entry marked `again` updates the one it repeats, and its criterion on the target stands as
unanswered again. The body states what is true now, so an entry whose defect is gone stays only with
the reading that shows it.

⛔ **Then the item is made takeable again where the last merge closed or advanced it**, before the
starting role is entered:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --revert-on work_added_under_a_finished_item \
  --argument "<the umbrella item>"
```

Where the project rules no such edge the ask is refused with `reversals` named, and the person is
asked to reopen the item. ⛔ No second item is filed in its place.

## The items that failed

Both ways end here, once for each round:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_check.py" --root <skills-root> tell --run <the run>
```

It writes the comment that names the umbrella item on each failed item, holds the ones nobody
accepted yet, and writes the round and the count on the umbrella item. An item listed with
`not_held` could not be held: the reply names it with the reason, since nothing keeps it from being
accepted. ⛔ A comment that failed is read back before anything is written again.
