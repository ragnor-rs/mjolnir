## The batch a person is asked to QA

**Without a batch, a person is asked about every landed item or about none.** § 41 judges one
deployed item when a person starts it, § 51's grouping QA is machine readings that ask nobody, and a
project with no grouping has no point at which a set of landed work is complete. Asking about every
item costs too much for a typo fix, and asking about none tells the person nothing to try and
records nothing they found. The rule is [`schema.md §
58`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#58-the-batch-a-person-is-asked-to-qa-and-the-verdict-recorded-per-item).

- **A batch is sized by what landed, and the project states the sizes**, at
  [`schema.md § 58 → What the project states about a batch`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#what-the-project-states-about-a-batch).
  A label or a changed-line count makes one item a batch on its own, and a count or a total size
  closes a batch of smaller ones. A project asking for batch QA and stating none of them is
  refused, because nothing would ever close.
- **The batch is derived and nothing keeps it**, at
  [`schema.md § 58 → What a batch is`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#what-a-batch-is). The
  store § 11 resolves may be any directory a project states, a temporary one emptied overnight
  included, and a batch takes days to fill. So the open batch is the landed items that
  carry no verdict, read from the repository and the tracker each time.
- **The evidence is read from the merged change's body, not from the bundle**, at
  [`schema.md § 58 → The ask, made once`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-ask-made-once).
  § 48 binds a reading to the tree it was taken at, and after the merge that tree is gone.
- **A verdict covers its batch whole, and an item not looked at is recorded as that**, at
  [`schema.md § 58 → The verdict`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-verdict-a-person-gives-on-each-item).
  The read stops at the newest batch carrying a verdict, so a batch answered in part by choice
  would leave its older items read as answered. The third verdict is what lets a whole batch be
  recorded without one being guessed. A batch answered in part by a write that failed is a
  different case and is read for: that batch is read to its oldest landing, what is missing is
  reported as owed, and no later batch is recorded until it is finished. The same refusal holds
  while a failed item's follow-up is owed, which is why an owed failure cannot fall behind a later
  batch and out of the read.
- **A failed item steps back on a trigger of its own**, at
  [`schema.md § 58 → What a failed item becomes`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#what-a-failed-item-becomes)
  and [`schema.md § 32`](../../plugins/mjolnir/config/schema/35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards).
  `acceptance_rejected` is a criterion failing on a deployed target, and a project that rules it
  rules a different event. A project ruling no edge for `qa_rejected` has the item stepped back on
  `work_added_under_a_finished_item`, or reopened by the person where it rules neither.
- **The carrier holds the shape and never the judgement**, at
  [`schema.md § 58 → The batch QA carrier`](../../plugins/mjolnir/config/schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md#the-batch-qa-carrier-and-what-it-never-decides).
  Whether an item works is the person's. What a script can hold is that a verdict names a person,
  carries their words, covers the batch whole, and that a failure led to a step back or an item.
