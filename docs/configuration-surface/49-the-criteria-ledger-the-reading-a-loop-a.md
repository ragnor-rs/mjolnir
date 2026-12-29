## The criteria ledger: the reading a loop, a critic and a merge share

Nothing kept an item's acceptance criteria in a form a later step could read. Whether a criterion
held lived in a reply, a reply lives in a window, and a window is summarised without being asked.
So a loop driving an item to its condition had no state to stop on, and a budget counted in a
session started again at every compaction. Two outside sources shaped the remedy. Anthropic's
write-up of its long-running harness (*Effective harnesses for long-running agents*) keeps
requirements as a JSON list that all start failing and may only be flipped to passing. Proof-or-Stop
(arXiv:2607.14890) accepts "tested" and "done" only with fresh evidence bound to the code state.
The rule is
[`schema.md § 44`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from).

- **The ledger is JSON, and every criterion opens `stated`**, at
  [`schema.md § 44 → What the ledger holds`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#what-the-ledger-holds).
  The harness above chose JSON because models corrupt it less often than Markdown. A ledger that
  opened with its criteria assumed met would hold before anything was run.
- **A state is the evidence's, and evidence is bound to the state of the tree**, at
  [`schema.md § 44 → Evidence`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#evidence-and-the-state-of-the-tree-it-is-bound-to).
  The carrier writes a state only from the exit code of the criterion's own test, run by the
  carrier, so no role reaches `passing` by saying so; a person editing the file by hand is
  outside what a format can hold, and the section says so. Evidence read at a state other than the
  one it was bound to reads `stale`, because a pass over different code is not an answer about
  this code. A replay from a command's
  own cache is left to that command's § 17 invalidation rather than duplicated here.
- **Passing evidence holds at a later commit that changed none of its inputs**, at
  [`schema.md § 44 → Evidence held at a later commit`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#evidence-held-at-a-later-commit-and-what-its-inputs-are).
  Evidence bound to the commit alone would fall with a late fix to a document, and every test and
  the QA critic's pass would be repeated for it. What a run read is observed from file access times:
  a list somebody states cannot be shown complete, and tracing system calls is not possible on every
  platform. A second run over a copy holding only the stated files was turned down, since it costs a
  run and breaks a test that needs the repository. Whatever leaves the inputs in doubt leaves the
  evidence stale.
- **An uncovered criterion stands only with a written reason**, at the same section. Declaring the
  hard criteria untestable is the cheapest way to close an item, and the reason is what lets a
  person dispute that.
- **The iteration count is in the file and the file is never reopened**, at
  [`schema.md § 44 → The iteration count`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#the-iteration-count-kept-outside-every-window).
  A count kept in a session resets at every compaction, and reopening the ledger would reset it by
  another route. A store resolved differently in another window would too, so the ledger is kept
  where no window resolves it differently: the clone's common git directory, which names no
  variable and reads no configured directory, and is exactly as durable as the clone.
- **It is kept outside every work tree, inside the clone, and never committed**, at
  [`schema.md § 44 → Where it is kept`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#where-it-is-kept).
  Teardown removes a tree. A ledger committed into the tree it describes would move the head its
  own evidence is bound to. It was first kept beside the save artifact, under the configured store,
  which this repository and the shipped examples stated under the system temporary directory: a
  reboot between an item's QA pass and its merge emptied it on 2026-12-21, the confirmed `Evidence`
  section no longer matched the render, and the merge ask was withdrawn at an unchanged head. The
  other remedy, reading a missing ledger at an unchanged head as evidence rendered and gone, was
  refused: with nothing left to compare against, any section would pass, typed by hand or rendered
  at another state. The ledger, the bundle, the research, the critic records and every other record
  a merge is held to moved together, since the reboot that took one took them all.
- **A save artifact defaults to the same clone, and a stated store still governs**, at
  [`schema.md § 11 → The store`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe).
  Once the records had moved, the save artifact was the one file a resuming session reads that a
  reboot could still take, and `dir` had no default: the reader refused its absence and setup asked
  for a directory with no durable answer on offer. So an absent `dir` now reads `mjolnir/artifacts`
  under the common git directory, and one resolver answers it for the scripts and the roles alike,
  since each role expanding the written value for itself gave one store two resolutions. A stated
  `dir` is not overridden, because the store is the project's configuration; a run's process
  records keep their temporary fallback, being state a reboot may lose.
- **The carrier holds the shape, the binding and the count, and never whether a test encodes its
  criterion**, at
  [`schema.md § 44 → What the ledger's carrier holds`](../../plugins/mjolnir/config/schema/47-s44-the-criteria-ledger-and-the-evidence.md#what-the-ledgers-carrier-holds-and-what-it-never-decides).
  Whether a test checks what a criterion says is a reading only a critic can take, and whether a
  criterion truly has no test form is the person's to dispute. A script can hold that the state
  came from exit codes, that the evidence still describes the tree, and that the count only grows.
