# Finish: what is established before the merge, step 8

These are established before the merge, because each is cheap now and expensive after.

1. **Whether anything is based on this branch.** Retarget-on-merge is unreliable: deleting the head
   branch closes every change based on it, and a host will not reopen one whose base ref is gone
   (recovery: push the branch back at its old tip, reopen, retarget, delete again). **Retarget the
   dependents first, then delete.**
2. **That the merge target is the change's own base**, not necessarily the default branch; a wrong
   base is reported, not merged.
3. **That the tree is clean here too**, by
   [`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#6-commit-behaviour)'s dirty-tree
   derivation: the merge makes step 10 reachable, whose removal takes everything git does not track.
4. **That the tracker answers at all.** An unmoved item is invisible work and step 9 follows the
   irreversible act, so the port is read first and an unreachable tracker holds the merge. `§ 3`'s
   fallback covers an *absent* capability, not a host that is not answering.
5. **That what the merge closes is what was meant**, by
   [`§ 3 → What a merge closes`](../../../config/schema/06-s3-tracker-port.md#what-a-merge-closes-and-the-comparison-that-holds-it),
   which states which items are meant, what each answer does, and why a commit message is read too:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --closing-of <the change> \
     --intend <each item meant> --landing-text <the squash subject, where one is passed>
   ```

   A difference withdraws the merge ask, and the reply names each item with the printed text. Exit
   3 is *unread*, never *the same*: `failed` is false where the capability is absent and true where
   the host did not answer.

The method is named in the merge call, read from the configuration and never inferred —
[`§ 2 → How a pull request lands`](../../../config/schema/05-s2-code-host.md#how-a-pull-request-lands)
states the values. It is checked first against what the repository permits (a pull request carries
no merge-permission field), one way only: a forbidden method is a stop naming both; a host
permitting more is no finding.
