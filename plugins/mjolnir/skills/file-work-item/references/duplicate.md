# File a work item: the duplicate outcome, section 3

How the new material goes into the existing item is `tracker.duplicate`, which
[`§ 3`](../../../config/schema/06-s3-tracker-port.md#a-duplicate-is-folded-into-the-item-never-a-second-item-filed)
states:

- **`rewrite`**: the body is rewritten to what the work now is.
- **`append`**: [`duplicate-append.md`](duplicate-append.md).

Either body is written through the port's `write_body`, with the body as read beside it, by
[`§ 3`](../../../config/schema/06-s3-tracker-port.md#a-body-is-replaced-only-where-it-is-still-the-one-that-was-read):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --invoke write_body --argument <the item> \
  --argument "<the body to write>" --argument "<the body as read>"
```

An answer `refused` because the body changed is read again and composed again, never sent over it.
Where the operation is absent, the new material goes in the comment below.

Under either mode the source is cited in a comment, or in the run report where the tracker has no
comments.
