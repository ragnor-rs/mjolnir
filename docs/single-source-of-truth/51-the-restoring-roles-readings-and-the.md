## The restoring role's readings, and the negative no sibling suite asserts

`plugins/mjolnir/scripts/load.py --self-test` runs in the `Session restore` workflow, with no
credential and no network. The rules are
[schema § 24](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)
and its two subsections.

What it holds:

- **The readings, in the procedure's order, each with its verdict.** The three verdicts § 24 states
  are asserted one by one, each on a reading that really has that state here, including the
  agreement between the reading this module calls storeless and the absence the configuration reader
  reports for the third that writes that store. The item reading's availability is the **port's**
  answer, asserted through a stand-in that says yes and one that says no, so this module cannot
  become a second answer to it.
- **Where the work is, against real repositories.** A bare repository, a clone, a second clone that
  moves the published ref, and a fetch in between: that is what makes the behind-the-remote arm an
  assertion, and it is the reading that cannot be taken from the tree alone. The unpushed arm is
  asserted before a push, after one, and after a commit that follows it. Four readings are reported
  as unread rather than as a position of zero, each asserted: a repository with no commit yet, a
  repository with no remote at all, a detached head, and a base ref the tree does not have.
- **What the last pass was doing, against real transcripts.** The compaction metadata read off a
  boundary record, the summary record **not** read as the last instruction, the harness's own
  plumbing not read as one either, a transcript ending on an instruction *after* a reply reported as
  a stop mid-turn, a last line cut mid-character skipped rather than fatal, the cap naming what it
  did not read, and the sidecars counted rather than read. The exclusion has three arms: the calling
  session's transcript excluded by its path and by its bare name alike, a value matching no file in
  the store reported as having matched nothing, and the warning that the first entry may be the
  caller's own **not** silenced by a value that excluded nothing. The field carries what was
  dropped, not the argument, so one mistake cannot switch off both the failure and its alarm; each
  arm reddens alone when its one line is taken out.
- **Whether a file that is gone replays, and from what.** Six shapes: first written whole, written
  whole *before* a compaction boundary, only ever edited, never written at all, a whole write of
  **another** path, and a path that does not resolve — plus the backup record that names the second
  place to look. The fifth is the discriminator: without it, deleting the path comparison leaves
  every other assertion green.
- **The window's own reading, in both directions.** A payload stating one is reported with every
  figure in it; a payload stating none is reported as *handed no reading* rather than as an empty
  window; a session that merely opened is said nothing to; and a project that configures nothing, or
  maps no restoring role, is said nothing to either.
- **That every reading writes nothing** — the one property here that cannot be read off an output,
  by [schema §
  24](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#24-session-restore--the-readings-a-pass-is-resumed-from)'s
  read-only half. Every subcommand runs against a fixture where a naive implementation would have
  written: a store that is not there, a transcript that is not there, a working file that is
  missing. The fixture is digested before and after, and held to carrying the same entries — files,
  directories, symlinks and whatever else is there — with **one exemption named**: git's own index,
  which a read of a working tree may refresh and which is git's cache rather than this module's
  output. Directories and symlinks are both in the snapshot, since a narrower one passes a module
  creating the store it could not find, or planting a link. The exemption passes vacuously in the
  suite's fixture.
- **What a person needs to choose the work, against real repositories.** A bare repository and a
  clone carrying four claims: one landed by a squash, one with an open change and nobody in it, one
  in a sibling work tree another session occupies, and one published with no work, no tree and no
  change. The session stands on the default branch, where the position reading names no item, and
  is told all four with each one's holder. A claim whose status could not be asked stays in the
  list as unread, a listing of open changes that failed is named beside what the other listings
  found, and a branch naming no item is not listed. A claim's reading is taken in a process of its
  own and held against the claim carrier's direct answer; one that does not come back in time is
  stopped and unread, the claims left once their shared budget is spent are unread, a session
  standing in its own item's work tree holds that item where its claim could not be read, a
  session in a work tree nested under the main one holds its own item only, a merged item a
  session still stands in is that session's, a claim named by a tracker's key is
  listed, and a work tree on no branch is said. The next item is the first candidate of the
  current milestone nothing in flight names, a later milestone's never named and one the order
  leaves out offering nothing: a held candidate and a merged one are each passed over and named, and
  an ordering that could not be read is unread. `brief` itself is run over the same clone through
  a stand-in configuration, from the main copy and from an item's work tree, with and without a
  recorded plan, and once with the changes, a title, the iteration and the ordering each unread,
  where every reason is held to reach `unread` and none to reach a line. The remote's refs and
  the clone's status are compared across the claim readings
  and those runs, so reading what is in flight and naming an item are shown to publish nothing
  and to change no file. The iteration is asserted through a stand-in port in each of its arms:
  no grouping planned, a value the tracker marks current with its date, several marked at once, a
  call that did not go through, a listing of open values shown without being called current, a
  listing the tracker cut, and a tracker that lists none. Which value is the iteration is asserted
  with four open values of which only the last holds closed items, with a value named, with none
  holding any, with every one asked for under a stated and under a marked value, with sixty listed
  against the bound, and with two groupings of which one went unread. Where the ordering record
  states an order between a grouping's values, it is asserted over fixtures where the
  closed-items reading would show another value: undated milestones whose later one holds a
  landed item, a sequence value closed or not held, an open value the sequence leaves out, dated
  values whose order wins over the sequence, a listing the tracker cut, a sequence value spelt
  in another case, `order: tracker` over an undated value and over a cut listing, an open
  listing that did not answer with a closed value in the sequence, every value asked for, and no
  grouping planned at all; and through `brief`, read key by key, with the record and report
  lines for the first value and for every value asked for. Where an item stands is
  asserted for one closed on the host and short of the last status, one closed without its work,
  an open one nothing places, one past the statuses a start accepts, one held back by a label
  check, one blocked, one whose blockers went unread and one past the bound on how many are asked;
  a blocker closed without its work and one held in another repository are asserted apart. The
  next item is asserted with a held-back, an already-started and a blocked candidate each passed
  over, one whose standing went unread, and the bound on candidates read. One run of `brief` holds
  that what was checked, a value not shown, how the shown one was chosen and a candidate passed
  over reach `record` and no line.
- **That the opening is written for a reader outside the procedure.** Every line the carrier writes
  for the two fixtures above is searched for the procedure's own words, with what sits between
  backticks or quotes left out as the tracker's and git's data. So is every line it writes where a
  claim, the open changes, the iteration, the plan and the ordering each went unread for a reason
  that itself uses those words, which is what holds a reason worded elsewhere out of the lines. A
  planted line using two of the words is caught, and a title quoting one is not. The opening for
  a repository with nothing in flight is held to eight lines.
- **The record, which is all that is written.** A record missing a reading's section is refused
  with each missing one named, and so is the carrier's own form handed straight back, a section
  with no verdict being no reading. A whole record is written under the repository's git
  directory, a second session on the same branch writes its own and replaces nobody's, a
  record is not removed because newer ones were written and is removed once it is older than the
  kept days, and the clone's status is the same before and after. With a session named, the
  opening's whole answer is kept beside that session's record and compared key by key with what
  `brief` returned; the short form printed is held to leave out four keys and no line, no unread
  reading and no holder; a holder a role acts on is printed with its sentence; and a detail that
  could not be written is printed whole, saying so.
- **That two runs of the same invocation agree**, asserted on the serialised answer of each
  **reading** rather than on a field of it, which forbids a clock reading or a run's own identifier
  from reaching a report. The hook arm is not among them: it is in the writes-nothing sweep and in
  no determinism check.
- **That the carrier still calls this module on the event the window reading arrives on**, with the
  `resume` subcommand rather than the script's name alone — and **the hook's own path through the
  command line**, the payload on standard input, including the unreadable payload that must be
  silence rather than a refusal.
- **Each documented exit status on the path that produces it**, including the one split that is the
  whole reason there are four: a store that is **there and empty** against a store whose location
  could not be derived at all.

### What this check deliberately does not hold

- **Whether a load happened at all**, and **whether what the report says is worth acting on**.
  Nothing fires when a person comes back to work, so there is no act for a gate to read; and whether
  a sweep's prose gave somebody an accurate picture is the *quoting* kind of judgement.
- **Whether the readings are the right set.** The order and the membership are this module's, and §
  24 holds them to nothing else, so a reading nobody has thought of is a hole no run here reports —
  the cost of the surface not carrying the list, which
  [`docs/configuration-surface.md`](../configuration-surface/01-gating-is-a-role-of-its-own.md#the-role-that-restores-a-session)
  states.
- **The opening's calls to the host and the tracker.** The listing of open changes, an item's
  title and the port's own grouping operations are each handed to the suite as a stand-in, so the
  host's client, its answer's shape and a live tracker's grouping are unheld here. So is the
  `brief` subcommand's own path through the command line, which loads a real configuration and
  reaches the host. What the claim reading fetches is the claim carrier's and is asserted in
  neither suite as a write. So is whether
  another session occupies a work tree, which is the claim carrier's reading and is held, as far as
  it is, by that carrier's suite. And whether a role says the opening's lines as they came back is
  a property of a reply, which no run reads.
- **The store the harness keeps its records in.** The derivation is the harness's own convention
  rather than a published contract, and the suite asserts it against the rule it implements rather
  than against the harness: a convention that changes is reported by the sweep as a store it could
  not find, which is the direction that fails safe.
- **Whether a replayable file would replay.** What is asserted is that the calls are found and
  classified; actually applying them is a write, which this role does not do and no suite here
  performs on its behalf.
- **Whether the environment is standing.** [Schema § What the procedure models](../../plugins/mjolnir/config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)
  keeps that off the surface, so there is no command for a suite to run and the reading is the
  project's own script's — what is asserted is that its absence is reported as a reading not taken,
  and that a project pointing at one is handed the pointer's own value.
- **Which harness-written records are plumbing.** The list of markers is matched on the harness's
  own markup because no field marks those records, so a marker the harness renames is a plumbing
  record read as an instruction again, and no run here would report it.
- **That the base derivation stays local.** The one derivation of which branch the base is may ask
  the remote where a clone recorded no default, which writes nothing and is a network read: every
  assertion here names the base explicitly, so what the suite covers is the readings taken from that
  name and not the derivation that would have found it.
- **Whatever is not committed**, and **issues and pull requests**.
