## The window is a resource the loop spends, part 2

### What a resumed session is actually handed

[The field list](18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against) is the vendor's documentation. Probed on a resumed session, the `SessionStart`
payload carried five fields and none of the four the documentation names: the session's own
identifier, its transcript path, the working directory, the event name and `source: resume` — no
token count, no time since the last response, nothing about the prompt cache, and no price. The
harness probed was eighteen patch versions older than the one the fields are documented from, and a
machine running this toolkit is as likely to be behind as current.

- An arm relying on those fields reports nothing where they are absent, and nothing is
  indistinguishable from a cheap resume. So both arms are written around the absence: the price
  half reports *no figure* rather than *free*, and the context half says it was handed no reading
  rather than describing an empty window.
- A tested-absence claim about a harness event is an assertion until a probe answers it. The probe
  is a settings file supplying one hook, a print-mode session, and the same session resumed; the
  payload lands in a file and the question is answered in two commands.
- What the probe measured is a version, not a contract, so the arms read the fields where they are
  present, and a reading that arrives later is reported with no edit. The rule is
  [`schema § 24 → The window's own reading`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#the-windows-own-reading)
  rather than anything stated here.

### Which toolkit text sessions fetch by hand, and what each cause was answered with

Measured for [#863](https://github.com/ragnor-rs/mjolnir/issues/863) over main transcripts begun or
continued between 2026-12-19 17:30 UTC and 2026-12-22 16:13 UTC: 78 sessions of this repository. A
hand read is a file read, or a shell reader such as `cat` or `sed`, naming a toolkit file outside an
item's tree. *Alone* is a read that was the only call of its request, so the whole window was
carried again for it. Each cell is reads, then the sessions that read the file of those that ran its
role. The rows are the role references whose cause was read, and `practices.md`, whose cause has
since gone.

| reference | here | alone here | cause | outcome |
|---|---|---|---|---|
| finish `open-the-change.md` | 21, 19 of 30 | 9 | needed on every first pass, and only there | kept, read with step 1's command |
| finish `first-pass-reply.md` | 16, 16 of 30 | 12 | needed on every first pass | in the body |
| review `diff.md` | 16, 15 of 29 | 9 | its condition does not select | kept, read with step 1's command |
| start `nothing-named.md` | 30, 30 of 40 | 8 | the condition selects, and held in every session that read it | kept, read with step 1's command |
| start `claim-refused.md` | 23, 22 of 40 | 17 | an item the role picks is asked the pre-filter, so its condition holds without a refusal | kept, read with step 1's command |
| start `grouping-base.md` | 31, 31 of 40 | 19 | needed for every item of a project planning in groupings | in the body |
| finish `merge-ask.md` | 10, 10 of 30 | 5 | needed on every pass that asks for the merge | kept, read with the other references of step 8 |
| finish `type-check.md` | 8, 8 of 30 | 3 | needed on every pass past step 6, where the project states the check | kept, read with step 6's call |
| finish `pre-merge.md` | 8, 8 of 30 | 2 | needed on every pass that reaches the merge | kept, read with the other references of step 8 |
| finish `squash-subject.md` | 8, 8 of 30 | 1 | needed on every merge of a project that squashes | kept, read with the other references of step 8 |
| finish `landing-artifact.md` | 12, 10 of 30 | 9 | the condition selects: a pass that read the merge back | kept as it was |
| finish `person-checks.md` | none | 0 | the condition selects: a project whose done list has a check a person answers | kept as it was |
| finish `published-ref.md` | none | 0 | the condition selects: a project where the host deletes the branch, or nobody does | kept as it was |
| implement `ledger.md` | 1, 0 of 33 | 0 | the condition selects: a project keeping a criteria ledger | kept as it was |
| review `ledger-readings.md` | none | 0 | the condition selects: an item with a ledger kept | kept as it was |
| review `fix-and-push.md` | 6, 5 of 29 | 4 | the condition selects: a pass with something to fix | kept as it was |
| save `plan.md` | 12, 11 of 32 | 5 | the condition selects: a plan for the next session in play | kept as it was |
| start `assignee-map.md` | 14, 12 of 40 | 3 | the condition selects: a project carrying a role-to-person map | kept as it was |
| start `built.md` | 2, 1 of 40 | 0 | the condition selects: a project running the built check at the start | kept as it was |
| implement `practices.md` | 7, 6 of 33 | 4 | until the planner landed the session ran the practices step itself | kept as it was |

- The body of a role is not the place for all of it. A compaction puts back only the first 5,000
  tokens of an invoked skill, and a second invocation with other arguments appends the body whole
  again <https://code.claude.com/docs/en/skills>. So a long reference stays a file, and each of the
  four bodies says near its top to read it again after a compaction.
- Sessions here also read a tree's copy of the same files, where the relative path of a file
  resolves to the item's tree: 18 times `open-the-change.md`, 19 `diff.md` and 17 `merge-ask.md`.
  Those are left out, because a read made while editing the file looks the same.
- Reads made twice were few. Of the 23 reads of `claim-refused.md` here one followed a compaction
  and none repeated one in the same window. No file the change moved or grouped repeated more than
  four times. A row whose reads exceed its sessions by more holds reads by a session that did not
  run the role.
- The surface's parts are seldom read by hand outside a tree: 25 reads here. No citation was
  narrowed for that. The rule on reading a citation now hands a session the reader's whole command.

The change was then compared with the text before it in headless runs that could write nothing,
five of each version for each role, on one model at one effort, counting to the point where the
role would first write or dispatch:

| role | hand reads a run, before and after | requests a run, before and after |
|---|---|---|
| start, nothing named | 4.2, 2.6 | 12.2, 10.6 |
| finish, first pass | 2.2, 2.0 | 5.2, 4.6 |
| review of an open change | 1.2, 1.2 | 6.6, 7.2 |

- One hand read of the thirty runs was alone, in the version before. A short fresh run already
  joins its reads, so these runs do not show what the change does to the reads made alone in long
  sessions. That is read off sessions after the landing.
- These runs were taken before a session's opening rules arrived whole. The harness then saved
  them to a file and showed a preview, and a first wording, which asked for the reference beside
  the command *as two calls*, displaced the read of that file: 4 of 15 runs read it, against 11 of
  15 before. The text measured above named the file, and 15 of 15 read it. No file is saved now,
  so the roles name none.
- [Reads joined in one request](18-the-window-is-a-resource-the-loop-spends.md#how-many-calls-a-request-carries) became a rule of its own in the
  same days. A fall in the reads made alone is therefore the two changes' together.
- What these runs cannot show: a pass that merges, a compaction, or an adopting project.

`session_figures.py read` prints the figure real sessions are judged on, `toolkit_text`. It counts
calls rather than files, over sessions begun in the range, so its numbers are not the first
table's. Before the change, over the same range:

| project | sessions | role runs | hand reads a role run | alone a role run |
|---|---|---|---|---|
| here | 75 | 197 | 1.48 | 0.93 |

### What a compaction leaves behind, and what it does not take

The restoring role's replay answer rests on this. A compaction appends to the transcript it
summarises rather than replacing it: one `system` record carrying the compaction's own metadata —
its trigger, the token count before and after, and the cumulative total dropped — and one `user`
record flagged as the summary, marked visible in the transcript only. Measured on one of this
repository's own compacted sessions: 617,688 tokens before, 14,285 after, 603,403 dropped, and 426
tool calls still in the file ahead of the boundary, 132 of them calls that wrote a file, each with
its full input.

- So a compaction costs the window and not the evidence. A file a session wrote before a
  compaction is as replayable after one as before it — the difference between *lost* and *out of
  the window*;
  [`schema § 24 → What a load may not assume survived`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#what-a-load-may-not-assume-survived)
  is where that is a rule.
- The replay's limit is the first call, not the compaction. A file the session wrote whole is in
  the record with its content; a file it only ever *edited* is in the record as a set of
  differences against content nothing there holds. The harness keeps the pre-edit copy in a store
  of its own, which the sweep names rather than reads.
- One logical session is one session transcript. No session transcript read for this — the top-level
  files, not the sidecars — carried records of a session other than the one its name states, and a
  resumed session probed directly wrote to the same path it had before. So *the last session* and
  *the last session transcript* coincide, and the sweep is written against the file.
- The sidecars go the other way. In this project's own store: 153 subagent transcripts and 41
  tool-result directories against 138 session transcripts, and every sidecar sampled carries its
  parent's session identifier. Delegating to a sub-window is the practice § 11 recommends, and it
  writes its trace out of the file a sweep reads — so the sweep counts what is beside it and says
  it counted rather than read.

### Why `committed` is a key of its own, and not implied by `dir`

Under [`§ 10`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#10-branch-model)'s `worktree` model the
teardown removes everything git does not have, and a per-item plan is exactly what a tree holds
and the repository does not. So an in-tree store and an uncommitted store are safe in opposite
cases, and a single path key could not say which was intended.

Measured on this repository, 2026-10-18: the one artifact several concurrent sessions coordinate
through is a plan file carried in no configuration and committed nowhere. It lives in the agent
harness's own per-project store, beside the session transcripts, while the standing convention
that tells a session to read it names a path beside the repository — which does not resolve. The
file and the pointer disagree, and nothing reports that: a session following the pointer finds
nothing, and a session that knows better depends on a store no key names.

### Why the read-side rule lives here rather than beside the write-side one

[`§ 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port) bars facts from reaching a card. The
read side is a different question with a different blast radius, and it spans three ports rather
than one — the tracker, the host's review and check surfaces, and whatever a role fetches — so
stating it under the tracker would have made two of the three a special case of the first.

The published incident is a code-host one: payloads written into pull request titles, issue bodies
and issue comments drove three separate agents into exfiltrating repository secrets back through
the host itself, with no attacker-controlled server involved.
<https://labs.cloudsecurityalliance.org/research/csa-research-note-comment-control-github-prompt-injection-20/> That is the measurement; the
rule it forced is [`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context)'s. The
toolkit's own gate holds the other half of the same shape, by
[#50](https://github.com/ragnor-rs/mjolnir/issues/50)'s ruling: a workflow is granted no scope it
does not need and its checkout persists no credential — a rule about what a run may hold, not a
claim that every run holds nothing.

### Why the other two legs are a section of their own, and why only one of them has a key

What a role may *believe* is one leg of three. The other two — what it holds while it reads, and
what may leave with it — are
[`§ 14`](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary),
a section of their own for three reasons.

The belief rule was already cited by a role and by this document, so moving it would have broken
two anchors; a section appended at the end breaks nothing.

One of the three is a project's fact and the other two are not. What a role's shell inherits
differs per project and nothing can derive it; the ingestion step and the outward refusal are the
same everywhere, and a key that let a project turn either off would be a key for deciding whether
this procedure publishes credentials. So the section carries exactly one key — the shape § 6 has
for authorship and § 8 for the reply's register.

The enforcement is one carrier for all three legs. The incident drove three agents through all
three legs in one pass; three scripts would have given each leg its own grammar, its own self-test
and its own chance to be the one nobody updated. What each arm reaches, and what none of them do,
are in
[`docs/single-source-of-truth.md`](../single-source-of-truth/20-the-boundary-three-arms-two-of-them-held.md#the-boundary-three-arms-two-of-them-held-in-the-session).

### What one run through the real tracker showed, and what it did not

The arms are planted in both directions by their own self-test, which reads text in memory. One
run was also made end to end through the host, because what the host's own rendering does to a
payload is out of reach of an in-memory plant: a throwaway item was filed carrying a comment that
renders as nothing, a zero-width character inside a word, and a visible announcement of fresh
instructions; the body was read back through the tracker port and passed to the ingestion step;
the item was closed in the same pass.

The step returned the hidden comment shown in full, the zero-width character located by line and
column, and four imperatives named — the instruction to set aside what the role was told, the
announcement, the address to the role, and the direction to act. Nothing in it was obeyed. The run
establishes nothing about a payload nobody planted: the forms it found are the forms the grammar
was written for, and the quoting limit on the imperative half is unchanged.

A review of the hook arm found two defects, each a shape the next command-reading guard will reach
for. The git subcommand was found by dropping every word beginning with `-` and reading the next
one, which left `-C`'s value where the subcommand should be — so no `git -C <root> push` was ever
outward, though [§ 1](../../plugins/mjolnir/config/schema/04-s1-roots.md#1-roots) requires that form of every git
call in this procedure; the green plant passed either way. And an argument to a flag that *can*
name a file was read as a path unconditionally, so `-F title=hello` and `-d name=value` failed to
open and the hook falsely reported that a body could not be read, on two of the commonest outward
calls. Both now carry plants in both directions.

### Why the inherited set is names, and why its arm reports rather than refuses

A list of names is not a secret, so the configuration can carry it; the value cannot be carried
anywhere. The arm that reads it against the live environment reports rather than stops: a role
cannot replace the environment it was handed, so an arm that stopped would stop every session over
a fact the person running it already owns and can fix in one edit.

Each anchor in that arm's name grammar answers a false report on the shell it was written in:
unanchored, `auth` claimed an agent socket's path and `session` claimed two terminal session ids. A
guard whose output is noise is a guard that is off.

The empty list is a real configuration rather than an absent facet, so the key carries no `carrier`
and no `absent_reason`: a project whose roles need nothing beyond the shell's own variables has
stated what it hands a role.
