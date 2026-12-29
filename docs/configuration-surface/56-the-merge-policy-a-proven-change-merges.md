## The merge policy: a proven change merges unasked, under a record

Before this, every merge waited on the person's ask, and the one setting the surface admitted in its
place, `merge.mode: auto_when_proven`, resolved to the ask and was reported. The person's ruling of
2026-11-30 was that auto-merge be available as a setting, with the old behaviour as the default. The
surveyed implementations all ship it off by default (agent-CI-Infra/bot#1175,
serhii-lyzun/ai-code-review#20, CodyTVWeber/Public-AI#3). Low-risk lanes are classified by fixed
rules, and an agent never approves its own change (the First AI Movers enterprise guide). A host
counts a bot's review as a review, so the separation has to be held outside it (Cycles, *When coding
agents press merge*). The rule is
[`schema.md § 49`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes).

- **The end-to-end runs are the ones already kept per criterion**, at
  [`schema.md § 49 → The end-to-end reading`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-end-to-end-reading-and-when-a-reading-does-not-apply).
  The tie between a criterion and its scenarios already keeps each run with its commit, exit status
  and executed count, so a second record would have been a second answer. Every criterion is held,
  and not only those of a change touching a judged tree: nobody is asked, so a criterion no scenario
  reaches has to say so. The record gained the place a run was made, which is printed and not
  judged, since which places are acceptable is a separate decision.
- **A reading that does not apply is said, not passed**, at the same section. A project with no
  end-to-end suite, or no tier, would otherwise get a record that reads as if the check had run.
- **Tiers are a limit a project may add, as deterministic rules over what the host lists**, at
  [`schema.md § 49`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes).
  Paths, lines changed and lines deleted, read from the change's file list, and nothing judged. A
  renamed file's old path is held to the tier too, since a rename out of a guarded directory is a
  change to that directory. The bounds are spelled `max_changed_lines` and `max_deleted_lines`
  rather than `max_lines`, which § 30 already marks as procedure and the reader refuses as a leaf
  anywhere in a configuration.
- **Every reading is taken, then the fall-back names them all**, at
  [`schema.md § 49 → What the policy reads`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#what-the-policy-reads).
  A policy that stopped at the first reading that did not admit would ask the person with one reason
  where there were three, which is the gate's rule of running whole arriving at the merge.
- **The critic's separation is read off the harness, not off the findings**, at
  [`schema.md § 49 → The critic is not the implementing session`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-critic-is-not-the-implementing-session).
  The findings file is written by the dispatching role, which is often the implementing session, so
  nothing in it can say a critic wrote it. The harness reports each subagent's end to a
  `SubagentStop` hook with the agent's id and type. That record is written by the harness's event,
  not by the session, which is the only independence a guard here can read. An id alone was not
  enough: the review of this change reproduced that a diff critic's id, or findings the session
  wrote under a real critic's id, passed the reading. So the record also carries the use and a
  digest of the findings the critic ended on, and the QA pass has to match both. ⚠️ That the
  payload carries the id and the type is the harness's documentation, which of the payload's last
  answer and the agent's transcript carries the answer is unmeasured, and no live run here has shown
  either.
- **Each QA pass the bundle rests on is held to its own agent's record**, at the same section. A
  bundle can rest on several passes, each taken at its own commit
  ([§ 48](../../plugins/mjolnir/config/schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md#the-qa-critics-pass)),
  so holding the newest alone would admit any other one the session wrote itself.
- **Unmeasured is not zero, and unreported is not green**, at the same section. The host lists a
  binary file, and a rename whose content changed, as no line changed, so a line bound would have
  admitted either at any size, and nothing in the listing tells a pure rename from them; and a
  workflow `host.checks` states that the head does not report was a subset of the gate passing for
  the whole of it. Both fall back to the ask, at the cost of asking about a path-filtered workflow
  that legitimately did not run.
- **The record names the policy and is held more narrowly than a person's**, at
  [`schema.md § 49 → The record the policy writes`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-record-the-policy-writes)
  and
  [`schema.md § 7 → What a hook refuses`](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads).
  The guard reads one merge-ask record either way, which is what keeps #300's closing of every
  unguarded route intact. A policy record is allowed only where the project states the setting,
  only naming a bundle digest, and only at its exact head, and the record command refuses the
  policy's name so a session cannot type one.
- **The carrier writes nothing it did not read, and decides nothing about the tiers**, at
  [`schema.md § 49 → What the policy's carrier holds`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#what-the-policys-carrier-holds-and-what-it-never-decides).
  `decide` and `admit` are two subcommands rather than one so that a person can see what the policy
  would do before a setting is stated, with nothing written. The hook that records a critic's ending
  never stops a subagent, since a hook failing there would stop work over a record no role has asked
  for yet.
- **A type check is read from the run of its workflow, and the gate being green is not enough**, at
  [`schema.md § 49 → What the policy reads`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#what-the-policy-reads).
  Every project whose code is checked for types carries the check on its done list, and the policy
  accepted no such list, so it admitted nothing there. The gate counts a skipped run as not failed.
  A type check that was skipped looked at no code, so it has to have ended in success. A run ends
  green with a skipped job in it, so the job is read and not the run's own conclusion.
- **A job a later run of the same event ran again is judged by the later one**, at the same section.
  An edit of the description starts a workflow again at the same commit, and the host keeps listing
  the run it replaced, so one early red held a change back for good. The event has to be the same,
  because a push and a change can check out different code. A change's own event and a review of it
  check out the same code, so they count as one. That such a workflow's newest run read the
  description as it stands is the merge guard's own reading, used a second time.
- **A criterion no run showed goes to the person**, at
  [`schema.md § 49 → The end-to-end reading`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#the-end-to-end-reading-and-when-a-reading-does-not-apply).
  The bundle holds with such a criterion in it, because a person who reads the section sees the
  reason. Under the policy nobody reads it, so the reason would have stood for the proof.
- **A change to the settings the policy judges by is never admitted by it**, at
  [`schema.md § 49 → What the policy reads`](../../plugins/mjolnir/config/schema/52-s49-a-merge-a-projects-policy-admits-and-the.md#what-the-policy-reads).
  The configuration is read from the change's own tree, so a change could shorten its done list, or
  state that the project has no end-to-end suite, and be judged by what it had just written. The
  settings that switch a reading on, or say what it asks for, are compared for the same reason. The
  comparison is with the base as it stands and not only with the commit the branch was cut from, or
  a branch cut while the setting was on would go on merging after a person took it back.
- **A change to a guarded file is never admitted either**, at the same section. The scripts that
  decide a merge are files like any other in a repository that builds them, and a change that
  loosened one would have been judged by the loosened reading in every change after it. The list is
  the one the project states for its radius, so nothing new is asked of it.

### What this does not establish

No reading has been taken against a real change, and no `SubagentStop` record has been written by a
live critic's dispatch: the carrier's suite plants a host and a store. The end-to-end reading was
taken over runs the suite made itself in a scratch repository, never a project's own. Whether
the harness hands the dispatching role the same agent id it reports to the hook is the first live
dispatch's to show. The diff critic's and the test critics' passes are not read; only the QA pass
over the bundle is held to having been a critic's. A `done:` check a person answers, or a gate
whose verdict is local, means the policy admits nothing, by design rather than by omission.
