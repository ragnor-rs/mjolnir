# Finish: what is established before the merge, step 8

These are established before the merge, because each is cheap now and expensive after.

1. **Whether anything is based on this branch.** Retarget-on-merge does not fire reliably:
   deleting the head branch closes every change based on it instead of moving it to this one's
   base. Recovering one is not a reopen — a host refuses to reopen a change whose base ref no
   longer exists, so the branch has to be pushed back at its old tip, the change reopened,
   retargeted, and the branch deleted again. **Retarget the dependents first, then delete.**
2. **That the merge target is the change's own base**, which is not necessarily the default
   branch. A change based on the wrong one is a mistake to report, not to merge.
3. **That the tree is clean here too**, so
   [`§ 6`](../../../config/schema/09-s6-commit-behaviour.md#6-commit-behaviour)'s dirty-tree
   derivation applies at the merge and not only at the commit. Step 10 removes the tree and takes
   everything git does not track with it, and the merge is what makes that step reachable.
4. **That the tracker answers at all.** A merge whose item never moved is invisible work, and step 9
   comes after the irreversible act. So the port is reached for a read before the merge, and an
   unreachable tracker holds it; `§ 3`'s fallback covers a capability that is *absent*, which is
   different from a host that is not answering.
5. **That what the merge closes is what was meant**, by
   [`§ 3 → What a merge closes`](../../../config/schema/06-s3-tracker-port.md#what-a-merge-closes-and-the-comparison-that-holds-it),
   which states which items are meant, what each answer does, and why a commit message is read too:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" --closing-of <the change> \
     --intend <each item meant> --landing-text <the squash subject, where one is passed>
   ```

   A difference withdraws the merge ask, and the reply names each item with the text the command
   printed. Exit 3 is *unread* and never *the same*: `failed` is false where the capability is
   absent and true where the host did not answer.

   ⛔ An item reads as missing where its change was opened while a row now under `retired` in
   `held.py read` withheld the closing reference. Write the reference that `held.py closing` prints
   into the body, then run the comparison again. Where the item asks for a figure over later
   sessions or later merges and no ask is put, the reply names it, says that it was not read and
   that the merge closed the item.

The method is named in the merge call and read from the configuration, never inferred —
[`§ 2 → How a pull request lands`](../../../config/schema/05-s2-code-host.md#how-a-pull-request-lands),
which states the values and why no reader derives one from the shape of the integration branch. No
count of them is carried here. The stated method is checked against what the host permits before
the merge, one way only: a method the host forbids is a stop naming both, while a host permitting
more than the project lands by is no finding. It is a read of the repository rather than of the
change — a pull request carries no merge-permission field, so nothing read in step 6 answers it.
