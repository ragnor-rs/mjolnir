## Bounding the window at the call, and what the harness gives a hook to do it with

[`schema.md § 22`](../../plugins/mjolnir/config/schema/25-s22-what-enters-the-window-bounded-where-the.md#22-what-enters-the-window-bounded-where-the-call-is-made)
is the enforcing half of
[the section on the window](18-the-window-is-a-resource-the-loop-spends.md#the-window-is-a-resource-the-loop-spends).

The [recorded findings](18-the-window-is-a-resource-the-loop-spends.md#what-the-published-measurements-establish) rank what hurts a window
and name summarising it as the lossy way to spend one; § 11 has what the next pass needs written.
The window is also spent one call at a time: a guard acting after the summary acts on what survived
it, and a guard at the call acts on the thing itself.

The harness publishes three places a hook can act, and a fourth this facet does not use. A hook
answering before a call may refuse it or replace its arguments outright; a hook answering after one
may replace what the call returned. The fourth is the event that fires before a window is
summarised, `PreCompact`. It did not fire in the measurement recorded in the project store for this
repository, which carries no date. It was measured firing on 2026-12-20 under Claude Code 2.1.326,
for a manual and an auto compaction
([below](28-the-bookkeeping-role-and-the-two-keys-that.md#a-save-is-owed-at-a-compaction-boundary-and-a-script-leaves-one)), and
[`schema.md § 7`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under)
records the result. It acts on the whole window rather than on a call, so it bounds nothing here:
it leaves a save artifact and refuses no compaction, and the arms this facet ships are the three
that answer on a call.

**Why a result limit is a key.** A result's own length passes
[the threshold test](18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against): the event that fires after a call
carries the result, so its size is readable exactly when there is something to decide about it.

**Why the exemption is a project's list rather than a case inside the guard.** This toolkit ships a
role that forbids truncating its own evidence output, because the measurement is recomputed whole
for the half that was cut off. A blanket bound would contradict a shipped role, and a name in the
guard's own code is one no project could see or extend. What a project may not truncate is its own
fact, as its mirrored commands are.

### What a hook may tell the session rather than the person

The rewriting arm is the first thing in this toolkit that changes a call and lets it run, so the
channel it reports through matters. A bound added silently is a bounded result read as complete —
a *wrong* premise instead of a noisy one, the worst of the three ranks quoted above.

The two channels are not interchangeable, and which one reaches the session was measured per
event — [recorded there](../single-source-of-truth/13-the-rules-loaded-rather-than-checked.md#the-rules-loaded-rather-than-checked). The field
that adds context is documented for the event before a call, and the installed client states its
support for it, which is what the rewriting arm rests on. The field's validity is per event — the
same document records one event rejecting it and failing the operation outright — so this is a
reading of a reference and a client, not of a run in this repository.

So the reports divide by audience rather than by severity: a call that was rewritten tells the
**session**, because the session is about to read a result it would otherwise misread; a
configuration that could not be read tells the **person**, because nothing the session does next
depends on it and the remedy is an edit to a file.

What the client does with a *replaced result* was read out of the client, the reference stating
only that the field replaces a result: a tool that is not an external one has its replacement
validated against that tool's own output schema, and a mismatch keeps the
original and adds an error. So a replacement takes the shape the response arrived in; one answering
with text alone would leave every oversized result whole with one more message beside it.
