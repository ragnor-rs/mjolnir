## 23. Session bookkeeping — which thirds a project runs

```yaml
session:                                     # required
  parts: [tracker, memory, commit]
```

⚠️ The vocabulary is the list shown above and not an alternation beside the key — the shape
[§ 9](12-s9-day-log.md#9-day-log)'s stream and exclusion lists already have. An alternation marks what a *value*
may be; the value of this key is the whole list, and a reader applying the alternation rule refuses
every project stating more than one member. The reader that answers for a session is the installed
one while the surface is the tree's own ([§ 1](04-s1-roots.md#the-surface-is-resolved-beside-the-configuration)):
on this repository a reader older than the key read an alternation under the wrong rule and every
guard in a work tree went quiet at once. A list's membership written this way is simply unread by
an older reader, which fails safe.

**The role brings the tracker current, refreshes memory, then commits.** ⛔ That order is
procedure: everything after the tracker describes what it now says, so a commit written before the
move is a message about a state the item does not hold yet. `parts` states **which** thirds run and
never their sequence; a project writing it in another order gets the procedure's order anyway.

Which thirds run is configuration and is derivable from no other axis: the measured
commit-third-only project has a tracker, so the presence of one answers nothing here — and neither
does the inventory key *(role, carrier)*. The survey is in
[`docs/configuration-surface.md`](../../../../docs/configuration-surface.md#the-bookkeeping-role-three-copies-that-are-a-third-of-it-and-two-keys-that-came-out-of-it);
no count of copies is written here, since a restated count drifts from the measurement.

- ⛔ An empty list is the configuration of a project that maps no bookkeeping role, and a project
  that maps one ([§ 7](10-s7-carrier.md#7-carrier)'s `carriers`) and states an empty list is refused — the two would
  read identically otherwise. The converse is refused with it: thirds stated where `carriers` maps
  no such role are thirds nothing runs, which reads from the item's side like a role that ran them.
- ⛔ A third named twice is refused, the list being a set.
- ⛔ A third whose mechanism is absent is reported, never quietly dropped. Only one of the three is
  answered by this surface's reader. The tracker third's mechanism is the port's, so an absent write
  capability is reported by the port's own fallback
  ([§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)) and the status writer model is
  [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s; the commit third's is
  [§ 6](09-s6-commit-behaviour.md#what-staging-is-per-and-the-two-rules-that-hold-regardless)'s, and a mapped role whose
  commit third runs with no staging stated for it is refused there. The memory third's store is
  [§ 25](28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)'s, whose carrier decides
  whether this third runs at all from the tree the session is standing in.
- ⛔ The role writes no status whose configured writer is somebody else, and names the writer it
  deferred to ([§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)). Every copy carrying a
  tracker third independently forbids setting certain states and names who does set them; a copy
  that is the commit third alone forbids nothing, having no status to write.
- ⛔ A save persists what happened; it does not decide anything. A role that would choose what to do
  next has left this one.

### When a save is owed, and the boundary it names

A window is compacted long before a session ends, so a compaction boundary is a save point like any
other. [§ 11](14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it) states the
durable half — what the summary dropped is unrecoverable from inside the session, so the artifact is
what crosses it and the transcript is only evidence. A save is owed at a compaction boundary, when
an item lands, at the end of a session with no item in hand, and whenever a person asks.

⛔ **An item in work owes no save for a hand-over, a stop or a session's end**: none where one of its
roles hands to the next, and none while its change is unmerged because a turn or the session is
over. The save its route owes is the landing's. What that gives up: a session that dies mid-item
leaves its claim, its commits and its tree, but no save, unless a person asked for one, the window
threshold prompted one, or a compaction snapshot was written.

The landing's save is the finishing role's, not this role's: once the merge is read back, the item
moved and the tree released, it writes the artifact itself, in this one form, so a session that
stops after the landing still leaves the next one an artifact to resume from. None of this role's
thirds runs for it, since the landing already committed, moved and recorded what they would. It
records the landing and the next step it licenses and chooses no next item. Where the store's
carrier is `none` nothing is written and the reply says so, as [below](#the-artifacts-form-is-the-carriers-not-the-roles)
states for every save.

⛔ One form for every boundary, and the artifact names which boundary it was. A save at a compaction
boundary writes what a save at session end would write; without the boundary named, nothing reading
the artifact can tell a save taken mid-item from one taken after the work was done, and the two
license different next steps.

Two things meet the compaction boundary, and neither is the role. The first is the warning before
it: past a project's `context.window.save_at`, a hook tells the session that the save is owed now
([§ 11](14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills)), so a session
that acts on it takes the save before the harness compacts, and goes on with its work in the same
turn. The second is the event that fires
before a compaction, `PreCompact`, measured firing on 2026-12-20 under Claude Code 2.1.326 for a
manual and an auto compaction
([§ 7](10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under)). It runs a
script, not the role, so what it leaves is a **snapshot**: the save artifact's form, filled from
what a script can read — the item the branch names, the branch with its claim ref as last fetched,
the tree, the last commit and what is uncommitted — with the condition answered and the questions
asked stated as not established rather than blank, and `writer: script` naming who wrote it. Its
stdout reaches the compaction summary, so it also tells the summary the fields a resume needs kept.

⛔ **The snapshot never replaces a richer artifact.** It is written only where the item has no fresh
artifact in the store — one written after the tree's last commit and its newest uncommitted change —
by either writer; it is created under a name of its own and never written over an existing file; and
a resume reads a fresh artifact of the role's over any snapshot, however much later the snapshot is.
An artifact stating no `writer` is the role's. Where no store is carried, nothing is written. A
snapshot never stands for a save the role owes: a reading of whether a save covers the tree passes
over it.

⛔ **The event never blocks a compaction.** Its arm exits 0 on every path: an auto compaction runs
because the window is full, and a session stalled there has no room left to save in (ruled
2026-12-21, #809). The boundary is still one the role takes when it observes it, and the snapshot is
what is left where it did not: a compaction nobody saved before costs the window's reasoning, and
what keeps the item itself is the published claim
([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)).

The session's end is delivered no better, a session that stops for good being a stop like any
other. What is delivered is the stop itself, and where a project states
`context.artifacts.max_age_minutes` two of them are blocked once with the reason that a save is
owed: one after an item this session landed has no landing save, and one that leaves work no item
holds with no artifact written within that age covering it
([§ 11](14-s11-session-context.md#a-stop-that-leaves-work-no-save-covers)).

None of this widens the rule above: a save still persists what happened and decides nothing.

### The artifact's form is the carrier's, not the role's

⛔ The fields a save artifact carries are derived by the carrier the role calls, and are written
into no role's own text — [§ 10](13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on)'s rule for a branch name,
for the same reason: a form copied into a role's text can disagree with the one thing that holds a
written artifact to it. The role supplies the content; what comes back names what is missing.

The form is for a resume that reads the artifact and nothing else, and that is the test a field is
admitted by. The fields themselves are not listed here, by the rule above. Every field the form
states is required and the boundary is drawn from a closed set, both the carrier's statements: a
field a project could omit is one a resume cannot rely on, and a boundary a reader cannot place is a
save it cannot tell mid-item from finished.

The boundaries' own names are the form's too, and the surface states only the occasions.
[The subsection above](#when-a-save-is-owed-and-the-boundary-it-names) states *when* a save is owed;
what each occasion is called in the field is the carrier's. ⚠️ Nothing holds the two to each other —
an occasion added there and the form's set fall out of step with no check reporting it.

This says what an artifact carries; [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) says where
it lives and whether it is committed. Where that store's carrier is `none` there is nowhere to write
one, and the role reports that rather than inventing a path. The artifact is the one § 11 names, not
a second store beside it — a role's working papers and the record a gate has to read are two other
things, which [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) and
[§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) rule; a save written to the wrong one is either
lost with the tree or unreadable by the thing that needs it.
