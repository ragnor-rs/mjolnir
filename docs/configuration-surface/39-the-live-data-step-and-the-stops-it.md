## The live data step, and the stops it carries

The one step inside a deploy that writes irreversibly to a live store has a facet of its own, at
[`schema.md § 35`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under).

What makes the key a target's rather than a project's is that a project's targets differ:

| what a target does with a live store | what that leaves the facet |
|---|---|
| some of a project's targets write to a store and others hold none, and two that write can **detect their pending sets differently** | the block is a target's; a project-level one is wrong for the others |
| the deploy reaches no store | the key is omitted, and that is a deploy exactly as (10) leaves it |
| the store is reached by the application's **own startup** — a framework migrates on boot and the deploy never performs a step | an absence with a cause, rather than a project that has not got round to it |

The sequence is dump → verify → *(rehearse)* → confirm → write. Projects differ on how three of its
stops are made, which makes each of the three a key. The facet performs the sequence at
[`schema.md § 35 → The ordering`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#the-ordering-and-what-the-role-reports).

### The size assertion, and why it is the wrong strictness

A check can assert that the archive exists and is non-trivial in size before continuing. That is the
wrong test: a dump can come back much smaller than the last one while the data is intact, because
row overhead, index and dead-tuple volume are not written to a dump. Two dumps taken at different
times are not comparable by size in either direction; what verifies one is that reading it back
enumerates every table the store holds.

So the facet carries two keys and no size, and the verdict is an exit status —
[`schema.md § 35 → The backup is verified by a
command`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#the-backup-is-verified-by-a-command-and-never-by-the-artifact-it-wrote).
A project that wants the size test states it inside its own verification command.

The dump runs whether or not the release carries anything to apply, with no override, because what a
release writes against a store is not fully known until it has run, and a dump taken afterwards
records the damage rather than the state before it.

### A step that takes no backup

⚠️ **A target's writes can take no backup**, a staging one among them, and a `backup` that is only a
pair of commands is one no such step can state. This is a reading of the surface and is not
established by a run.

⛔ **So the absence is stated, never omitted**: `backup` stays required and may carry a reason in
place of its two commands, on any target, live or not. The absence is not limited to a target that
is not live, because what licenses the absence is the project saying why, where every go on that
write reads it — and the go on such a step has to say there is no backup, so an approval of a write
nothing can recover from is one that said so —
[`schema.md § 35 → A step that takes no backup`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-step-that-takes-no-backup-and-the-go-that-says-so).

### A rehearsal the project may not have

A scripted write can have a sibling that sets a dry flag and changes nothing, run first and its
output reviewed. A write that is a plain statement applied on its own has none; it is printed in
full and confirmed, noting that re-applying it may error.

So the rehearsal is a key, not a step —
[`schema.md § 35 → A rehearsal the project may not have`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-rehearsal-the-project-may-not-have-and-what-reading-it-is-for).
The rehearsal has to report no divergence and a guard which aborts stops the deploy, a verdict that
exists only once it is read.

### The prompt the session would have to answer on the applicant's behalf

A script that writes can open a reader on standard input, ask whether to continue, and exit on
anything but a yes, so the prompt guards exactly the irreversible half. A session running such a
command unattended would have to feed it an answer on behalf of the person whose store is about to
change.

So the go is the procedure's own recorded ask, never the command's prompt, and a configured command
carrying its own answer is refused where it is written —
[`schema.md § 35 → Who performs the apply`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#who-performs-the-apply-and-the-go-that-is-never-the-commands-own-prompt).
A project can rule that the live writes are the operator's, or have the carrier perform them under
an explicit go for that deploy. Both readings are a project's to state, so `apply_by` has two
values.

A confirmation put before the dump comes where neither the verified dump nor the rehearsal's output
exists — its question is *shall this deploy happen*; the facet adds *shall this write happen, given
what the rehearsal said*. The test is
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s
and nothing else: the act is the person's, and the evidence is new.

No `answered_by` key sits beside the step: it would make the one unconditional rail configurable,
under a word the surface uses for who answers a completion check, and anything but *human* there
would turn the ask off.

### The ordering against the image, which is a decision

A write can always come before the build, or the order can be decided per release: where new code
reads a table or a column on its first call, the write has to precede the image, while a write
purely additive to running code belongs after it. Where it is a decision, the confirmation states
the order chosen.

So `order` is a configured default the go names —
[`schema.md § 35 → Where the step falls against the invocation`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#where-the-step-falls-against-the-invocation-which-the-go-names).
The role may not decide it by reading the pending writes: whether new code hard-requires a schema is
knowledge of that project's code, the boundary's middle column.

### Two shapes a single block cannot state

A single block holds one `apply` and one `order` moving the whole step — dump, rehearsal and write —
to one side of the image. Two shapes it cannot state, which is a reading of the block and is not
established by a run:

| the step | what one block does with it |
|---|---|
| the dump has to be taken before the image, and the write made after it | `order` moves the dump with the write, so either the dump lands after the new code has served or the write lands before it |
| several writes against one store, some owed before the image and some after | one `apply` holds one write, so the rest are performed outside the procedure and outside every rail on it |

So the block is a list of steps, each step's phases placed on their own side —
[`schema.md § 35 → Several steps on one target`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#several-steps-on-one-target-and-the-side-each-phase-falls-on).
A placement is admitted only where it never runs *dump → verify → rehearse → go → write* backwards,
refused at the load and again at the write. Each write keeps its own go after its own evidence, and
a stop names every write made and not made. A single block with no `sides` is the simple case.

### An applied write is never edited

Warning about re-applying a write is not enough — a non-idempotent write may error on a second run,
and a message saying to skip it says nothing of an edit. The facet also forbids editing a write that
has already been applied. This is the position [`schema.md §
33`](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
takes for one of its three review classes: a rule stated for its reason, with no project's
experience behind it.

An applied write is no longer an instruction but the record of what the store was made to be, so
editing it leaves every later reader believing a state the store never passed through. The released
set is the project's to print, by the device the ordering axis uses for its own queue, read from
live targets only, since a store the session is the only user of can be rebuilt:
[`schema.md § 35 → A record of the store's
state`](../../plugins/mjolnir/config/schema/38-s35-the-live-data-step-a-deploy-performs-and.md#a-record-of-the-stores-state-is-never-rewritten). A
command that could not be run leaves the change reported unchecked rather than passed, (10)'s
absence-of-signal rule.
