# Finish: an approval the person gave in advance, step 8

Read where `merge_ahead.py admit` exits other than 3. The rule is
[`§ The loop → An approval the person gives in advance`](../../../config/schema/03-the-loop.md#an-approval-the-person-gives-in-advance),
and the record is
[`§ 7`](../../../config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads)'s.

`--item` repeats, and `--no-item` stands in its place for a change with no item behind it.
`--criteria-met` says that this pass read no criterion of the item as failing. Where it read one,
`--criterion-failing "<the criterion>"` takes its place, once for each. ⛔ Neither is passed on a
criterion nobody read: that one is named in the reply. ⛔ `--undecided "<the decision>"` is added once
for each design decision the change's body carries to the merge ask with no side picked.

| Exit | What it says | What this step does |
|---|---|---|
| 0 | the record is written at this commit | make the merge call with no question, then the reply below |
| 1 | the approval stands, and the change is still the person's to decide | ask the merge as step 8 states, naming each entry of `reasons`. Where one says that a person checks the change first, the ask is the merge offer |
| 2 | the call or the configuration is wrong | fix the call and run it again. Where it cannot be fixed, ask the merge |
| 3 | no such approval covers the change, or a person merges on the host | ask the merge as step 8 states, or, on the host, [`person-on-host.md`](person-on-host.md) |
| 4 | the person's wording leaves it open | ask the merge with the `options` printed, labels and descriptions unchanged, alone in their call and none recommended |
| 5 | the change is not ready | nothing is asked. Fix what `unready` names, or wait for the run, then run the command again at the head that stands |

- ⛔ **A push after exit 0 is a new commit**: run the command again there. The guard refuses the
  record of an earlier commit.
- **A record whose write is unknown exits 5** and says so. Read the change's comments before it is
  run again.
- **On exit 4 the first option approves this commit too.** Record it by the ordinary command, the
  label as `--given`. The next merge is admitted by `merge_ahead.py`, which reads the pick itself.
- **A design decision the role settled, or a move of the item that is the person's, does not bring
  the question back.** The reply states the decision. One nobody settled does, by `--undecided`. The
  move is not part of the approval: ask it alone, once
  the merge is read back, as [`merge-ask.md`](merge-ask.md) states for the merge offer.
- ⛔ **Nothing but this command writes such a record.** The record command refuses its name.

**The reply after exit 0** says that the merge was made on the approval given in advance, quotes the
words and says when they were typed. It carries what the question would have carried: the change's
address, the item, the runs, each design decision, every line printed under `choices`, each
criterion held or unread, each entry of `notes`, and what the merge policy did not find proven,
where the project states one.
