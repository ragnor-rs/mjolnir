## The evidence a person is shown: one list of criteria, before the merge and after the deploy

[The evidence bundle](55-the-evidence-bundle-a-reading-of-the.md#the-evidence-bundle-a-reading-of-the-running-work-held-to-the-count-that-shows-it-ran)
was kept outside every tree and shown to nobody. The merge ask quoted the
reviewing role's record, and the accepting role read criteria off the item's body, which is a
second list beside the ledger's. The rule is
[`schema.md § 48 → The section the change's body carries`](../../plugins/mjolnir/config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-section-the-changes-body-carries-and-the-merge-ask-it-holds),
with the accepting half at
[`schema.md § 41`](../../plugins/mjolnir/config/schema/44-s41-what-a-deployed-item-is-judged-against.md#what-the-criteria-are-read-from-and-the-four-buckets-one-falls-in).

- **A section rendered, not written, and compared with a fresh render.** `qa.py render` produces
  the section from the records of the tests, the ledger and the bundle at the tree's state now,
  and `qa.py ask` compares the body's section with a fresh render line by line, folding only line
  endings, trailing whitespace and the blank lines around it. The section runs to the next heading
  at its own level or above, so text added under a subheading inside it is compared too. A hand
  edit, an added subheading and a section left from an earlier head read the same way: as not the
  render. That comparison is what makes "cannot disagree" hold, because the section carries no
  fact the records do not.
- **The ask, not a host gate, holds it.** A § 20 gate runs with what a checkout holds and nothing
  else, and the bundle lives in § 11's store, outside every checkout. So the section is procedure's,
  like the open-items section, rather than a `body_sections` entry, and the finishing role runs
  `ask` before it puts the question.
- **Stale withdraws; failing does not.** A reading taken at an earlier state, a QA pass that is
  not confirmed over the readings now (none recorded included), and a tree that is not at the
  change's head or carries anything beyond it each withdraw the ask. The missing pass is among
  them because the review found the gate otherwise passed a bundle no critic judged while it
  withdrew one a critic judged and a reading then extended. An open, failing or uncovered criterion
  is shown in the section and named in the ask, and the person decides on it. A test result the
  change owes is the exception: one that failed or did not run withdraws the ask, by
  [`schema.md § 7`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).
- **A dormant finding withdraws until it is fixed or the person leaves it.** The QA critic's pass is
  confirmed over it, because a critic can always name one more, and the ask waits for the fix,
  because a defect nobody returns to is the one the first rule is about. The fix does not send the
  bundle back to a critic: the same pass is confirmed again once the readings and the critic's own
  probes were run at the new commit, and the ask names the commit the critic read and what changed
  since. A pass owed for every such fix would make the passes endless again.
- **Accept names the ledger's ids.** Where a ledger is kept, `verify.py record` refuses a criterion
  the ledger does not hold and reports one it holds no reading for, which holds the item. Each row
  carries the bundle's latest reading beside the deploy reading, from the same derivation the
  section was rendered from, `qa.latest`. That reading is not judged stale
  against the deployed commit: a squash merge gives the deployed commit a name no reading was
  taken at, so the head it was taken at is shown instead.

### What this does not establish

No role has rendered a section over a real ledger yet, since no role opens a ledger in a live
session. A host that rewrites a body beyond its line endings and trailing whitespace would
withdraw every ask, and a live run is the first thing that would show it. The body of the change
that carried this rule read back from the host with no carriage return and the ask put over it.
