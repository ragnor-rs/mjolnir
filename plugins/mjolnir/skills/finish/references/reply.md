# Finish: what the reply carries, step 11

This is the reply of every pass that does not hand over at step 6 — a later pass, or a first pass
going on into step 7 — at a stop or after the merge, and not a no-change pass. The reply carries:

- the three read-back facts: the merge, the item's move, the release — each with what was read
  rather than what was attempted, and for the merge **both** reads: the change's state and whether
  the branch ref is gone; and for the release, that the tree was left before it was removed, or
  that no exit was available and the tree is therefore reported rather than released; and what the
  tree's stack left on the machine, each thing removed or kept with its reason, by
  [`teardown.md`](teardown.md), where it stood one up;
- after a landing of a change, what `prune.py host-merged forward` said of the shared checkout:
  fast-forwarded, already there, left untouched and for which case, or a reading that failed;
- after a landing, the artifact: where it was written, the boundary it names, that `save.py check`
  held, and under `committed: true` that it was left uncommitted — or that no store is carried and
  nothing was written;
- after a merge the project's policy admitted without an ask, each line `merge_policy.py` printed
  under `choices`, and after one the person made on the host with no ask, each `research.py choices`
  prints: what a role chose by
  [the test § The loop states](../../../config/schema/03-the-loop.md#a-choice-that-is-easy-to-undo-is-taken-and-listed-never-asked),
  the option it took and the others. Where none is printed, nothing is said of them;
- found work with its fixing commits, by
  [`§ Nothing is deferred`](../../../config/schema/03-the-loop.md#nothing-is-deferred);
- every one of § 2's preconditions that ran, and its verdict;
- **every check the project's done list carries**, by name, with its verdict, who answered it and
  — for one carrying a command — the command and the tree it ran in; every check that could not be
  answered said as unanswered, and an empty list said as empty rather than passed over;
- where the project states performance targets, each one's reading as `performance.py read` printed it,
  those the change did not concern included, and any cost the person refused;
- which of step 8's pre-merge establishments held, and what each found — the dependents, the base,
  the tree, whether the tracker answered, and what the merge closes against what was meant;
- where the project reads how much a change can break, the `reply` lines `scenarios.py` printed: the
  radius and why, and how many end-to-end scenarios did not run, each declined one by name;
- where the project's checks follow that radius, the checks `local_checks.py report` names as left
  out, with the radius and the reason, and those `settle` lists under `left_out`: never counted
  among the passed ones;
- **how the merge ask was answered**, where that answer was recorded, and what the reviewing role's
  record said was read and not read — the depth quoted rather than summarised, a reading nothing
  could take named with what stopped it, and the fact that this pass wrote that record itself where
  the project maps no reviewing role; an ask nothing answered is reported as unanswered and the
  change as still open;
- the first time after the person types an approval given in advance, what `merge_ahead.py read`
  prints, in one or two lines: what it covers, what it needs and when it ends;
- where the merge was made on such an approval, that it was, with the words, when they were typed
  and the facts [`merge-ahead.md`](merge-ahead.md) lists;
- ⛔ where the person merged without checking, that the check was not made and who waived it, in
  those words, and nowhere that a person verified or checked the change;
- that this was the only verification question put to a person, said plainly, together with any
  ask another section owned that this pass also made, named with its section;
- the method the merge was performed with and that it was read rather than inferred, with what the
  host was found to permit; and which of the three `delete_branch` arms applied;
- which port fallback was taken, where one was, and any sibling change that is holding the item
  where it is;
- where the project asks for batch QA, what `qa_batch.py decide` read: the batch and why it is
  open, the ask put whole, the batch named as waiting, or that it went unread; and every item
  still owed a follow-up, with what was done about it;
- anything that could not be established, named rather than omitted
  ([`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish));
- anything needing the person running this, asked with the options. The pass is not finished while
  a question it raised is open.
