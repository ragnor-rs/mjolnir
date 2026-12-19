# Load: an unrecorded base, or several code roots, step 3

- Pass `--base <the integration branch>` where this tree's clone records no default and its claim
  records no base. A named base overrides the recorded one, so naming the integration branch for a
  tree cut from a grouping's branch measures it against a branch its work does not land on
  ([`§ 10`](../../../config/schema/13-s10-branch-model.md#the-claim-on-a-work-item)).
- Where § 1's collection carries several code roots, run it **per root the work is in**, the root
  read off the item by [`§ 4.7`](../../../config/schema/07-s4-work-item-facets.md#47-code-root),
  not off the branch.
