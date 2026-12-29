## The window is a resource the loop spends, part 2

### What a resumed session is actually handed

[The field
list](18-the-window-is-a-resource-the-loop-spends.md#the-threshold-the-window-is-read-against) is
the vendor's documentation. An installed harness can hand a resumed session a `SessionStart` payload
with none of the four fields the documentation names: the payload then holds the session's own
identifier, its transcript path, the working directory, the event name and `source: resume` — no
token count, no time since the last response, nothing about the prompt cache, and no price. A
machine running this toolkit is as likely to be behind the documented harness as current.

- An arm relying on those fields reports nothing where they are absent, and nothing is
  indistinguishable from a cheap resume. So both arms are written around the absence: the price
  half reports *no figure* rather than *free*, and the context half says it was handed no reading
  rather than describing an empty window.
- A tested-absence claim about a harness event is an assertion until a probe answers it. The probe
  is a settings file supplying one hook, a print-mode session, and the same session resumed; the
  payload lands in a file and the question is answered in two commands.
- What a probe answers is one version of the harness, not a contract, so the arms read the fields
  where they are present, and a reading that arrives later is reported with no edit. The rule is
  [`schema § 24 → The window's own reading`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#the-windows-own-reading)
  rather than anything stated here.

### Which references a role reads by hand, and why each is carried where it is

A hand read is a file read, or a shell reader such as `cat` or `sed`, naming a toolkit file outside
an item's tree. One that is the only call of its request carries the whole window again. So what
decides where a role's text is carried is when a pass needs it: text every pass needs is in the body
or is read with a command the pass runs anyway, and text a condition selects is a reference read
where the condition holds. The rows are not the whole list of any role's references.

| reference | when it is needed | how it is carried |
|---|---|---|
| finish, the first pass's reply | on every first pass | in the body |
| start, the base a grouping gives | for every item of a project planning in groupings | in the body |
| finish `open-the-change.md` | on every first pass, and only there | read with step 1's command |
| review `diff.md` | on every pass: its condition does not select | read with step 1's command |
| start `nothing-named.md` | the condition selects: nothing is named on the invocation | read with step 1's command |
| start `claim-refused.md` | an item the role picks is asked the pre-filter, so its condition holds without a refusal | read with step 1's command |
| finish `type-check.md` | on every pass past step 6, where the project states the check | read with step 6's call |
| finish `merge-ask.md` | on every pass that asks for the merge | read with the other references of step 8 |
| finish `pre-merge.md` | on every pass that reaches the merge | read with the other references of step 8 |
| finish `squash-subject.md` | on every merge of a project that squashes | read with the other references of step 8 |
| finish `landing-artifact.md` | the condition selects: a pass that read the merge back | where the condition holds |
| finish `person-checks.md` | the condition selects: a project whose done list has a check a person answers | where the condition holds |
| finish `published-ref.md` | the condition selects: a project where the host deletes the branch, or nobody does | where the condition holds |
| implement `ledger.md` | the condition selects: a project keeping a criteria ledger | where the condition holds |
| review `ledger-readings.md` | the condition selects: an item with a ledger kept | where the condition holds |
| review `fix-and-push.md` | the condition selects: a pass with something to fix | where the condition holds |
| save `plan.md` | the condition selects: a plan for the next session in play | where the condition holds |
| start `assignee-map.md` | the condition selects: a project carrying a role-to-person map | where the condition holds |
| start `built.md` | the condition selects: a project running the built check at the start | where the condition holds |
| implement `practices.md` | the condition selects: a planner's report with an entry to record | where the condition holds |

- The body of a role is not the place for all of it. A compaction puts back only the first 5,000
  tokens of an invoked skill, and a second invocation with other arguments appends the body whole
  again <https://code.claude.com/docs/en/skills>. So a long reference stays a file, and the
  starting, finishing, implementing and reviewing bodies each say near the top to read the body
  again after a compaction.
- A read of a tree's copy of the same files is left out of the count, because a read made while
  editing the file looks the same.
- [Reads joined in one
  request](18-the-window-is-a-resource-the-loop-spends.md#how-many-calls-a-request-carries) is a
  rule of its own, and it lowers the reads made alone as well. So a fall in them does not by itself
  say which of the two brought it.

`session_figures.py read` prints the figure real sessions are judged on, `toolkit_text`. It counts
calls rather than files.

### What a compaction leaves behind, and what it does not take

The restoring role's replay answer rests on this. A compaction appends to the transcript it
summarises rather than replacing it: one `system` record carrying the compaction's own metadata —
its trigger, the token count before and after, and the cumulative total dropped — and one `user`
record flagged as the summary, marked visible in the transcript only. Every tool call made before
the boundary stays in the file ahead of it, a call that wrote a file with its full input.

- So a compaction costs the window and not the evidence. A file a session wrote before a
  compaction is as replayable after one as before it — the difference between *lost* and *out of
  the window*;
  [`schema § 24 → What a load may not assume survived`](../../plugins/mjolnir/config/schema/27-s24-session-restore--the-readings-a-pass-is.md#what-a-load-may-not-assume-survived)
  is where that is a rule.
- The replay's limit is the first call, not the compaction. A file the session wrote whole is in
  the record with its content; a file it only ever *edited* is in the record as a set of
  differences against content nothing there holds. The harness keeps the pre-edit copy in a store
  of its own, which the sweep names rather than reads.
- One logical session is one session transcript. A session transcript — the top-level file, not a
  sidecar — carries the records of the one session its name states, and a resumed session writes to
  the same path it had before. So *the last session* and *the last session transcript* coincide, and
  the sweep is written against the file.
- The sidecars go the other way. A subagent's transcript and a stored tool result are files beside
  the session's own, each carrying its parent's session identifier. Delegating to a sub-window is
  the practice § 11 recommends, and it writes its trace out of the file a sweep reads — so the sweep
  counts what is beside it and says it counted rather than read.

### Why `committed` is a key of its own, and not implied by `dir`

Under [`§ 10`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#10-branch-model)'s `worktree` model the
teardown removes everything git does not have, and a per-item plan is exactly what a tree holds
and the repository does not. So an in-tree store and an uncommitted store are safe in opposite
cases, and a single path key could not say which was intended.

A store no key names fails quietly. Where the artifact several concurrent sessions coordinate
through lives in the agent harness's own per-project store, and the convention that tells a session
to read it names a path beside the repository, the file and the pointer disagree and nothing reports
that: a session following the pointer finds nothing, and a session that knows better depends on a
store no configuration states.

### Why the read-side rule lives here rather than beside the write-side one

[`§ 3`](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#3-tracker-port) bars facts from
reaching a card. The read side is a different question with a different blast radius, and it spans
three ports rather than one — the tracker, the host's review and check surfaces, and whatever a role
fetches — so stating it under the tracker would make two of the three a special case of the first.

The attack has a published form on a code host: payloads written into pull request titles, issue
bodies and issue comments drive agents into exfiltrating repository secrets back through the host
itself, with no attacker-controlled server involved.
<https://labs.cloudsecurityalliance.org/research/csa-research-note-comment-control-github-prompt-injection-20/>
The rule against it is
[`§ 11`](../../plugins/mjolnir/config/schema/14-s11-session-context.md#11-session-context)'s. The
toolkit's own gate holds the other half of the same shape: a workflow is granted no scope it does
not need and its checkout persists no credential — a rule about what a run may hold, not a claim
that every run holds nothing.

### Why the other two legs are a section of their own, and why only one of them has a key

What a role may *believe* is one leg of three. The other two — what it holds while it reads, and
what may leave with it — are
[`§ 14`](../../plugins/mjolnir/config/schema/17-s14-what-a-role-holds-and-what-may-cross-the.md#14-what-a-role-holds-and-what-may-cross-the-boundary),
a section of their own for three reasons.

The belief rule is cited where it stands, by a role and by this document, so moving it would break
those anchors; a section appended at the end breaks nothing.

One of the three is a project's fact and the other two are not. What a role's shell inherits
differs per project and nothing can derive it; the ingestion step and the outward refusal are the
same everywhere, and a key that let a project turn either off would be a key for deciding whether
this procedure publishes credentials. So the section carries exactly one key — the shape § 6 has
for authorship and § 8 for the reply's register.

The enforcement is one carrier for all three legs. The published attack takes an agent through all
three legs in one pass; three scripts would give each leg its own grammar, its own self-test and its
own chance to be the one nobody updated. What each arm reaches, and what none of them do, are in
[`docs/single-source-of-truth.md`](../single-source-of-truth/20-the-boundary-three-arms-two-of-them-held.md#the-boundary-three-arms-two-of-them-held-in-the-session).

### What the arms do not establish, and how the outward one reads a command

The arms are planted in both directions by their own self-test, which reads text in memory. What a
host's own rendering does to a payload is out of reach of an in-memory plant. Nor does a payload the
grammar finds establish anything about one nobody planted: the forms it finds are the forms it is
written for, and the ingestion step's quoting limit on the imperative half stands.

Two shapes of a command need care in any guard that reads one, and the hook arm holds a plant in
both directions for each:

- **The git subcommand is found past the global flags and the values they take.** Dropping every
  word beginning with `-` and reading the next one leaves `-C`'s value where the subcommand should
  be, so no `git -C <root> push` would ever be outward, though [§
  1](../../plugins/mjolnir/config/schema/04-s1-roots.md#1-roots) requires that form of every git
  call in this procedure, and a plant without the flag passes either way.
- **An argument to a flag that *can* name a file is a path only in the file form.** Read as a path
  unconditionally, `-F title=hello` and `-d name=value` fail to open, and the hook falsely reports
  that a body could not be read, on two of the commonest outward calls.

### Why the inherited set is names, and why its arm reports rather than refuses

A list of names is not a secret, so the configuration can carry it; the value cannot be carried
anywhere. The arm that reads it against the live environment reports rather than stops: a role
cannot replace the environment it was handed, so an arm that stopped would stop every session over
a fact the person running it already owns and can fix in one edit.

Each anchor in that arm's name grammar prevents a false report: unanchored, `auth` claims an agent
socket's path and `session` claims a terminal's session id. A guard whose output is noise is a guard
that is off.

The empty list is a real configuration rather than an absent facet, so the key carries no `carrier`
and no `absent_reason`: a project whose roles need nothing beyond the shell's own variables has
stated what it hands a role.
