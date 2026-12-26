## 6. What the review role adds

The role can be carried out in two ways: delegate the review to a shared reviewing carrier and read
no code, or read the diff itself and drive a browser against a running instance.

**Two hard contradictions:**

- **Who merges.** A reviewing role can end on the merge, the item's move and the branch's deletion,
  or say nothing of them. Settled by the boundary: the
  finishing role already owns the merge, reading it back from state, the item's move and the
  tree's release, so a merging review's last section is a second home for that role. The reviewing
  role records; it never merges and never waives.
- **Who performs the review.** Ruled **both**, which is a synthesis and not one of the two
  positions. A delegated pass is invoked where the project has one, *and* the diff is read
  regardless, because a delegated pass that found nothing is not a verdict. The cost: a project
  whose reviewer is a delegated pass also pays a diff read.

**Enforcement through a hook.** A hook on the asking tool can record the answer and refuse the merge
where no record exists for that repository and number; or a hook can hold every merge behind an
unconditional ask that reads no record and that no review can silence. The ruling is that
**procedure produces a record and enforcement reads it** — the first is an instance, and the second
shows that enforcement reading nothing leaves the asking to procedure. The reviewing role records
how deeply it read whether or not a hook is installed, and says which of the two situations it was
in; the one question a person answers is the merge ask, which the finishing role puts and the guard
reads, and what refuses an act on the strength of that record is #16's.

**What a review is easily missing:**

| Capability | What is lost without it |
|---|---|
| **The hand-over** — instructions somebody can follow, each item an act and an observation, with what is already known and which checkout a service is bound to | A summary of what would have been checked, handed to someone starting cold |
| **A document the change contradicts and does not update** is a finding against that change | A change landing against a stated behaviour nothing records any more |
| **The inspection is disclosed rather than assumed** — what the reviewing pass read, and did not, is recorded and carried into the one ask that licenses the merge | Merging unasked, and holding a change nobody intends to look at — the same failure in two directions. Asking *is anyone going to look* is retired: the disclosure is what the person is owed, and the merge ask is where they answer |
| **An empty check list has causes worth telling apart** | Absence of signal read as green. [schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host) bars the *conclusion* and enumerates different causes, so a workflow configured to skip an uninspected change is in neither it nor the role |
| **A local run of a command the host already ran adds nothing**, and its complement: a check no workflow mirrors is the one that *must* run locally. The first is also enforced in a hook, which only lets the second through. One exception, decided 2026-12-22: the tests a change affects run locally, because they have to be green before a change exists for the host to run ([`schema.md § 31`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)). Since 2026-12-25 a run before the push is not that repetition: the host has run nothing yet, and what fails here never reaches the person as a failed run ([ruling 101](10-4-the-rulings-part-7.md#101-whether-the-checks-a-push-starts-run-on-the-sessions-machine-first)) | Either a shared machine spent twice for one answer, or a tier nothing ever runs |

**Measurements this repository contributed**, each from reviewing its own changes. A force push is
forbidden; what these add is why an amend is refused and why the second commit costs nothing.

- **A latent defect scores as a non-defect.** Reviewing a change that *was* a gate, every
  independent scorer reproduced a real defect and every one returned the same middling confidence,
  for the same stated reason: verified, will be hit, but the tree is green today. Applied
  mechanically, the confidence cut would have reported *no issues found* on a new file carrying
  fourteen reproduced defects. So *real* and *firing* are separated and both reported, and a
  reproduction is the score, which removes the confidence number from the decision. The scorer
  count rests on a session record and is not written here; the fourteen is on the change itself.
- **A probing reviewer needs an isolated copy.** Parallel verifiers told to probe in memory planted
  files into the live tree, whose branch is another session's claim. Naming the mechanism is what
  worked; *in memory or a scratch copy* was not enough.
- **A reviewer reads the head the host reports**, never the sha the session remembers: readers given
  a branch's first commit reported an already-retracted claim as live text.
- **A fix after the push is a second commit.** An amend and a force push is refused as destructive,
  and the second commit is the better record anyway.
- **A local check reads the working tree, which is not what a commit takes.** Edits a merge had
  staged, verified green by every local check and then edited again, were left out of the commit —
  so the gates had answered about a tree that never landed, and the pushed change carried a
  duplicate key its own reader resolves in silence. It is
  [schema § 10](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to)'s wrong-tree
  rule one level down, and the measurement is this role's own reconciliation.
- **Convergence is evidence about a finding, not about its reasoning.** Three of five independent
  readers agreed on one that was false; what their agreement established was that the surrounding
  prose did not say what each clause referred to.
- **A delegated reviewing carrier inherits none of the delegating role's context**, so every
  requirement a role places on a finding travels *in* the delegation rather than beside it.

**What the role executes and what it keeps apart.** The role carries a step that
*executes* the change's plan — with what counts as an
observation, ticking only what was observed, re-running from the top after a fix, never ticking an
item that could not be run, and writing the observation onto the item's own line. It also keeps two
questions apart, who *runs* the plan and who *looks* at the result, of which only the second is
declinable. What belongs to the finishing role — the squash subject's references,
retargeting dependents before deleting a branch, an item not advancing while a sibling change is
open, and an unreachable tracker holding the merge rather than being discovered after it — is in
that role.

Two things need no ruling because an existing one already strikes them: crediting a tool as a
co-author on the fix commit and putting a generated-by marker in the comment a review posts are both
barred by
[schema § 6](../../plugins/mjolnir/config/schema/09-s6-commit-behaviour.md#authorship-is-procedure-not-configuration), and
the commit-message mechanism is settled by ruling (2).
