## 35. The live data step a deploy performs, and the rails it is performed under

```yaml
deploy:
  - name: "<the environment this project serves from>"
    not_live: false
    invoke: command
    command: "<the whole command>"
    advances: deployed
    batch: "<a command answering which of the items handed to it this deploy carries>"
    live_data_step:                  # omitted where this target writes no live data
      backup:
        run: "<the command that dumps the live store>"
        verify: "<the command that reads the dump back>"
      preview:
        run: "<a read-only command printing the writes this deploy would make>"
      rehearse: "<the apply command's own dry variant>"
      apply: "<the command that writes to the live store>"
      apply_by: person
      order: before_invoke
      record: "<a command printing one path per line>"
```

The vocabulary the block draws on, stated under the key it belongs to — the device
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards),
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) and
[§ 34](37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes) already use, because a
member of a list sits at no path a marker can reach:

```yaml
deploy:
    live_data_step:
      name:     "<this step's own name, stated on each step of a list and on no single block>"
      backup:
        run:    "<the command that dumps the live store, stated whole>"
        verify: "<the command that reads the dump back; its exit status is the verdict>"
        absent_reason: "<why this step takes no backup, stated in place of run and verify>"
      preview:
        run:    "<a read-only command printing the writes this deploy would make, where the project has one>"
        at:     "<the file that command writes its preview to, where it prints none>"
        nothing_pending_exit: "<the exit status, 3 to 125, the preview exits with when nothing is pending>"
        nothing_pending_run:  "<a command whose exit zero says nothing is pending, stated in place of the status>"
      rehearse: "<the apply command's dry variant, where the project has one>"
      apply:    "<the command that writes irreversibly to the live store>"
      apply_by: procedure | person
      order:    before_invoke | after_invoke
      sides:
        backup:   before_invoke | after_invoke
        preview:  before_invoke | after_invoke
        rehearse: before_invoke | after_invoke
        apply:    before_invoke | after_invoke
      record:   "<a command printing the paths already applied to this store, one per line>"
```

[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) states what reaching a target invokes;
this section states what holds while the one part of it that cannot be undone is performed. § 33's
go is asked before anything is invoked, about a *deploy*, and the evidence the write below is
decided on — a verified dump, and a rehearsal's output — does not exist yet when it is put.

It states no store, no connection, no credential, no schema and no detection of what is pending.
Each is [the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column
read against this step: both surveyed copies work out *which* writes a given deploy owes from their
own history — one from the covered items' commits, the other from the last release tag — and neither
derivation is a fact any other project shares
([the measurement](../../../../docs/configuration-surface.md#the-live-data-step-two-copies-and-the-four-stops-they-already-carry)).
So `apply` is one command stated whole, and whether it has anything to do on a given run is the
command's own answer.

The block is a target's and not a project's. On the carrier covering four targets, two have a live
store and two have none at all, and the two that do detect their pending sets differently.

The key is omitted where a target writes no live data, which is the ordinary case. Two of the seven
surveyed deploying carriers perform such a write and the rest do not — two of those reaching their
store through the application's own startup, where a deploy performs no step at all. A target
stating no block is a deploy exactly as § 33 leaves it, and the role says the step was not
configured rather than that it found nothing to do.

⛔ **The block is refused in both directions, by § 33's rule for its own per-shape keys.** A key this
section does not declare, written inside the block, is refused; and `backup`, `apply`, `apply_by`,
`order` and `record` are each required of a block that is stated at all — `backup` even where the
step takes none, which it then says ([below](#a-step-that-takes-no-backup-and-the-go-that-says-so)).
Four of them because a step without one is a step whose ordering nothing can perform, and `record`
for [§ 2](05-s2-code-host.md#2-code-host)'s reason: a project that never looked at what its store already holds and a
project that decided nothing is released read identically otherwise. `preview` and `rehearse` are
the two commands a block may omit, as the subsections below state; `sides` may be omitted too,
being a placement, and `name` is the list's and not the step's — both are stated under
[the subsection on several steps](#several-steps-on-one-target-and-the-side-each-phase-falls-on).

### The backup is verified by a command, and never by the artifact it wrote

`backup.run` and `backup.verify` are two keys because a dump that failed still leaves a file. The
dump is taken before anything reaches the store, and what says it is a backup is a second command
reading it back, whose exit status is the whole of the verdict: this section reads no output and
compares nothing.

⛔ **The artifact's size is not an oracle and this surface offers no key for one.** One copy asserts
the archive is non-trivial in size, and the other refuses that test by name after a dump came back
at a quarter of the previous release's bytes, the shrink was read aloud as data loss, and
the store's own catalogue turned out to be intact — the difference being overhead the dump does not
write. A project that wants the test states it inside its own `verify` command, where it is that
project's claim rather than this surface's.

⛔ **The backup runs whether or not this deploy has anything to apply.** What a release turns out to
write against a store is not fully known until it has run, and a dump taken afterwards records the
damage rather than the state before it. ⛔ **A failed or unverified dump stops the deploy** — not the
step, the deploy — and nothing below it runs.

### A step that takes no backup, and the go that says so

⛔ **`backup` is required, and what it may carry instead of a dump is a stated absence**:
`absent_reason` alone, in place of `run` and `verify`, saying why this step takes none — a staging
store rebuilt from fixtures is the measured case. The absence is allowed on any target, live or
not: the reason is what licenses it, and every go on that step reads it.

| what `backup` carries | what the loader does |
|---|---|
| `run` and `verify`, each a command | the backup above |
| `absent_reason` alone, a sentence | loads: the step takes no backup, for that reason |
| `absent_reason` beside `run` or `verify` | refused — a step either dumps the store or says why it does not |
| `absent_reason` written blank, or nothing at all | refused — an absence with no reason is an unstated backup |
| `backup` omitted | refused — an omitted key and a decision not to dump would read identically |

⛔ **The go says there is no backup, with the reason.** The plan a person reads before the go states
that the step takes no backup and quotes `absent_reason`, and a go given on such a step names *no
backup* beside what every go names, so an approval of a write nothing can recover from is one that
said so; a go that does not is refused like any other go naming too little. A stop after the write
reports that no dump was taken, with the reason, where it would otherwise name the dump a recovery
reads.

The sequence loses its first two rows and keeps its order. The step's reading starts at the preview
or the rehearsal, whichever stated one comes first; where neither is stated, nothing is prepared and
the go is asked on the plan alone — a reading still recorded, so the write is entered no
differently. A `sides.backup` on a step that takes no backup is refused with the phase named, being
a placement of nothing.

### A rehearsal the project may not have, and what reading it is for

`rehearse` is optional, and an omitted one is reported as no rehearsal rather than as a clean one.
One of the two copies has one for every write it performs and the other has none at all: the one
with none shows the writes it is about to make and confirms them instead, which is `preview`'s,
below.

⛔ **The rehearsal is run against the same store the apply will reach, and its output is read.** What
the output carries is whether the write is still correct for *this* store, which nothing else on
this route asks. A rehearsal that reports divergence, or that exits non-zero, stops the step — and a
rehearsal whose output could not be read is reported unread rather than clean, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish).

What counts as divergence is the rehearsal's own, and this surface states no pattern for it: the
exit status is the verdict, exactly as `backup.verify`'s is, and a project whose dry variant reports
divergence on standard output while exiting zero states that comparison inside the command.

### A preview of the pending writes, which is never a rehearsal

⛔ **`preview.run` is a read-only command printing the writes this deploy would make, and its output
is in the go.** ⚠️ **It is a key of its own because a rehearsal is optional**: a target stating none
had nothing showing what was pending, and the measured workaround was a `rehearse` that only
printed it — a command stated under the key whose output is read as *the write is still correct
for this store*, which a listing does not establish.

| what the step states | what the go shows |
|---|---|
| `preview.run` alone | the command's output, **whole** |
| `preview.run` and `preview.at` | the path `at` names, which the command writes its preview to — resolved against the code root where it is relative, cleared before the command runs so an earlier run's listing is never read as this one's, and read back before the go is asked |
| no `preview` | nothing about the pending writes, and ⛔ **the go says no preview is stated** rather than that nothing is pending |

⛔ **A failed preview stops the step**, by the rule every phase before the write is held to: a
non-zero exit, a command that could not be run, an output that is empty, and an `at` that names no
file or an empty one. ⚠️ **Empty is a failure and not a clean answer**, for the reason a silent
rehearsal is one ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)): a preview with nothing
pending says so, and a go given on nothing is given on nothing.

⛔ **A preview is never reported as a rehearsal.** It runs nothing against the store, so it says
nothing about whether the write is still correct there — and a target stating a preview and no
`rehearse` is reported as **no rehearsal**, with the preview beside it, exactly as one stating
neither. ⚠️ **What it reads is the project's**, as the derivation of what is pending is
([above](#35-the-live-data-step-a-deploy-performs-and-the-rails-it-is-performed-under)): this
surface states no format for the output and reads no word of it.

⚠️ **It is a phase of the sequence like the others**, so `sides.preview` places it and the rule
below holds it: it runs after the verified dump and before the rehearsal, and a write is not
reached while a stated preview is not on record.

### A preview that establishes nothing is pending, and the go that is then not asked

⛔ **The go authorizes a write, so a preview that has established there is none leaves nothing for
it to authorize.** Asking anyway spends the one interruption
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) allows on a question whose
two answers leave the store the same, and teaches the person to approve live writes without reading
them. ⚠️ **Whether nothing is pending is stated, never read out of the preview's words**, for the
reason above: this surface reads no word of the output.

| what the preview states | what answers *nothing pending* |
|---|---|
| `nothing_pending_exit` | the preview's own exit status equal to it. ⛔ It is 3 to 125: never 0, which is the preview listing writes, and never a status a failure also produces — 1 and 2 from a program that failed or a command misused, 126 and above from a shell that could not run the command or a signal. Any other non-zero exit is a failed preview, as above |
| `nothing_pending_run` | that command, run after a preview that succeeded, exiting zero. Any other exit, or a command that could not be run, reads as **writes pending** |
| neither | nothing: the go is asked whatever the preview printed, exactly as above |

A step states one of the two or neither, and stating both is refused at the load. Where the answer
is *nothing pending*, the reading is kept with the rest of the preparation, and the write is entered
with **no go**: nothing is run against the store, and the step is recorded as `written: no-op`. The
deploy's reply names the step and says no go was asked because nothing was pending, and a later
pass reads the record the same way.

- ⛔ **A preview that failed is never read as nothing pending.** A non-zero exit other than the
  stated one, a command that could not be run, an empty output and an `at` naming no file still
  stop the step. The output must say something when the status says nothing is pending, because the
  record carries what the preview said.
- ⛔ **A step whose preview listed writes, or stated neither key, is asked for its go exactly as
  before.** A write entered without one is refused, naming the go it lacks.
- ⚠️ **The rest of the sequence still runs.** The dump is taken, and a stated rehearsal still has
  to come back clean, because what a deploy turns out to write is not fully known until it has run.
  What is skipped is the go and the write, nothing before them.

### Who performs the apply, and the go that is never the command's own prompt

| `apply_by` | what the role does |
|---|---|
| `procedure` | runs `apply`, and only after the go below is recorded |
| `person` | runs nothing: hands `apply` over verbatim and ⛔ **reports no apply made** |

`person` is a project's ruling about who may perform the act, and is
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by)'s `by_hand` one level down. One surveyed project
carries exactly that as a standing rule — its live writes are the operator's to perform — and then
carves an exception for a deploy it has authorised.

⛔ **The go is asked after the rehearsal has been read and before the apply, and it is not
configuration.** [§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) admits an
ask where the act is the person's, and this one is: the write cannot be taken back, and the dump and
the rehearsal are what it is decided on. No key turns it off, for the reason
[§ 6](09-s6-commit-behaviour.md#authorship-is-procedure-not-configuration) gives for authorship — a project that could
configure the go away is a project whose live store is written unasked. It is a second ask inside
one deploy: § 33's is about reaching the target at all, this one is about a write whose evidence did
not exist when that one was put. ⚠️ A preview stating nothing pending does not turn the go off:
there is then no write for it to be about, and none is made
([above](#a-preview-that-establishes-nothing-is-pending-and-the-go-that-is-then-not-asked)).

⛔ **What the go names is values, never a phrase.** It names the target by its name and the
rehearsal's verdict in one of a small accepted set of words — *clean*, *passed*, *ok*, *no
divergence* — or *no rehearsal* where the step states none; beside those, the step's name on a
listed target, *no backup* where the step takes none, the side taken where the side is a choice,
and the grouping value where a command places one. Each is matched as a whole word, ignoring case,
so a target `prod` is not named by *production*. A go carrying the words *the target* and *the
rehearsal's verdict* names none of them, and is refused like any other that is short. The verdict
is a word from a set rather than one read from the rehearsal's output because the verdict is the
exit status, below: a rehearsal that reached the go exited zero.

**The go is put as an option set, and the option picked is the person's answer.** The approving
option's label states those values; picking it is approving what it states, as much as a sentence
they typed would be, and the label is handed over exactly as shown. A free-text answer is read as
written. What is never done is composing the answer *after* it was given — filling in what the
person's words left out — which turns a short go into one the person did not give.

⛔ **A prompt the command puts is not the go, and a command carrying its own answer is refused at the
load.** On the copy whose writes block on a prompt of their own, a session running such a command
unattended has to feed it, and the answer it feeds is one it gave on the applicant's behalf. So a
stated `apply` or `rehearse` that feeds itself an answer is refused with the key named and the
construct named with it. What satisfies such a prompt is the procedure's own recorded go, and the
role reports that it answered a prompt rather than that it obtained an approval.

What that refusal matches is narrow: a here-string, and a pipe whose left-hand side is a command
that only prints. ⚠️ **A file redirected into the command is its payload and not an answer** — the
surveyed copy whose writes take their statements on standard input does exactly that. A flag that
suppresses a prompt is not matched either, since one project's *assume yes* is another's ordinary
argument: what this surface decides mechanically is that an answer was *generated*.

No `answered_by` beside the step names who answers the go. It would be the ask made configurable
under a key that [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
uses for who answers a *completion* check, and a project writing anything but `human` there would
have turned off this section's rail.

### Where the step falls against the invocation, which the go names

`order` is required and states which side of § 33's invocation the step runs on — the whole of it,
unless `sides` places a phase of it elsewhere
([below](#several-steps-on-one-target-and-the-side-each-phase-falls-on)). It, and any phase's side,
is either one of the two sides or a choice the run makes
([below](#a-side-chosen-for-one-run-and-the-go-that-names-it)).

| `order` | when the step runs |
|---|---|
| `before_invoke` | every phase `sides` does not place elsewhere, ending at the apply, then § 33's invocation |
| `after_invoke` | § 33's invocation, then every phase `sides` does not place elsewhere |

⛔ **It is a configured default and the go names it, so a person may overrule it for this deploy.**
One copy holds the order constant and always writes before the image, and the other states that the
order is a decision — having met a store several writes behind a release whose new code reads
every one of them on its first call. Which of the two a given deploy wants is a fact about what is
pending, and that detection is the project's — so the configured value is what the role proposes and
the go is where it is settled.

The role does not read the pending writes to decide this: judging whether new code hard-requires a
schema is knowledge of that project's code, which is
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column. The
role states the order it is taking, and says that it took the configured one rather than a judgement
of its own.

### A side chosen for one run, and the go that names it

A project whose releases want the write on either side states the side as a choice rather than as
two targets differing only in `order`, which would duplicate every other key and let the batch be
advanced under either name. The surveyed copy that decides it per release writes **before** the
image whenever the new code hard-requires the schema, and **after** it only for writes purely
additive to code already running — or where the running code still reads what the write drops.

⛔ **The choice is § 33's, and this section adds no second vocabulary for it.** The target declares
it under [`choices`](36-s33-the-deploy-targets-and-what-reaching-one.md#a-choice-made-for-one-run-and-how-its-value-reaches-the-target) — its allowed
values, the default a run choosing nothing takes, and a warning per value — and the step places it
as the **whole** value of `order`, or of one phase's side, with § 33's own placement — here with
the dump held before the invocation and the rest of the step on the side the run takes:

```yaml
deploy:
  - name: production
    choices:
      - name: side
        values: [before_invoke, after_invoke]
        default: before_invoke
    live_data_step:
      backup:
        run: "<the command that dumps the live store>"
        verify: "<the command that reads the dump back>"
      apply: "<the command that writes to the live store>"
      apply_by: procedure
      order: "{choose:side}"
      sides:
        backup: before_invoke
      record: "<a command printing one path per line>"
```

A `warnings` entry for `after_invoke` — that the new code serves before the write lands — is the
one most projects stating this want, and it is § 33's key, written there as for any other value.

| what a side states | what the loader does |
|---|---|
| one of the two sides | loads: the side is fixed, read exactly as the sections above describe |
| `{choose:<name>}` alone, naming a choice whose every value is a side and which states no `joined_by` | loads: the side is the run's |
| a placement naming a choice the target does not declare | refused, naming the choices it does declare |
| a placement naming a choice with a value that is not a side, or a `joined_by` | refused — a phase falls on one side |
| a placement beside a fixed side, or beside any other text | refused with both named — a side is fixed or chosen, never both |

⛔ **The placement rule holds under every value the choice allows**, not under the default alone: a
step whose write would fall ahead of its own dump or rehearsal under one allowed value is refused at
the load with that value named, since a run may take it. So a dump fixed `before_invoke` beside a
chosen `order` is the shape that moves the write and never the backup ahead of it.

**The run's value is resolved by § 33's reader**, before the go and with § 33's refusals, from
exactly the selection the deploy was handed. The sequence the step performs follows the side it
resolves to, and the backup still opens it whichever side that is. A choice a step's side places is
the step's: on a `dispatch` or `by_hand` target it is sent and named as no input, and on a `command`
target the command need not place it, though it may.

⛔ **The go names the side taken**, beside the preview's output and with the choice's warning for
that side, and says whether the run chose it or took the default. A go on such a step that does not
name the side is refused like any other go naming too little. ⛔ **A reading is for the side it was
taken under**: a later side or a write handed a selection that places the phases otherwise reaches
nothing, the dump and the rehearsal being taken again — § 33's *a different selection is a
different deploy*, met at the write.

A step stating fixed sides is untouched by any of this, and its go names no side beyond the order
the plan already states.

A step whose commands place [the grouping value](36-s33-the-deploy-targets-and-what-reaching-one.md#the-grouping-value-a-targets-commands-are-handed)
is held the same way: its go names the value, and a reading prepared under one value licenses no
write under another.

### Several steps on one target, and the side each phase falls on

`live_data_step` is one block or a list of them, and each block's phases may fall on different sides
of the invocation. One adopter has to take its dump before the deploy and make its write after it;
another runs several writes against its store, some owed before the new code and some after it.

| what the block states | what it means |
|---|---|
| a mapping | one step, exactly as the sections above describe it — ⛔ and **no `name`**, a name on the only step being a fact nothing reads |
| a list of mappings | several steps, performed in the order listed on each side of the invocation; ⛔ **every one carries a `name`**, unique on the target, because the go, the reading and the report each address one step by it |
| `sides`, omitted | every phase of the step falls where `order` says, which is the single block as it always was |
| `sides`, stated | the phases it names — `backup`, `preview`, `rehearse`, `apply` — fall where it says, and every phase it does not name falls where `order` says |

The alternation `before_invoke | after_invoke` is written in the order the two sides fall, and the
reader ranks the sides by it rather than by a second list of its own.

⛔ **A write is never reached before its own verified backup, nor before its own preview or
rehearsal, whatever the placement** — each where the step states one. The sides a step's phases
fall on never run backwards through § 35's sequence — backup, then preview, then rehearsal, then
write — and a step whose placement would is refused at the load with the phase named. A
`sides.preview` or `sides.rehearse` on a step stating no such command is refused with it, being a
placement of nothing.

⛔ **The same holds when it is performed and not only when it is loaded.** A step's write is refused
until its own reading is on record — the dump taken and read back where the step takes one, and the
preview and the rehearsal run where each is stated — so a deploy that took the phases out of order,
or a go that overrules `order` into a placement that would, reaches no write. What the go may
overrule is the configured side and never this rule.

⛔ **Each write has its own go, given after its own evidence.** A target listing several steps asks
one go per write, after that step's own dump, preview and rehearsal have been read, and a go on a
listed step names that step beside what every go names — a go naming another step, or none,
licenses nothing.

A stop names the writes made and the writes not made. Where a target lists several steps, a stop
anywhere in them — above all one after the invocation, where the new code is already serving —
reports each step by name as written, a no-op, handed over or not made, read from what was performed
in this deploy rather than from what an earlier one left behind.

A project that states neither a list nor `sides` gets exactly the step the sections above describe,
and nothing about it is reported differently.

### A record of the store's state is never rewritten

⛔ **`record` is a command printing the paths already applied to this store, one per line, and a
change that modifies or deletes one of them is refused.** A file that has been applied is no longer
an instruction: it is the record of what the store was made to be, and editing it leaves every later
reader believing a state the store never passed through.

It is read from live targets only. A target the configuration states is not live is a store the
session is the only user of and can rebuild, so the files applied to it are still editable — by
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#which-target-and-what-makes-one-live)'s liveness inversion; an unclassified target is live.

The gate names the file rather than the count, and a `record` command that could not be run leaves
the change reported unchecked rather than passed — [§ 2](05-s2-code-host.md#2-code-host)'s rule that absence of signal
is not an answer, met at the one gate whose silence would read as a clean diff.

No copy carries this rule: both surveyed copies warn about re-applying a write and neither forbids
editing one, so this is this repository's own reading — the position
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) takes for the one of its three review
classes that came from no copy at all.

### The ordering, and what the role reports

Each step is one ordered sequence and every stop in it stops the deploy rather than the step — the
rows falling on whichever side of the invocation `order` and `sides` place them, never out of this
order:

| | what runs | what a failure does |
|---|---|---|
| 1 | `backup.run`, where the step takes a backup | stops the deploy; nothing has reached the store |
| 2 | `backup.verify`, where the step takes a backup | stops the deploy; there is a file and it is not a backup |
| 3 | `preview.run`, where one is stated | stops the deploy, naming the exit status or the empty preview |
| 4 | `rehearse`, where one is stated | stops the deploy, naming divergence or the exit status |
| 5 | the rehearsal's output, **read** | stops the deploy where it could not be read |
| 6 | the go, showing the preview whole or at its path, and not asked where the preview stated nothing pending | silence is not a yes: nothing happens and the deploy stays unmade |
| 7 | `apply`, or the hand-over where `apply_by` is `person`, or `written: no-op` where nothing was pending | stops the deploy, naming what the store now holds |

⛔ **The order is performed and not documented**: a role free to take step 7 before step 2 is a role
with no rail at all, and the sequence is asserted where the step is performed.

The report names what it could not establish, by
[§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish). This step adds its own list: whether the dump
was verified and by what, or that the step takes none and why, whether a preview ran and where its
output is, whether a rehearsal ran at all, what its output was read as, which order was taken and
whether the configured one was overruled — or, where the side is a choice, the value taken and
whether the run chose it — whether the apply ran, was handed over, or was recorded as a no-op with
no go asked because nothing was pending, and — where it
ran and failed — what the store is left holding, and — where the target lists several steps — each
of them by name as written, a no-op, handed over or not made.
