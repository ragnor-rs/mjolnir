## The bookkeeping role's derivations, and the round trip that is the resumability arm

`plugins/mjolnir/scripts/_save_suite.py --self-test` runs in the `Save artifact` workflow, with no
credential and no network. The rules are
[schema § 23](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)
and its two subsections, together with
[schema § 25](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)
for the store one of those thirds writes.

What it holds, each being a derivation rather than a verdict about a project:

- **Which thirds run, in the procedure's order.** The vocabulary is read out of the surface through
  the shared reader and the order is this module's, so the two are held to each other: a third the
  surface states and this module places nowhere is reported as **unplaced** rather than run in an
  order nothing decided, and the suite asserts both directions of that agreement. The ordering is
  asserted on a list written **backwards**, because an assertion written in the order it expects
  asserts the expectation and not the code.
- **The form of a save artifact, and a written one read back against it.** That every field is
  required and that the boundary is drawn from a closed set are the **carrier's** statements, as
  [schema § 23 → The artifact's form](../../plugins/mjolnir/config/schema/26-s23-session-bookkeeping--which-thirds-a.md#the-artifacts-form-is-the-carriers-not-the-roles)
  rules. The same answer serves the role that wrote the artifact and the pass that reads one back,
  so there is one subcommand and not two. The one optional field, `writer`, is drawn from a closed
  set too, and its absence reads as the role's, the reading that fails safe.
- **Which artifact an item has, whether it is fresh, and which one a resume reads.** Read off each
  artifact's own `item` field, since a store's file names are free; fresh means written after the
  tree's last commit and its newest uncommitted change; and a fresh artifact of the role's is chosen
  over any snapshot, however much later. The suite plants the case that would break it — a role's
  artifact, then a later snapshot — in a real repository, and shows a chooser preferring the newest
  reddens it.

- **Where the memory store is, and whether a working directory may write it.** Both are
  [schema § 25](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#25-the-memory-store-and-the-tree-a-save-may-refresh-it-from)'s,
  and the decision is three-valued: write, refuse, and *could not be established*. The suite builds
  a real checkout with a real linked worktree beside it and asserts each value against the directory
  that produces it, because a fixture of two directories would assert this module's own arithmetic
  over a shape the hazard never arrives in.
- **The memory entry's form, and its admission at write time.** The fields and the provenance set
  are the **carrier's**, by the same rule the artifact's form is, and the admission runs before
  anything is written. One function holds both forms, and the suite asserts the two are not
  interchangeable in both directions, an artifact failing the entry form and an entry failing the
  artifact's.
- **One entry read out of a store whose admission never ran, and the standing it is reported
  under.** Both are
  [schema § 25](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#what-a-reader-does-with-a-store-whose-admission-never-ran)'s.
  The suite asserts the lenient reading over the shape the measured store actually holds and asserts
  the strict one beside it: an entry in the form with a field missing is still refused, and the same
  store-shaped entry a reading accepts is still refused at the point of **writing**, so the lenient
  reader is not a second way in.

**The fields are keys and the prose beside them is the project's own.** A form demanding English
headings would ship one project's vocabulary to every project, which
[schema § 8](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)
refuses. So this check reads whether a field is answered and never what the answer says.

**The round trip is the decidable end of one acceptance bullet.** The suite writes a complete
artifact, reads it back and asserts **every field by name** is recovered — a count would pass a
form that recovered the same number of fields under different names. Whether the prose a role wrote
into those fields is enough for a later pass to continue is the *quoting* kind of judgement, and it
is read rather than enforced.

### The memory store, the write decision, and the two arms on the index

One of these two arms does not reach the mechanism. Twelve processes each appending one line to
the index keep all twelve lines **with the lock removed** — a short append is atomic without one —
so the arm asserting the outcome
[schema § 25](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-index-is-the-one-file-two-sessions-contend-on)
states passes over a mechanism that is not there. The second arm holds the mechanism directly: with
one process holding the lock, a writer calling the carrier's own append must wait. With the `flock`
call taken out, that is the single assertion in the suite that reddens. Neither stands in for the
other: the first is what the rule is for, the second is what the rule is.

**What the write decision's own arms reach.** That the carrier reads a linked worktree as a tree and
a checkout as a checkout is asserted over directories git actually made, and every way the decision
comes back **unanswered** is asserted with it: a directory git cannot place, a pinned carrier with
no store to resolve, and a carrier stating neither of the two words. All three err the same way,
because the permissive reading of any of them writes a tree's own store. A project that states it
keeps no memory is apart from all three — nothing to answer about rather than a question that
failed — and the status it exits with is asserted over a shipped example written into a temporary
skills root. No arm reaches whether the store a project **pinned** is the store its harness writes:
§ 25's own table names that as the thing a pinned carrier owes, held by nobody.

**The admission reaches the entry's shape, not its truth.** That a fact states its provenance and
its premise is decidable and is asserted field by field; whether the premise still holds is read
against the tree by whoever reads the fact, the *quoting* kind of judgement.

**The reading's own arms reach which of three standings was reported, not whether the reader was
right.** The premise is read against the tree by a person or a role, so the suite asserts the
mapping from the reader's answer to the standing, the refusal of *current* over an entry that states
no premise, and that a fact an unstated provenance leaves unplaced reads as **repeated** — never as
measured. That last arm holds the failing-safe value inside the form's own provenance set, which
catches a constant mistyped into a word no reader can place, and also compares that value against
the literal `measured`, a string written in the suite.

### What this check deliberately does not hold

- **Whether a save happened at all.** The event before a compaction fires — measured on 2026-12-20
  under Claude Code 2.1.326 for a manual and an auto compaction, recorded beside
  [schema § 7's table](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-can-establish-about-the-role-it-is-running-under)
  — and the arm it runs leaves a snapshot where no fresh artifact exists. That is a script's act,
  held by [its own suite](49-the-compaction-snapshot-and-the-arm-that.md#the-compaction-snapshot-and-the-arm-that-never-blocks); whether the *role* saved before a compaction is still no act for a
  gate to read. The boundary field says which boundary a save that *was* written was taken at.
- **Whether a third that ran did its work.** That the tracker is current, that memory was
  refreshed, that the commit carries what it should: each is the port's, the store's or § 6's. What
  this reports is which thirds the project runs and which of their mechanisms are absent.
- **Whether a recalled fact is still true.** The entry states its premise and the admission holds
  that it does; the premise itself is read against the tree by the restoring role
  ([schema § 24](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)),
  and no suite can take that reading for a store on somebody's machine. The standing is the answer
  handed over, never one taken here: what the suite holds is that *current* and **stale** are told
  apart and that a premise nothing checked cannot arrive as either.
- **Whether a store's entries are in the shape the store's own tooling writes.** The lenient reading
  is held over the shape this repository measured, and whether another project's harness writes that
  shape is a fact about a machine outside the run — the same thing
  [schema § 25](../../plugins/mjolnir/config/schema/28-s25-the-memory-store-and-the-tree-a-save-may.md#the-carriers-and-what-each-of-them-closes)'s table
  names as what a pinned carrier owes and nobody holds.
- **Whether the artifact is where § 11 says.** The store's path and whether it is committed are the
  configuration reader's, refused there; this reads a file it is handed by path.
- **Whether the boundary names match the occasions the surface states.** The five names are the
  form's, by § 23's rule that the form is the carrier's, and the surface states the occasions a save
  is owed at in prose. Nothing compares the two, so an occasion added to the surface and the form's
  set can fall out of step with no run reporting it.
- **A status this role may not write.** The writer model is a configured fact
  ([schema § 4.2](../../plugins/mjolnir/config/schema/07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer))
  and the reader reports it; whether a role respected it is a property of a tracker write that
  already happened, which no local suite can see.
- **Whatever is not committed**, and **issues and pull requests**.
