# Deploy: mark the grouping released, step 9

⛔ **The grouping is not marked released until the project's full test suite has passed at the commit
the target serves, or the project states that it has no tests**, by
[`§ 56`](../../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases). This role
launches nothing at a target. It reads the record, in a tree standing at that commit:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_runs.py" read --skills-root <the skills root> \
  --version "<the grouping's own value>" --item <each item the batch carries> \
  --root <a tree at the commit the target serves>
```

Exit 0 lets the mark go on, and the reply carries `says` as printed. Exit 3 lets it go on too: the
project cuts no release and owes no suite. Exit 1 is a stop: the mark is not made, and the reply
names every refusal, the grouping staying open. Exit 2 is the same stop, naming what could not be
read. The runs are the releasing role's, taken before its version bump, which is the one commit they
stand across.

**Otherwise the mark goes through the port, and the writer read is
[`§ 4.8`](../../../config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s `closed_by`
and never a status's**:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/port.py" \
  --mark-released "<the entry's grouping>" --argument "<the grouping's own value>" \
  --as-writer deploy
```

⛔ **That flag is the only route to the mark, and naming the operation underneath it is refused** —
the writer guard sits inside the resolution, exactly as step 8's does for a status.

- **The two writers are honoured independently**: a close refused for its writer says nothing
  about the items, and items refused for theirs say nothing about the close. The reply reports both.
- ⛔ **Where the capability is absent the run names the step and the grouping it is about, by the
  value this deploy read, continues, and the reply records the grouping as still open.** That is
  [`§ 3`](../../../config/schema/06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s stated
  fallback — never a grouping reported as marked, nor a step dropped in silence. No address is
  composed for it: where a person goes to mark it is the tracker's own fact, which
  [`the boundary`](../../../config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
  bars this role from inventing.
- **After step 8 and not before it.** A grouping marked released over items that did not move is
  a release announced for work the tracker still shows as unreleased.

**Step 10's reply says whether the grouping was marked released** — marked, **refused** with the
writer named, or **still open with the step and the address handed over**, which is the capability
absence and not a failure. Reported beside the items' own outcome and never folded into it.
