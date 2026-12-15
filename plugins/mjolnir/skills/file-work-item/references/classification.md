# File a work item: the classification set

Contents: holding the labels to the project's § 4.9 set before `set_labels`, and a request the set
cannot place.

**The labels that classify the item come from
[`§ 4.9`](../../../config/schema/07-s4-work-item-facets.md#49-classification--the-closed-set-of-labels-an-item-is-filed-under)'s
set and from nothing else**, where the project states one. Ask the reader before `set_labels`, with
every label the item is about to carry:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --classification-for <every label the item will carry>
```

- **`holds`** ⇒ write them.
- **`refused`** ⇒ each problem is named. Change the labels and ask again; never write over a
  refusal.
- **`none` or `unstated`** ⇒ the project holds no set, and the labels are written as before.
- **A request the set cannot place** — no value in it fits — is reported in the reply with the set
  named. No label is invented, and the item is not left unclassified: which label it needs is then
  the person's to answer, and § 4.9 states why.

At the read-back, in § 6:

The labels are checked by asking `--classification-for` again with every label the read-back item
carries, not the labels this role meant to write. A `refused` answer is a filing that is not done:
fix the labels and read the item back again.
