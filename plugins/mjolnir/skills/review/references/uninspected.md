# Review: a change in a state meaning not yet inspected, step 9

A host state meaning *not yet inspected* is one of the records a gate reads on the change, not a
second mechanism: a change left in it says a person's part is outstanding, and taking it out of
that state says their part is done. Whichever carrier is used, the answer is written as an answer,
because a state with two readings records nothing.

A host's mergeability field does not say whether an uninspected change can be merged: a change can
report itself mergeable while its own state word says otherwise. Read the state word, not the
boolean, and say which it was. Taking a change out of an uninspected state may or may not start new
runs, which is the `ready_for_review` type's fact
([`§ 2 → What a trigger states`](../../../config/schema/05-s2-code-host.md#what-a-trigger-states-the-event-the-types-of-it-and-the-ref))
— so the runs are re-read afterwards rather than assumed to be the ones step 8 saw.
