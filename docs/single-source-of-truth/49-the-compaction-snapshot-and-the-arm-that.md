## The compaction snapshot, and the arm that never blocks

`plugins/mjolnir/scripts/compaction.py --self-test` runs in the `Compaction snapshot` workflow,
with no credential and no network. The rule is
[schema § 23 → When a save is owed](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#when-a-save-is-owed-and-the-boundary-it-names).

What it holds, in repositories and stores it plants per run:

- **A snapshot where the item has no fresh artifact**, which the save artifact's own reading holds,
  naming `writer: script` and the compaction boundary, with a commit subject carrying `#` kept whole
  and the two fields a script cannot answer stated as not established.
- **Nothing written where an artifact is fresh**, by either writer, the store compared byte for
  byte; and an existing file of the snapshot's name never written over.
- **Nothing written with no store, no item on the branch, another event, or no configuration.**
- **Exit 0 on every path**, a torn payload and a failure inside the arm included, and no fetch or
  host call — read through a shim on `PATH` that is first shown seeing a git call, so its silence
  is not vacuous.
- **That `hooks.json` still registers the arm on `PreCompact`.**

**What is not held.** Whether the harness fires the event, and what its stdout does to the summary,
are facts about a live session: measured on 2026-12-20 and recorded in
[`docs/configuration-surface.md`](../configuration-surface/28-the-bookkeeping-role-and-the-two-keys-that.md#a-save-is-owed-at-a-compaction-boundary-and-a-script-leaves-one).
Whether a snapshot is enough to resume from is the quoting kind of judgement
[the round trip](48-the-bookkeeping-roles-derivations-and-the.md#the-bookkeeping-roles-derivations-and-the-round-trip-that-is-the-resumability-arm)
leaves to a reader.
