# Deploy: advance the batch, step 8

**In a run naming several targets this step is entered only on `deploy_targets.py verdict` exit
0**, once, for each advancing target in the order named, and an item an `after` step of any target
of the run is holding is not moved
([`several-targets.md`](several-targets.md)).

**Where the entry states a tree condition holding the advance, step 3's command is run again
here, before any move**, by
[`§ 33`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#what-the-tree-must-be-for-the-deploy-and-for-the-advance)'s rule
that a command which changed the tree changes the answer. A condition not met now holds **every**
item and the grouping's mark in step 9; the reply names it and what the tree held, and nothing is
moved.

⛔ **Otherwise: only the items step 4a put in the batch, only where step 7's `--advance-for`
verdict holds nothing, and only for an item none of whose `after` steps is holding it.** The move
goes through the port, asked for as a **role** and never as a status word, and this role asks as the
writer the deploy is:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" \
  --advance-to "<the entry's advances>" --argument "<the item>" --as-writer deploy
```

**Where that status states several writers**
([`§ 4.2`](../../../config/schema/07-s4-work-item-facets.md#a-status-several-writers-reach-a-class-of-item-each)), the call
also carries `--path <path>` once per path the item's own closing changes touched,
repository-relative. Where a change could not be read, none is passed and the refusal goes in the
reply with the item.

⛔ **That flag is the only route to the move, and naming the operation underneath it is refused** —
the writer guard sits inside the role resolution, so an invocation that named `set_state` would be
writing a status word this role chose, which
[`§ 3`](../../../config/schema/06-s3-tracker-port.md#3-tracker-port) forbids.

- **Each item's current role is read where it is advanced**, by
  [`§ 32`](../../../config/schema/35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards)'s rule: a reading taken in step
  4a is not reused, since a step backwards can land between the two.
- An item whose role is not the one this target's advance is made from is **named and not moved**.
- **A refusal naming another writer is the configuration working**: the move is
  reported for that writer to make, and nothing is written. ⛔ **Except a move to `terminal`
  refused naming `procedure`**: that move was the finishing role's after the merge and was missed,
  so the same call is made again without `--as-writer`, with the same paths, and reported as that
  missed move made here. Below `terminal` that refusal is the configuration working, as above.
- ⛔ **An item the tracker already holds at the role this target advances to, or past it, is named
  and left alone** — the move a merge's automation made and the move this target makes are different
  edges, and writing the second over the first is the double transition
  [`§ 33 → Publishing a grouping`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#publishing-a-grouping-and-the-precondition-that-holds-the-whole-target)
  rules out. Which items those are is read, not judged, by the same question the precondition is
  asked with, aimed at this target's own `advances`:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" \
    --short-of "<the entry's advances>" --argument "<each item in the batch>"
  ```

  Everything it reports **short** is an item to advance; everything it placed and did not report
  short is already at that role or past it, and is named, not written to. An item it could not
  place is advanced by nothing and reported unplaced — the same direction the
  precondition takes, for the same reason.
- ⛔ **Nothing else about an item is touched.** Not its text, not a label, not a date —
  [`§ An artifact states what is true now`](../../../config/schema/03-the-loop.md#an-artifact-states-what-is-true-now)
  is not this role's to answer.
