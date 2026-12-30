# The configuration surface

The surface is the parts below, read in this order. Each entry names the part's heading, its file
and the subsections it holds; a citation names the part's file and a heading within it.

- The configuration surface, read first
  [00-the-configuration-surface.md](schema/00-the-configuration-surface.md)
- What the procedure models, and what it only names and calls
  [01-what-the-procedure-models-and-what-it.md](schema/01-what-the-procedure-models-and-what-it.md)
- The file itself
  [02-the-file-itself.md](schema/02-the-file-itself.md)
  - A key the surface declares nowhere
- The loop
  [03-the-loop.md](schema/03-the-loop.md)
  - What carries the item forward, and where it stops to ask
  - Nothing is deferred
  - What holds found work to its item
  - A design question is asked before the first edit, and never after it
  - A choice that is easy to undo is taken and listed, never asked
  - A design question carries an option rejecting every proposal, and a closed question none
  - A question that can end the work is put alone, and before the rest
  - An artifact states what is true now
  - A comment in code is written where somebody asked for it or a tool reads it
  - A figure computed from the repository's own files is read when wanted, never kept
  - What an acceptance condition is written as
  - What earns a test, and what makes its red believable
- 1. Roots
  [04-s1-roots.md](schema/04-s1-roots.md)
  - A project's code is not always one repository
  - A command root is not a code root
  - The skills root is where the role runs
  - The surface is resolved beside the configuration
- 2. Code host
  [05-s2-code-host.md](schema/05-s2-code-host.md)
  - What a trigger states: the event, the types of it, and the ref
  - What a check watches, and the change that starts only some of them
  - A check red on the base, and the merges it holds
  - A workflow whose jobs mirror more than one command
  - Several checks in one job, each a named step
  - A command that runs other commands, and the parts its run answers for
  - The two senses a path filter states, and why they are one key
  - Where the host's jobs run
  - Reading a run's answer, and what a failure is
  - A check run and a wait for one are started in the background
  - A branch in conflict with its base, and what its session does
  - How a pull request lands
  - A release page on the host
  - Which way history moves between an item branch and its base
  - What a pull request title opens with
  - The facet against the host's own definitions
- 3. Tracker port
  [06-s3-tracker-port.md](schema/06-s3-tracker-port.md)
  - What each kind's block carries
  - The operations, and what an absent capability does
  - What a search covers, and what it says it did not
  - A field a configuration names, and the one name that serves every operation
  - An item's comments, and what an unread one is
  - What a merge closes, and the comparison that holds it
  - Who declares a capability
  - The trackerless adapter, and a kind with no implementation
  - A write forbidden by policy rather than by capability
  - A duplicate is folded into the item, never a second item filed
  - A body is replaced only where it is still the one that was read
  - An edge is a relation, and a body keeps the reasoning about it
  - What a blocked item needs, read before its blocker is related and before it starts
  - A relation that blocks nothing
- 4. Work-item facets
  [07-s4-work-item-facets.md](schema/07-s4-work-item-facets.md)
  - 4.1 Type
  - 4.2 Status — an ordered set of `(name, role, writer)`
  - An item answered with no change
  - A status workflow that differs by item type
  - 4.3 Estimate
  - 4.4 Template
  - 4.5 Due date
  - 4.6 Priority
  - 4.7 Code root
  - 4.8 Grouping — what a set of items is planned into
  - 4.9 Classification — the closed set of labels an item is filed under
- 5. Readiness gate — an ordered predicate list
  [08-s5-readiness-gate--an-ordered-predicate.md](schema/08-s5-readiness-gate--an-ordered-predicate.md)
  - The mark that says an item is not ready, and the two roles that read it
  - A label that yields once its grouping is exhausted
  - An item filed with its questions open
- 6. Commit behaviour
  [09-s6-commit-behaviour.md](schema/09-s6-commit-behaviour.md)
  - What staging is per, and the two rules that hold regardless
  - What a commit may contain on a given branch
  - Authorship is procedure, not configuration
  - The rail under the authorship rule, and the three halves it cannot reach
  - The pull request title and body
- 7. Carrier
  [10-s7-carrier.md](schema/10-s7-carrier.md)
  - An item a project routes to a carrier of its own
  - An item routed to the person
  - Invocation
  - A hook in a project that states no configuration
  - What a hook can establish about the role it is running under
  - What a hook refuses, and the record it reads
  - Every route to a merge is held to the one record
  - Which way a branch's history moves, held at the call
  - A merge into an item's branch, and an agent that writes, held while it conflicts
  - A commit in the shared checkout with no claim, held at the call
  - A commit in a worktree made by hand, with no claim recorded for it
  - An item created by hand, outside the filing role, held at the call
  - A change opened outside the finishing role's command, held at the call
  - What a change's tests have shown before it is opened
  - A merge made outside the finishing role's command, held at the call
  - A push whose checks have not passed here, held at the call
  - A done check a person answers holds the merge before the ask does
  - The newest run of a body-reading gate holds the merge beside the done checks
  - A rules file's split that lost text holds the merge
  - A merge put to the person at the prompt, and the record it leaves
  - Which direction a guard fails in
  - A lease on an exclusive resource, and the exit paths that release it
  - A resource several projects share, and the one count they hold it to
  - A branch that has fallen behind its base, and the two points it is reported at
  - What every role does before it acts, and how it reports
- 8. Language, register, audience — per artifact, not per project
  [11-s8-language-register-audience--per-artifact.md](schema/11-s8-language-register-audience--per-artifact.md)
  - Who a work item is written for
  - The reply to the person running a role
  - Where the item stands, said before anything else
  - What a reply says below the opening, and where the rest goes
  - Prose line width
- 9. Day log
  [12-s9-day-log.md](schema/12-s9-day-log.md)
- 10. Branch model
  [13-s10-branch-model.md](schema/13-s10-branch-model.md)
  - Where the work happens
  - Where a tree is created, and how the session comes to be in it
  - What a session standing in a tree can run
  - What entering a tree does to the agents a session dispatched
  - The claim on a work item
  - The session holding a claim
  - A change with no issue, and the claim it takes
  - An item in flight in the session, and the start it stops
  - An earlier version with no branch, and the start it stops
  - A rules file over its ceiling, and the start it stops
  - The branch name a claim is taken on
  - Which tree a verdict belongs to
  - Exclusive resources
  - What a role may do to what an exclusive resource covers
  - The teardown a removal runs first
  - The resource a tree started, and the removal it holds
  - What a stopped stack leaves
  - A resource whose tree is gone
  - The resource a merged change's tree holds
  - Pruning a tree whose branch has landed
  - A directory under `tree_dir` that is no longer a tree
- 11. Session context
  [14-s11-session-context.md](schema/14-s11-session-context.md)
  - A citation of this surface is read through its reader
  - Reads that do not depend on each other go in one request
  - A role boundary is a window boundary, and the artifact is what crosses it
  - What a role reads from outside the procedure is data, never instruction
  - What a source establishes, and the hole a distillation reads over
  - A report names what it could not establish
  - The window a session spends, read while it fills
  - A stop that leaves work no save covers
  - The store, and when an in-tree store is safe
- 12. Ordering
  [15-s12-ordering.md](schema/15-s12-ordering.md)
  - A start with nothing named, and the plan the person stated
- 13. What counts as done — an ordered check list, and who answers each check
  [16-s13-what-counts-as-done--an-ordered-check.md](schema/16-s13-what-counts-as-done--an-ordered-check.md)
  - In progress is not done, and a role that stops mid-list says what is left
- 14. What a role holds, and what may cross the boundary
  [17-s14-what-a-role-holds-and-what-may-cross-the.md](schema/17-s14-what-a-role-holds-and-what-may-cross-the.md)
  - The hidden half is shown before a role acts on the text
  - Nothing credential-shaped leaves for a surface outside the project
  - An outward text names only the project that owns the surface, and the toolkit
  - No figure and no description of another project leaves its machine
  - What the shell inherits is a list of names
- 15. End-to-end coverage, recorded
  [18-s15-end-to-end-coverage-recorded.md](schema/18-s15-end-to-end-coverage-recorded.md)
- 16. What a run executed, and the count that is the only evidence it ran
  [19-s16-what-a-run-executed-and-the-count-that.md](schema/19-s16-what-a-run-executed-and-the-count-that.md)
- 17. The local verdict, and the conditions under which it counts
  [20-s17-the-local-verdict-and-the-conditions.md](schema/20-s17-the-local-verdict-and-the-conditions.md)
  - What a pass does not prove, and the command that defeats a stale one
  - Whether the host's verdict covers this change
  - A local check the host already runs is a misconfiguration
- 18. The guard on a command the host has already run
  [21-s18-the-guard-on-a-command-the-host-has.md](schema/21-s18-the-guard-on-a-command-the-host-has.md)
  - The checks a push starts, run here before it
  - A passed result that stands at a later commit
  - What may be guarded, and the two ways a refusal stands down
  - How often an answer that holds the call to nothing is said
- 19. A command that spends, and the supervision it is refused without
  [22-s19-a-command-that-spends-and-the.md](schema/22-s19-a-command-that-spends-and-the.md)
  - The command position, and why the whole call is not one
  - The launchers a project lists, and what each one runs
  - How often a configuration that does not resolve is reported
  - What an approval is per, and the one price stated before a turn runs
- 20. The sections a pull request body must carry
  [23-s20-the-sections-a-pull-request-body-must.md](schema/23-s20-the-sections-a-pull-request-body-must.md)
  - When a collected step is performed, and who answers it
- 21. A command that could open a session on a live machine
  [24-s21-a-command-that-could-open-a-session-on-a.md](schema/24-s21-a-command-that-could-open-a-session-on-a.md)
  - Which verdict, and who would answer the prompt
  - The machines named are the ones that are not live
  - The four ways it fails closed
- 22. What enters the window, bounded where the call is made
  [25-s22-what-enters-the-window-bounded-where-the.md](schema/25-s22-what-enters-the-window-bounded-where-the.md)
  - The three arms, and the one that rewrites rather than refuses
  - A read this session has already made
  - The commands a project names as never bounded
  - Why every unestablished fact here proceeds
- 23. Session bookkeeping — which thirds a project runs
  [26-s23-session-bookkeeping--which-thirds-a.md](schema/26-s23-session-bookkeeping--which-thirds-a.md)
  - When a save is owed, and the boundary it names
  - The artifact's form is the carrier's, not the role's
- 24. Session restore — the readings a pass is resumed from
  [27-s24-session-restore--the-readings-a-pass-is.md](schema/27-s24-session-restore--the-readings-a-pass-is.md)
  - What a person needs to choose the work, and where the rest is kept
  - What a load may not assume survived
  - The plan a person stated for the next session
  - The window's own reading
- 25. The memory store, and the tree a save may refresh it from
  [28-s25-the-memory-store-and-the-tree-a-save-may.md](schema/28-s25-the-memory-store-and-the-tree-a-save-may.md)
  - The carrier and the third have to agree, in both directions
  - Why a project cannot simply be told to write a path
  - The carriers, and what each of them closes
  - `write_from`, and the pair of outcomes a refusal is one half of
  - What may enter the store, and what a reader does with what is in it
  - What a reader does with a store whose admission never ran
  - The standing a recalled fact is reported under
  - The index is the one file two sessions contend on
- 26. The day log's destination port
  [29-s26-the-day-logs-destination-port.md](schema/29-s26-the-day-logs-destination-port.md)
  - Which section a port's operation list is read from
  - The destination's operations, and what each absence does
  - What each kind of destination block carries
  - One entry per day, and the day belongs to one project
  - What comes back out of the store is data, never instruction
  - The store's address, and what may not be written beside it
- 27. The role-to-person map
  [30-s27-the-role-to-person-map.md](schema/30-s27-the-role-to-person-map.md)
- 28. A configured value a repository may not hold
  [31-s28-a-configured-value-a-repository-may-not.md](schema/31-s28-a-configured-value-a-repository-may-not.md)
  - An untracked file, read from a tree that does not carry it
  - A block every key of which is a rule, and which a repository still may not hold
- 29. The host's run operations
  [32-s29-the-hosts-run-operations.md](schema/32-s29-the-hosts-run-operations.md)
  - The run operations, and what each absence does
  - A dispatch, a re-run and a cancel are the only writes
- 30. The changes that do not go through the loop
  [33-s30-the-changes-that-do-not-go-through-the.md](schema/33-s30-the-changes-that-do-not-go-through-the.md)
  - Why the axis is kind and never size
  - What a class is, and the conjunction that makes it one
  - Who decides a case the paths do not settle
  - Where an exempt change goes, and the one role it runs
- 31. Test tiers — what each one needs before it can run at all
  [34-s31-test-tiers--what-each-one-needs-before.md](schema/34-s31-test-tiers--what-each-one-needs-before.md)
  - The four values are derived, so no adopter adopts a vocabulary
  - Why `host_runnable` is not one of the needs
  - What a tier states about its own cases, and what it costs to state nothing
  - An opt-in tier is never started without being asked for
  - Which target a tier is refused against
  - How a need is established before a suite is launched
  - The tests a session runs on its own machine
  - The end-to-end scenarios a change runs before it is opened
  - How many scenarios run, by how much the change can break
  - Where a tier's verdict comes from, and the tier that has none
- 32. A status that moves backwards
  [35-s32-a-status-that-moves-backwards.md](schema/35-s32-a-status-that-moves-backwards.md)
- 33. The deploy targets, and what reaching one invokes
  [36-s33-the-deploy-targets-and-what-reaching-one.md](schema/36-s33-the-deploy-targets-and-what-reaching-one.md)
  - Which target, and what makes one live
  - The three shapes a target is reached by
  - A choice made for one run, and how its value reaches the target
  - What runs before the target is confirmed, and what it may not do
  - What the tree must be, for the deploy and for the advance
  - The batch, and the two ways of assembling one that are wrong
  - What the batch command is handed, and what its answer is matched against
  - What a deploy verifies, and what it reports
  - A run put in the background, and what is handed over while it runs
  - What an advance requires, and what holds it
  - Several targets in one run, and the one advance they share
  - What runs after a verified deploy, and what a failed step leaves standing
  - A check's figures, and the bound that lets one decide anything
  - Publishing a grouping, and the precondition that holds the whole target
  - The grouping value a target's commands are handed
  - What a change in the batch owes this target, and where the step falls
  - Which repository a target's act happens in
- 34. The files that carry a version, and what cutting a release writes
  [37-s34-the-files-that-carry-a-version-and-what.md](schema/37-s34-the-files-that-carry-a-version-and-what.md)
  - The files a version is written in, and the two kinds of edit
  - The development version a cut is followed by
  - A version kept on a branch of its own, and its fixes brought back
  - The changelog CI owns, which inverts the role
  - A release announced to a visitor
  - What a release publishes, and what this section does not carry
- 35. The live data step a deploy performs, and the rails it is performed under
  [38-s35-the-live-data-step-a-deploy-performs-and.md](schema/38-s35-the-live-data-step-a-deploy-performs-and.md)
  - The backup is verified by a command, and never by the artifact it wrote
  - A step that takes no backup, and the go that says so
  - A rehearsal the project may not have, and what reading it is for
  - A preview of the pending writes, which is never a rehearsal
  - A preview that establishes nothing is pending, and the go that is then not asked
  - Who performs the apply, and the go that is never the command's own prompt
  - Where the step falls against the invocation, which the go names
  - A side chosen for one run, and the go that names it
  - Several steps on one target, and the side each phase falls on
  - A record of the store's state is never rewritten
  - The ordering, and what the role reports
- 36. A skill that is no leg of the loop, and why none is carried here
  [39-s36-a-skill-that-is-no-leg-of-the-loop-and.md](schema/39-s36-a-skill-that-is-no-leg-of-the-loop-and.md)
  - Why a utility has no home on this surface, from either direction
  - Where a duplicated utility goes instead
  - A project that writes its own specification routes to a carrier of its own
- 37. The projects a billing period is assembled from
  [40-s37-the-projects-a-billing-period-is.md](schema/40-s37-the-projects-a-billing-period-is.md)
  - What the list names, and what resolves each entry
  - What this role may not do, and the rule it would otherwise contradict
  - Every figure names the entry it came from
  - The rate, and what this surface holds about a client
  - The two item shapes, and where a deliverable line comes from
- 38. The documents a project holds to a checkable property
  [41-s38-the-documents-a-project-holds-to-a.md](schema/41-s38-the-documents-a-project-holds-to-a.md)
  - The three kinds of check, and the one that is admitted with a warning
  - Which documents a forbidding entry holds
  - The two edges, and which of them is enforced
  - The property a renderer reads differently from its author
  - A link resolves to something the repository holds
  - A box diagram's edges, held where a project turns the check on
  - A document's size, held against a budget the configuration states
  - The rules files every session is handed whole
  - A rules file over its ceiling, and the split that brings it back
  - A run of words two documents share, reported and never held
  - Every check carries a violation it reddens on
  - What a red says, and what stays in a project's own script
  - `carrier: none`, and the configurations this key refuses
- 39. The specification corpus, and which copy of it governs
  [42-s39-the-specification-corpus-and-which-copy.md](schema/42-s39-the-specification-corpus-and-which-copy.md)
  - Which copy governs, and why the working tree is never it
  - The ref is the grouping's, and this facet declares none
  - The fallback is correct, and it is the one thing here that must be said out loud
  - `load_bearing`, and what the rest of the corpus is for
  - The roles that read it while the work is done, and what narrows their read
  - `carrier: none`, and the two answers it must not collapse into one
- 40. The record a project's ordering is kept in, and what brings one into existence
  [43-s40-the-record-a-projects-ordering-is-kept.md](schema/43-s40-the-record-a-projects-ordering-is-kept.md)
  - The two carriers, and the one thing neither of them is
  - The order between groupings, and what a pass over them reports
  - The one directory, why it is marked, and what is not a key here
  - A directory that outlives a checkout, and the two ways one goes missing
  - An ordering that does not exist yet, and the one act that is the person's
  - A new grouping, and the place recorded before it is open
  - What a pass may not do, whatever the carrier
- 41. What a deployed item is judged against, and the readings a person is handed
  [44-s41-what-a-deployed-item-is-judged-against.md](schema/44-s41-what-a-deployed-item-is-judged-against.md)
  - Its own role, and the two grounds that rule it apart from the reviewing one
  - What the criteria are read from, and the four buckets one falls in
  - `identity`, and the two readings of a deployed commit that are wrong
  - `baseline`, and what the comparison is for
  - `breakpoints`, and why it is surface rather than a list the role is handed
  - `browser`, and how a screenshot reaches a gated target
  - `smoke` and `rounds`, and what a check of a deploy reads
  - What the role records, and what it may not record
  - The machine half is launched elsewhere, and the handover is what is left
  - A criterion only a deploy target can answer, and what holds it past the merge
  - What a failing criterion does, and the step this facet does not invent
  - `carrier: none`, and the two shapes of that absence
- 42. Whether the work is already built, and where a role asks
  [45-s42-whether-the-work-is-already-built-and.md](schema/45-s42-whether-the-work-is-already-built-and.md)
  - The three points, and what each one reads
  - The finding, and what it has to carry
  - What a finding does, and what it never does
  - A closed item whose work is absent
  - The carrier, and what it holds
- 43. The person's go on the approach, before the first edit
  [46-s43-the-persons-go-on-the-approach-before.md](schema/46-s43-the-persons-go-on-the-approach-before.md)
  - The ask, and what it carries
  - The record, and what the leg reads before it writes
  - What the carrier holds, and what it never decides
- 44. The criteria ledger, and the evidence each criterion is read from
  [47-s44-the-criteria-ledger-and-the-evidence.md](schema/47-s44-the-criteria-ledger-and-the-evidence.md)
  - What the ledger holds
  - The form a criterion is read in
  - Evidence, and the state of the tree it is bound to
  - Evidence held at a later commit, and what its inputs are
  - The test a criterion is read by, and the context that writes it
  - The iteration count, kept outside every window
  - Where it is kept
  - What the ledger's carrier holds, and what it never decides
- 45. The critic, and the reader that judges work it did not write
  [48-s45-the-critic-and-the-reader-that-judges.md](schema/48-s45-the-critic-and-the-reader-that-judges.md)
  - The four uses
  - Read-only by its tool list, never by an instruction
  - A critic's report is kept as it is handed back
  - A sample of cases, judged for the review
  - A critic critiques and never fixes
  - A finding counts only where it was reproduced
  - How many critics run
  - The areas several critics answer for
  - What the critic's carrier holds, and what it never decides
- 46. The settings a verified loop reads, and the default each one keeps
  [49-s46-the-settings-a-verified-loop-reads-and.md](schema/49-s46-the-settings-a-verified-loop-reads-and.md)
- 47. An item's research, and the read-only workers it may be handed to
  [50-s47-an-items-research-and-the-read-only.md](schema/50-s47-an-items-research-and-the-read-only.md)
  - When workers run, and how many
  - A worker writes nothing, and what holds it to that
  - What a brief carries
  - The plan, then the research, then the implementation plan
  - The design stage, and its order
  - The test plan, and the scenarios written before the first edit
  - A kept test plan and a written scenario change only on the person's go
  - A correction to the item's own text
  - A deeper round, after every proposal is rejected
  - The implementing leg starts from the documents
  - What the research carrier holds, and what it never decides
- 48. The QA reading, and the evidence bundle a person is handed
  [51-s48-the-qa-reading-and-the-evidence-bundle-a.md](schema/51-s48-the-qa-reading-and-the-evidence-bundle-a.md)
  - What a reading is
  - One run for the ledger and the reading
  - Nothing is driven against a live environment
  - The QA critic's pass
  - Where the bundle is kept
  - The section the change's body carries, and the merge ask it holds
  - What the QA carrier holds, and what it never decides
- 49. A merge a project's policy admits, and the record it writes
  [52-s49-a-merge-a-projects-policy-admits-and-the.md](schema/52-s49-a-merge-a-projects-policy-admits-and-the.md)
  - What the policy reads
  - The end-to-end reading, and when a reading does not apply
  - The critic is not the implementing session
  - The record the policy writes
  - What the policy's carrier holds, and what it never decides
- 50. An item's legs run as one pipeline, and the session that owns it
  [53-s50-an-items-legs-run-as-one-pipeline-and.md](schema/53-s50-an-items-legs-run-as-one-pipeline-and.md)
  - When it runs, and through what
  - Where the workflow ships, and what runs it
  - The stages, and the leg that carries each
  - What a leg holds, and what is dispatched for it
  - The goal, and the returns
  - Several attempts, and what grades them
  - What the hooks see from inside a leg
  - The records a run leaves
  - What the pipeline carrier holds, and what it never decides
- 51. A grouping's contract, and the run that takes its items as a set
  [54-s51-a-groupings-contract-and-the-run-that.md](schema/54-s51-a-groupings-contract-and-the-run-that.md)
  - The settings, and a project stating none
  - The grouping's contract, agreed before its items are filed
  - The run, a chain of workflows split at every ask
  - The grouping's QA
  - What stays the person's
  - What the milestone carrier holds, and what it never decides
- 52. Whether a request fits the project's design, judged before it is filed
  [55-s52-whether-a-request-fits-the-projects.md](schema/55-s52-whether-a-request-fits-the-projects.md)
  - What the project states
  - The verdict, and what each one has to carry
  - What a verdict does, and what it never does
  - How it sits beside the three steps it extends
  - The fit carrier, and what it holds
- 53. The running change a person's verification is handed with
  [56-s53-the-running-change-a-persons.md](schema/56-s53-the-running-change-a-persons.md)
  - What the project states
  - The address a tree's stack answers on
  - A visual change, and the design it is read against
  - A value left to fill in, a value withheld, and a step run by another route
  - What the finishing role does with it
  - The running change as the role found it, and a step it cannot take
  - The running change a review drives its plan against
  - The try-it carrier, and what it holds
- 54. The static type check the code mjolnir runs is held to
  [57-s54-the-static-type-check-the-code-mjolnir.md](schema/57-s54-the-static-type-check-the-code-mjolnir.md)
  - The keys, and when the facet must be stated
  - The `done:` check that reads it
  - The baseline, and the ratchet that holds it
  - What setup proposes
  - The type-check carrier, and what it holds
  - The inventory of what a project runs
- 55. An item's criteria tied to the tests that exercise them
  [58-s55-an-items-criteria-tied-to-the-tests-that.md](schema/58-s55-an-items-criteria-tied-to-the-tests-that.md)
  - What a suite states to run the tests an item names
  - What a criterion names, and what refuses it
  - The run of exactly the named tests
  - What the person deciding the merge is shown
  - The record, and what the ties carrier holds
- 56. The runs a release takes at the head it releases
  [59-s56-the-runs-a-release-takes-at-the-head-it.md](schema/59-s56-the-runs-a-release-takes-at-the-head-it.md)
  - What a project states
  - The runs, and the launch they go through
  - What refuses the release
  - What the release runs carrier holds
- 57. The model and the reasoning effort a role runs at
  [60-s57-the-model-and-the-reasoning-effort-a.md](schema/60-s57-the-model-and-the-reasoning-effort-a.md)
  - The keys a level is stated with
  - A model is named by its family, and what `strongest` reads
  - A level follows what the change can break
  - What applies a level, place by place
  - What a role does with its level
  - What the levels carrier holds
- 58. The batch a person is asked to QA, and the verdict recorded per item
  [61-s58-the-batch-a-person-is-asked-to-qa-and.md](schema/61-s58-the-batch-a-person-is-asked-to-qa-and.md)
  - What the project states about a batch
  - What a batch is
  - The ask, made once
  - The verdict a person gives on each item
  - What a failed item becomes
  - The batch QA carrier, and what it never decides
- What the toolkit installs into a project, and what takes it out
  [62-what-the-toolkit-installs-into-a-project.md](schema/62-what-the-toolkit-installs-into-a-project.md)
- What a project is asked, and the one file the answers are written into
  [63-what-a-project-is-asked-and-the-one-file.md](schema/63-what-a-project-is-asked-and-the-one-file.md)
  - What a session starts with, shown beside the configuration
- Whether a project can adopt this procedure at all, and the check that answers it
  [64-whether-a-project-can-adopt-this.md](schema/64-whether-a-project-can-adopt-this.md)
  - Why this is carried where a utility is not
  - Every per-project value arrives on the invocation
  - Four facts, and the third value of the answer
  - Which carriers are classified, and where each classification lives
  - The word, and why it is not `readiness`
- 59. The practices a project's software is written to, collected, looked up and read against
  [65-s59-the-practices-a-projects-software-is.md](schema/65-s59-the-practices-a-projects-software-is.md)
  - What the project states about its practices
  - What a lookup sends, and what it may not
  - The practice note, and what it has to carry
  - Which entries of the record are read
  - What a looked-up practice leaves behind
  - What the reviewing leg reads for
  - A preference the person states up front, and where it goes
  - The form of an entry
  - A correction a person gives, and where it goes
  - The practices carrier, and what it holds
- What a project already holds that states the loop, and what adopting it does to that
  [66-what-a-project-already-holds-that-states.md](schema/66-what-a-project-already-holds-that-states.md)
  - Every ruling in those stores is classified, and the subject is the whole store
  - What each store owes, and why the two are mechanically different
  - The invocation changes, and the two surfaces move in opposite directions
- 60. The performance a project holds a change to
  [67-s60-the-performance-a-project-holds-a-change-to.md](schema/67-s60-the-performance-a-project-holds-a-change-to.md)
  - The keys of a target, and what is refused when they are read
  - How a target is measured, and what each reading does to the merge
  - A change that loosens a target says so in the merge ask
  - What setup and the adoption check say about it
  - The performance carrier, and what it holds
- 61. The review of what Mjolnir recorded
  [68-s61-the-review-of-what-mjolnir-recorded.md](schema/68-s61-the-review-of-what-mjolnir-recorded.md)
  - When a review is due, and when it is skipped
  - What becomes a finding
  - How a sample is drawn and judged
  - What each cause leads to
  - Whether a fix worked
  - The review's carrier, and what it holds
- 62. The documents that describe what a project does, kept true by the change that alters them
  [69-s62-the-documents-that-describe-what-a-project-does.md](schema/69-s62-the-documents-that-describe-what-a-project-does.md)
  - A document split into parts
  - The step, and what it answers
  - What the result is bound to
  - The review reads the documents again
  - What is refused while an answer is missing
  - What setup and the adoption check say about it
  - The carrier, and what it does not hold
- 63. The check and fix of a deploy, repeated until no defect is left
  [70-s63-the-check-and-fix-of-a-deploy.md](schema/70-s63-the-check-and-fix-of-a-deploy.md)
  - How a run starts, and what stops it before a round
  - One round, and which items it reads
  - The smoke test on a deployed target
  - What is a defect, and what is not
  - How a round ends
  - The one umbrella item
  - The fix, the new deploy and the go
  - How many rounds, and the question at the limit
  - The carrier, and what it does not hold
