## Beside that consumer: the host's run operations behind a port

`plugins/mjolnir/scripts/runs/` holds the implementations of
[schema § 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)'s port, and the
`Adapter suites` workflow runs each one's suite with no gate entry of its own, the runner asking
the surface which ports there are and sweeping each one's package.

**It exists so that no role invokes a host client for a run.** [The one
consumer](27-the-hosts-own-runs-read-by-one-consumer.md#the-hosts-own-runs-read-by-one-consumer)
made the *facet* a single reading and the *conclusion* a single function; this port does the same
for the calls. Without it each role would write a host call of its own, and one call would stand in
several roles. The finishing, reviewing and deploying roles hold no client of their own for a run,
and the deploying role reaches the dispatch, the log and the conclusion through this port. The
shapes are the ones [§
2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)
refuses one key over: a dispatch with inputs, a listing keyed on a commit, a log retrieval and a
gate on a run are each a host kind's shape rather than a universal.

**The kind is a second key inside the host block.** A port's kind set carries the word for
*addresses nothing*, and `host.kind: none` would be a project with no code host — which `repo`,
`checks` and `landing` each contradict by being required of every project. So `host.kind` says who
holds the code and `host.runs.kind` says who can be asked about a run, and § 29 states the pair
with `checks: []` that is legitimate in both directions.

What the implementation holds, and the suite beside it is where each can fail:

- **Every operation but the dispatch, the re-run and the cancel writes nothing**
  ([§ 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)),
  asserted over the calls a read actually made: every host call declares whether it writes, and the
  listing, the conclusion, the log and the wait for a merge are held to making none that does. The
  dispatch is asserted to be one that does, so the relation is held in both directions.
- **An empty step list is *unavailable* and never zero.** The host answers with no job list for a
  run it has not expanded and with a job carrying no step list at all, and zero executed steps is
  § 2's never-started reading. Both shapes come back with the reading withheld and precondition 3
  named, and each is planted beside an assertion that the never-started reading is **not** what
  came back.
- **A check that shares a job is read off its own step, and one that did not run is never green.**
  The host calls a job green over a skipped step. The suite plants a green job holding a skipped, a
  cancelled and a missing check, two failures in one job, a setup step that failed and a job that
  never got a machine: each check comes back by name with its reason,
  in the run's `checks` and in `settle`'s `failed` or `not_run`.
- **A check the change's paths leave out is named apart, in `left_out`.** The suite plants a
  workflow and a step kept off a change: neither is missing, green nor not run, a step the paths
  select and the host skipped is still not run, and one left out that ran is read as any other.
- **A run the host has not concluded is precondition 4 and not a reading either**, and asked to
  wait the operation reads the run again on a fixed schedule, within § 29's request budget, and
  never in the host's own watching client. The suite asserts that no watch is asked of the client,
  that each pass is paced at the stated interval, and that a wait that runs out says so.
- **A refusal for a rate limit is read whatever the exit**, off the host's own refusal and never a
  body, and is the port's throttled failure carrying the wait the refusal names. The suite plants
  the refusal one level under the transport: a pass's read refused twice is paused out twice inside
  the bound, each pause straight after its refusal, and a throttle standing at the bound ends
  `throttled` rather than `timed_out`.
- **A wait for a merge ends as what the host reported, and never as merged on anything less.** The
  suite plants a change merged on a later pass, one closed unmerged, one never merged, a throttle,
  reads that fail and recover, reads that keep failing, and a body stating no merged flag. It holds
  each end, the pace, the bound and the count of reads. It also compares § 29's budget row with the
  code's own figures, and reads that § The loop's subsection names the operation: each comparison
  is first shown a planted copy that must fail.
- **A supersession is read only where the project states a group.** § 2 makes an absent
  `host.runner.supersedes` a statement, so the implementation asks nothing there — asserted on the
  *call* and not only on the reading.
- **The host's conclusion word does not leave the implementation.** One word arrives on several of
  § 2's five readings, so the facts are read here and the reading comes from
  [the one consumer](27-the-hosts-own-runs-read-by-one-consumer.md#the-hosts-own-runs-read-by-one-consumer); the suite asserts the word appears nowhere in what a caller is handed.
- **A run somebody cancelled is told from one over its time limit.** The host gives both the same
  word, so the step that was cancelled after it had started and the host's notes on the job are read
  beside it. The suite plants the answers of a cancelled run, a run over its limit, a run cancelled
  in the queue, and notes that could not be read, which leave the run failed.
- **A cancel is made only on a commit that conflicts with its base, and only on this session's own
  runs**, by
  [§ 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#a-cancel-carries-no-go-and-what-holds-it).
  The suite plants a branch with a run of each kind — of the commit, of one before it, of
  the fix, of a workflow no check states, of a deploy, and one that has ended — and holds which were
  asked for. Each refusal is held to have asked the host for nothing. `_commit_tree.py` answers
  which tree a commit is in and who holds it, and the check `Base conflict` plants the trees.
- **A wait ends on a conflict read by git, and an unread base ends nothing.** The suite moves the
  base during a wait, and holds that both waits end on the next pass and that the cancel is made
  once.
- **A log is a tail with both counts beside it**, because a cut log that did not say so reads as
  the whole of what a run printed. The ingestion step stays the caller's: a role handed pre-cleared
  text has no step of its own to report.
- **A dispatch is refused without an approval that names it** — the workflow, the ref and every
  input value — and every refusal is asserted to have started **nothing**. The refusal names what
  was missing and does not compose the sentence that would satisfy it. Whose approval that is, and
  why a dispatch that went through is no delivery, are
  [§ 29](../../plugins/mjolnir/config/schema/32-s29-the-hosts-run-operations.md#what-a-dispatch-delivered-and-whose-approval-the-go-is)'s.
- **A dispatch takes a branch or a tag and a listing takes a commit**, each refusing the other's
  form. That is this host's own shape: its dispatch endpoint rejects a commit, and precondition 2
  asks about a commit rather than about whatever a branch points at now.

**Forbidding, in the sweep**: no carrier — skill, command or hook — invokes the host client for a
run, in four shapes (the client's own run subcommand, a dispatch, a pull request's runs, and the
endpoint behind all three) and in both spellings (a command line, and a list of quoted words as an
interpreted carrier writes one). The client itself stays permitted, being how a pull request is
opened, read and merged, and the green side of that narrowing is asserted: three plants that must
stay green and that redden where the grammar is widened to the client alone, and one for a script a
carrier calls, which reddens where the scope is widened instead.

What it deliberately does not check:

- **That any of it reaches the host.** Every case answers through the transport the implementation
  names, so no suite here establishes that a dispatch lands, that a run listing's filter is the one
  the host honours, or that a log comes back for a run still in progress. That half is driven by
  hand and recorded on the work item.
- **The client reached through an indirection.** The sweep's arms are anchored at the client's own
  name, so an alias the carrier set earlier and the client's name held in a variable are each one
  step out of reach: a grammar chasing either would be reading the shell rather than the call, the
  false-positive direction this sweep may not err in.
- **A role naming the forbidden call in order to forbid it.** That reddens, the one false positive
  this check has, so the roles describe the call rather than quoting it. An exemption keyed on a
  marker in the same line would be a hole in the shape most likely to be written by somebody arguing
  for the call.
- **Which dispatches reach a live target.** Every dispatch carries an approval here, the strict
  reading, and nothing here narrows it to a live target alone. Which targets are live is configured
  and never inferred from a name.
- **A go replayed against a byte-identical dispatch.** The workflow, the ref and the inputs are the
  whole of what either side can name, so two dispatches identical in all three are one dispatch to
  this rail, a limit § 29 states.
- **A supersession group keyed on anything but the workflow and the commit.** The concurrency
  expression lives in the workflow file and the host publishes no *retired by* field. A supersession
  this misses reads as never-started rather than as green — the wrong remedy, and not coverage.
- **Which of the host's two records a reader is looking at.** The host can report a run `completed`
  with its conclusion set while the job behind it is still `in_progress` with none, and the pull
  request's own check view, which reads that second record, then shows the check pending for the
  same commit. The operation answers about the **run**, § 2's preconditions being about one, and it
  reconciles nothing: whether a change may merge is the host's own merge state, which the finishing
  role reads separately, so a consumer told green here and refused by the host is meeting that lag
  rather than a disagreement.
