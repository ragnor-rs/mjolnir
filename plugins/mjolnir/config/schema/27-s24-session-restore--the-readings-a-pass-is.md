## 24. Session restore — the readings a pass is resumed from

The counterpart of [§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs): that role persists
what happened at a boundary, this one restores what is in flight at the start of a pass. ⛔ It
declares no key. Which readings a load takes is procedure: the thirds were measured diverging
across the projects this surface was derived from, and this role was measured implemented in
**none** of them, with no implementation anywhere to diverge from
([the measurement](../../../../docs/configuration-surface.md#the-tenth-role-every-copy-named-and-none-of-them-wrote)).

```yaml
# procedure: readings
```

⛔ `readings` is a key this surface will never declare, and a configuration stating one is refused
with the key named. It is the key a project would reach for first — the shape `session.parts` has
one section up — but the two are not the same question: a third a project does not run is work
nobody asked for, while a reading a project switched off reads exactly like a reading that found
nothing. This role reports rather than acts, so what it leaves out is all it can get wrong.

- ⛔ A load restores context; it does not decide anything — the mirror of § 23's rule. It does not
  start work, take the next item, fix what it finds, move a state or answer a question somebody is
  waiting on. It reports, and the person reading it decides; a load that starts the obvious next
  thing removes the moment a person sees the state. ⛔ **Naming the item the ordering offers next
  is a report, and claiming it is the act**: the first is made,
  [below](#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept), and the second is
  the starting role's.
- ⛔ It is read-only — no tracker write, no commit, no branch switch, no file restored, and no
  fetch. ⚠️ A fetch writes refs into the repository, so every answer about a remote is against the
  remote-tracking refs the tree already has and **says so**. A reading stated as current that is
  one fetch stale is the same defect as a cold environment reported as warm. ⚠️ The one
  exception is the claim reading, which is [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s and fetches for
  every role that takes it: it brings the commit a claim points at into the repository and
  refreshes the remote-tracking ref of a base a claim recorded. A load says that it did, and
  takes its own position reading first. All it writes is the record of its own readings, which
  no tree shows and no commit carries.
- ⛔ Every reading is taken, and one that could not be taken is named as that
  ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)). There are three verdicts: taken, absent
  because the mechanism it reads is not there, and **unanswered** because nothing asked. The third
  is the one a report collapses into a green by accident. Where each verdict is written — the
  reply or the record — is
  [the next subsection's](#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept).
- ⛔ A disagreement between what the item says and what the branch says is surfaced and never
  resolved. An item in flight with no branch, and a branch whose item is already closed, are the
  tells that a pass was interrupted; resolving either is an act, which belongs to the role that owns
  it.
- The artifact is read first and the transcript only as evidence —
  [§ 11](14-s11-session-context.md#a-role-boundary-is-a-window-boundary-and-the-artifact-is-what-crosses-it)'s order: the
  artifact was written for this moment, and a window's summary is lossy.
- ⛔ Whether what the next step needs is standing is read from the project's own script and from
  nowhere else. [§ 1](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls) rules that a
  procedure restoring an environment is not surface — no role reads a verdict out of it — so this
  role **names** what the project points at and reports the reading as one it could not take where
  there is nothing to name, never as an environment that is up.
- ⛔ A recalled fact is checked before it is reported, or reported as unchecked. Memory states what
  was true when it was written, so a load that restates one has made a stale fact this session's
  premise. The provenance and the premise an entry states are
  [§ 25](28-s25-the-memory-store-and-the-tree-a-save-may.md#what-may-enter-the-store-and-what-a-reader-does-with-what-is-in-it)'s write-time half of
  this rule, and where that section's carrier leaves the store unreachable from here the reading is
  reported unavailable like any other.
- The readings themselves are not listed here, by the rule § 23 gives for a save artifact's form.
  The person's plan for the session [below](#the-plan-a-person-stated-for-the-next-session) is not
  one of them: it is a statement the reply shows, never a reading taken.
  ⚠️ A reading the carrier adds and this section's prose can fall out of step with no check
  reporting it.

### What a person needs to choose the work, and where the rest is kept

A person who calls a load to begin a session is choosing what to work on. Measured on an adopter on
2026-12-14 (#624): a load called with nothing in flight opened with a position statement naming no
item, and three quarters of the reply were the readings above with their verdicts. The person asked
whether any of it was useful for work, and named what was: the items in flight and who holds each,
how far the current iteration is, and the next work. None of those was a reading the role took.
That nothing was in flight had been established by calls the role improvised.

Measured again the same day (#634), on a project whose tracker marks no grouping value current and
holds four open: the opening counted the first three in the tracker's listing order, all future and
all at nothing closed, and named the one being worked in, fourth, as *not counted*. Its lines
carried counts only, so which items were open, landed or blocked was read by hand. The ordering's
first candidates were items no session could start. The reply built on it was rejected twice: too
long, and missing the current value. The shape below is the one the person accepted.

⛔ **The reply is three blocks and a request for a go, and the carrier writes the blocks.** They are
asked about the whole repository, never about the one tree the session stands in: a session
standing on the default branch reads no item off its own tree while sibling trees hold several.

| Block | Carries |
|---|---|
| In flight | Every item with a published claim, a work tree or an open change: its identifier and title, its branch, the state of its change, and who holds it, read through [§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s claim reading and said in the carrier's own words, which are stated in the carrier and listed nowhere else. Then every item of the iteration below that the host holds closed while its status is short of the last one, with what it still owes. Where there are none of either, one line says so |
| The iteration's progress | For the value the person is working in: closed over total with the share, the count in the last status where that differs, and the open items by identifier, grouped by who can take them and what blocks them |
| Next work | An ordered list of what can be taken: what each landed item above still owes, each question the last save left open, then [the plan the person stated](#the-plan-a-person-stated-for-the-next-session) — or, where none was recorded, the first item [§ 12](15-s12-ordering.md#12-ordering)'s ordering offers that is free to start, by identifier and title |

**Which value is the iteration** is [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s `current`, read per grouping:

| `current` | The value reported |
|---|---|
| `discoverable` | The one the tracker marks. None marked, or several, is the iteration unread. ⛔ A value named on the invocation is refused for such a grouping: it would be a second answer beside the tracker's |
| `stated`, and the invocation names a value | That value, and no other is counted |
| `stated`, the invocation names none, and [§ 40](43-s40-the-record-a-projects-ordering-is-kept.md#the-order-between-groupings-and-what-a-pass-over-them-reports)'s record states an order between this grouping's values | Every open value is counted in that order, read as the closing-out pass reads it, and the first open one is reported. ⛔ The order and never the closed counts: a later value holding a landed item is still later. Under `order: tracker`, a value the tracker places nowhere leaves the order unread, said as such, and the row below answers |
| `stated`, and the invocation names none | Every open value is counted, and the ones holding closed items are reported — the first the tracker lists where none holds any. ⛔ A value with closed items is never dropped for one with none: the tracker's listing order is not the order work is done in |

⛔ **Other open values are counted for that choice and not shown**, unless the invocation asks for
every one. They go to the record.
⛔ **The values counted are held to the carrier's bound**, each being a call to the tracker, and the
ones past it are named in the block as not counted: one of them may be the value in progress.

⛔ **Where a project plans in several groupings, each is answered.** One whose value went unread is
said in a line of its own beside the ones that were shown, never left out because another was
read.

**Closed and the last status are two facts on a tracker that keeps both.** An item whose issue is
closed while its card is short of the last status is counted closed, is not counted in the last
status, and is listed under in flight with what it still owes: the deploy target that advances
items past its status and that the project can invoke, read off [§ 4.2](07-s4-work-item-facets.md#42-status--an-ordered-set-of-name-role-writer)'s ladder and
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)'s targets, or the status it is still in
where no target moves it on. ⛔ A status several writers reach names the target only for an item
in the deploy's class, read off its change's paths; the `procedure`'s class owes the finishing
role's move. It is never folded into *closed* in silence or reported as *nothing in
flight*. An item the host closed without its work — not planned, a duplicate — is
counted closed and owes nothing, read off the reason the tracker's answer carries.

⛔ **An open item nothing here places is named**: one off the board, with no status on its card, or
in a status no entry of § 4.2 maps. It is counted apart, listed by identifier, and never the reason
a value reads *nothing open*.

**Who can take an open item is read off the project's own gate**, never stated by this section:

| Group | What puts an item in it |
|---|---|
| already started | an item in flight names it, under either form a claim and a tracker carry an identifier in; or its status is past the ones a start accepts — § 5's `state_is` roles, the first status where the list states none. The line carries that status |
| held back | it carries a label one of [§ 5](08-s5-readiness-gate--an-ordered-predicate.md#5-readiness-gate--an-ordered-predicate-list)'s `label_absent` checks names — an item reserved for a person, waiting on an answer, planned for later. The line carries the label and the project's own `stop` for it, quoted as written |
| free to start | neither of those, and the port's `read_blockers` lists no item it still waits on |
| blocked | `read_blockers` lists an item short of § 5's `clears_at` bar, `terminal` where unset, named beside it, with its repository where that is another one. ⛔ One closed without its work still blocks, and one whose standing could not be placed is counted as open |
| not checked | what blocks it went unread, or it lies past the carrier's bound on how many are asked. ⛔ Never said as free |

- ⛔ **A claim that could not be read is reported unread, never as free**, and *nothing in
  progress* is said only where every listing was read.
- ⛔ **Every call the blocks make is held to a bound**, and what did not answer inside it is
  unread: a call that hangs is a session that never starts. A claim's reading that passes its
  bound is stopped, with whatever it started, and never left running behind the reply.
- ⛔ **The ordering is read and never re-derived**, by § 12, and the item it offers is named and
  not entered. ⛔ **An ordering offers and does not gate**, so a candidate is passed over, and not
  offered, where somebody holds it, where its work has already merged, where it is already
  started, where it is held back and where it is blocked — the readings the progress block
  groups by. A candidate whose standing went unread is offered saying so, and past the carrier's
  bound on candidates read the block says none of the first is free rather than reading on.
- ⛔ **A question the last save left open is the role's to hand over**, in the save's own words:
  the artifact that carries it is the role's to find and read
  ([§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)), so the carrier is given the question
  and writes the line.
- ⛔ **A reason another carrier worded is never written into the blocks.** A line says what went
  unread in its own words, where that changes what the block answers.
- ⛔ **The blocks are written for a reader who does not know the procedure.** No *leg*, *route*,
  *tree*, *carrier* or *reading*, and an item is named by its identifier — with its title, quoted
  as the tracker holds it, wherever it is the subject of a line. The carrier writes the lines and
  its suite holds them to that; the role says them as they came back.
- ⛔ **A load called where the session holds no item opens with no position statement.**
  [§ 8](11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else)'s lines name an item and where it stands,
  and here there is none to name, nor a goal to state after them. Where the session does hold one,
  the statement and the goal come first and the blocks follow them.
- ⛔ **The reply ends with a request for a go** on the next work: the first entry of that block, or
  the one question a reading raised that only the person can answer. Nothing follows it but
  `Notes`, by [§ 8](11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes), and only where
  the next paragraph but one admits a line.

⛔ **Every other reading is still taken, and is written to a record.** So is what the opening read
and does not say: what was checked to say nothing is in progress, every reason a reading went
unread, each open value counted and not shown and how the shown one was chosen, and each candidate
passed over with why. ⛔ **The record is two files of one session, and neither repeats the other**:
the detail of the opening, which the carrier writes whole as it takes it, and the role's own file,
with a section per reading, each opening with its verdict and saying in a line or two what was
found. The role names the detail's path and copies nothing out of it, since text a carrier already
holds costs the window twice when a role writes it again. The record is kept in the repository's
own git directory beside the plans, so no tree shows it, no commit carries it and it needs no
artifact store. There is one per session on a branch, so one session's record never replaces
another's. A record is kept thirty days from when it was written, and is removed by a later load on
the same branch after that. ⛔ A detail that could not be written is printed whole instead, and the
role writes it into the record. One with a section missing, empty or carrying no
verdict is refused: a record with a reading left out reads to the next person as a reading that
found nothing.

**A reading reaches the reply itself only where it changes what the person does next**: a dirty or
unpushed tree, a claim that is possibly abandoned, an item whose state disagrees with its branch, a
missing file the next step needs, a memory entry found stale — and a reading that could not be
taken, where what it would have answered is one of those. ⛔ **An untaken reading is still never
read as a clean one**: the record names it with its verdict, and a block whose answer it changes
says so in its own line. The record's path is not in the reply either; the command that writes the
record prints it, and it is said where the person asks. With nothing in flight, nothing stale and
nothing unread, the whole reply is the three blocks and the request for a go.

### What a load may not assume survived

⛔ A load runs after an arbitrary gap, and the gap is where things vanish — so each of these is read,
not assumed, and reported, not worked around:

| what may be gone | what the role does about it |
|---|---|
| **A working file a pass referred to.** [§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe) states the hazard the other way round — a store under a system temp directory does not survive a reboot, and a pointer to it outlives the file in silence | Report it missing **and** whether it can be replayed: a file the session wrote whole is in the record with its full content and replays byte for byte, and one the session only ever edited is not. Reported and not replayed: replaying is a write |
| **The claim on the item.** A session that died holds the same published ref as one that is running ([§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)) | Report both readings and **ask**. Resolved by nobody here, by that section's rule; it is the one leg of the route a person still resumes by hand. ⛔ On an item [§ 7 routes to the person](10-s7-carrier.md#an-item-routed-to-the-person), a claim nothing is committed to is reported as the person's own and nothing is asked |
| **The window the last pass ran in.** A compaction drops what the summary did not keep, and nothing left in the window says what was lost | Report what the record says a compaction dropped. What the summary dropped is gone from the window and is still in the record, which is what makes the replay above answerable |
| **The checkout itself**, moved or renamed, which breaks every absolute path written down earlier | Report the path that does not resolve as that, never as the thing it pointed at being absent |

⚠️ The record a pass leaves is wider than the one file the obvious sweep reads: work delegated to a
sub-window — the practice [§ 11](14-s11-session-context.md#11-session-context) recommends — writes its trace beside the
pass's own record, so a sweep reading one file under-reports exactly the passes that were run well.
What sits beside it is counted and said out loud, not read: the count tells a person there is
something to go and read, and reading all of it spends the window this role exists to protect.

### The plan a person stated for the next session

A person who says what the next session is for has stated the most important fact a load can
open with, and before this subsection nothing carried it. A save had no field for it, and a project
carrying no artifact store wrote no artifact at all. So the plan survived only as a free-form
memory entry, which a load reads as a fact to check against the tree. On a project mapping no
restoring role, the load reported *nothing to restore* with a plan sitting in the store. That was
found on 2026-12-09 (#579).

⛔ **The bookkeeping role records a plan as a plan**: the person's steps in their words and their
order, and when they stated it. That time is the person's and is required, since the save's own
time is not it. It is procedure with no key, and it is not one of this section's readings. The
plan is kept in the repository's own git directory, the one every tree of it shares, so it needs
no artifact store. No commit carries it and no tree removal takes it. ⛔ **There is one plan per
branch**, because parallel sessions stand in sibling trees and a single plan let one session's save
overwrite the plan another had stated. A tree whose branch has no plan of its own reads the plan
stated in the main checkout, and says so. A plan recorded later on a branch replaces the earlier
one and keeps it beside the new one, with its steps and when it was stated. A plan with no step is
refused rather than recorded, since every reader would take it for *no plan*.

⛔ **A plan is retired only on the person's word**, by `save.py retire-plan`, given when they said
to drop it and their words verbatim. A plan the session judges stale is asked about, never
retired. It was found on 2026-12-18 (#769): a plan stated four days earlier, which the person called
long outdated, could only be replaced. The branch's file then holds a retirement record: the plan
as it stood and `retired: {said, recorded, word}`. Every reader takes that record as *no plan on
this branch*, never as unread, so a tree whose own plan was retired shows the main checkout's plan
as a tree with none does, and the retire names that branch. A plan recorded later keeps the retired
one under `replaced`, retirement included. A retire is refused, writing nothing, on a branch with no
plan, on a plan already retired (naming when and on whose word), on an unreadable file, and in a
tree that only shows the main checkout's plan: that plan is retired from the main checkout, since
every sibling tree reads it.

⛔ **The restoring role's reply shows it as an entry of its next work**,
[above](#what-a-person-needs-to-choose-the-work-and-where-the-rest-is-kept), after what a landed
item still owes and a question the last save left open. It shows the steps as
stated, which branch they were stated on, and when, and it names the plan this one replaced, with
that plan's date. The plan shown is the latest one stated
on its branch, and a save that states no plan leaves it in place. A step the readings show as
already done — the release tagged, the branch rebased, a step naming one grouping value and no item
whose value the tracker reads released through § 3's `read_grouping_released`
(`port.py --released-of`) — is shown marked *read-back done*. It is not dropped, and it is not
restated as owed. That
marking is the role's, made against what it read; the carrier reads no step's outcome. A plan that
could not be read is reported unread, never as no plan. With no plan recorded no line says so: the
entry in its place is the item the ordering offers.

⛔ **A plan whose work is all finished is spent, and is read as no plan.** A plan is spent where at
least one step names an item, every step naming an item or a grouping value is finished by the rule
[§ 12](15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated) states, and
no step naming neither comes after the last of those. A step naming no work — *wait for the run*,
*then the release* — is finished by no reading, since the carrier reads no step's outcome. Placed
before or between finished work it does not hold the plan, the person's own order having put it
ahead of work now done. Placed after the last step naming work it holds the plan current, being
work the person still owes. An item that could not be read is not finished, so a plan resting on
one is not spent, and nor is any plan where the grouping's values went unread. Over a spent plan
the load's entry is the item the ordering offers, and one line names the spent plan with its date
and branch, each item with its status. A branch whose own plan is spent reads as having none, and
never the main checkout's, which belongs to another branch.

⛔ **Spent is a reading, never a write.** The load is read-only and the bookkeeping role is the
plan's only writer, so the start and the load each decide it from the plan and the tracker's done
reading, through one function, and leave the file as it is. The file is the history already: the
next plan a save records keeps the spent one beside it, as it keeps any plan it replaces. Measured
on 2026-12-18 (#768): a plan carried out in full stayed the branch's plan, so every later start
with nothing named put a question offering no claim for it.

⛔ **The plan is the person's statement, not an instruction this role carries out.** A load stays
read-only and enters nothing, by this section's opening rule. A project mapping no restoring role
still has its recorded plan shown, and is never told there is nothing to restore over one.

⛔ **A start with nothing named reads the same plan before it reads the ordering**, and asks the
person before it claims anything over a recorded one, unless the plan's current step names one
grouping value and the plan was stated after the latest landing where that value's work lands.
[§ 12 → A start with nothing named](15-s12-ordering.md#a-start-with-nothing-named-and-the-plan-the-person-stated)
states the four cases and the question.

⛔ **The latest landing is the committer time of the tip of the remote-tracking ref of the branch
the value's work lands on**, after that ref is fetched. The branch is the one a claim with that
grouping value is cut from (§ 10): the composed branch where the grouping states `ref_prefix`, the
remote's default where it states none or where `ref_absent: default` meets a remote lacking the
composed branch; a composed branch that cannot be read is a landing unread. With no remote, the
branch the main checkout's claim would be cut from is read. A landing on
the host stamps the commit with the time it landed, whatever the merge method, and a commit pushed
directly is a landing too. A tree reads the same remote-tracking ref as the checkout whose plan it
shows; neither the plan's own branch nor a local `main` that may stand behind the remote is read.
An item's close time is not read, since an item can close with no landing and a landing can close
no item. **When the plan was stated** is the later of `stated` and its confirmation, each parsed as
an ISO 8601 time with its zone, a zoned confirmation standing alone where `stated` has none. ⛔ A
plan with neither, or a landing that could not be read, is reported with why and the question is
put, never read as a plan still current.

⛔ **A plan the person says still stands is confirmed, never restated**, by `save.py
confirm-plan`, given when they said so with its zone. The branch's own plan file gains
`confirmed: {said, recorded}` and keeps its steps, statement and history; refusals are a retire's.
The start reads the confirmation against later landings, so the same landings are not asked about
twice, and a load shows it beside the plan's date. A plan recorded later carries none, and a
confirmation that is not two texts is read as none.

### The window's own reading

A resume into a nearly full window is a different starting position from a resume into an empty
one, and the report says which. It is the one reading the harness hands a session unasked, it
arrives on the event that opens a session, and
[`docs/configuration-surface.md`](../../../../docs/configuration-surface.md#the-threshold-the-window-is-read-against)
records why this reading arrives only on a resume; the window read while it fills is
[§ 11](14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills)'s.

The reading reaches the session and not only the person — the opposite channel from the one
[§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs) uses for the price of
the same event: what a resume costs in money is somebody's call, while how much of the window is
spent changes what the pass should do next. Both are read off one payload, so the two arms are
separate and the report says which of them said nothing.

⛔ Where the harness hands no reading, the report says it was handed none. On the harness version
this was written against, a resumed session's event carried no token count, no time since the last
response and nothing about the prompt cache — so a role relying on them would report a resume as
cheap, an unstated figure and a small one reading identically
([the measurement](../../../../docs/configuration-surface.md#what-a-resumed-session-is-actually-handed)).
