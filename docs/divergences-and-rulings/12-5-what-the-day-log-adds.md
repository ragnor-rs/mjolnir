## 5. What the day log adds

None of it reverses a ruling; two items extend the surface.

- **Rounding has three positions, not two.** A log may round to **one decimal** rather than to a
  half hour at all, and a checker for it then has no grid to assert. So `round_to` and *whether the
  grid is enforced* are both configuration, with the enforcing assertion conditional on the first.
- **The exclusion list is configuration**, like the readiness predicates — see above.
- **Each fact is read from one place** — see `configuration-surface.md`.
- **The stream set is configurable.** Beside the common streams, the code host's own item and review
  activity can be a **fifth**, since review work may happen almost entirely on the host and leave no
  other trace. The host-activity stream is available only where the host has an API for it.
- **A repository may be unable to hold its own day-log role**: it sits in an outside organisation, a
  second person commits to it and the role reads private sources, or the role reads a private
  archive on the machine the log is kept on. A copy kept out of the repository is reviewed by
  nobody, so extraction is the route to a shared, reviewable procedure. The private half is
  configuration: [`schema § 9`](../../plugins/mjolnir/config/schema/12-s9-day-log.md#9-day-log)'s
  `evidence` block carries the chat names, archive and calendars. Which file each half lives in is
  [`schema §
  28`](../../plugins/mjolnir/config/schema/31-s28-a-configured-value-a-repository-may-not.md#28-a-configured-value-a-repository-may-not-hold)'s:
  a value through its `keys`, and — where a repository's own rules bar the facet itself rather than
  its values — the whole block through its `blocks`, which is ruling (60).
- **A project may be scoped to a repository and *not* to one person**, because somebody else commits
  to it. An author set in the script, every commit's author printed and nobody filtered, and a rule
  stated with nothing set are three answers to that one case. The filter belongs in the script and
  never in a subtraction by hand. Hence `attribute_to`. Its absent value is the hazard: with no
  author configured the script reads *every* commit as the log owner's, so a collaborator's commit
  anchors a block as the owner's work with nothing marking it.

### What running the script finds that reading it does not

Each of these can put the total wrong with no symptom of its own. The first is a safeguard: it moves
a total only where the sub-window's minutes fall outside its parent's idle cutoff.

- **A delegated sub-window writes a transcript of its own**, under the parent session's directory.
  The parent emits a tool call and then waits, so a reading confined to the
  top-level files can split a block that was never idle. The sub-window's own first record is a
  `user` record carrying the parent's instruction to it, so a naive reading would open a
  bookkeeping turn whenever that instruction began with a bookkeeping word and write the whole
  sub-window off. The reading is kept because it cannot be silently low.
- **Commits anchor blocks as well as appearing in the listing.** The streams are unioned into active
  time, so a commit that only appears in the listing leaves the total low. Work done outside a
  session — a hand-written fix, a rebase — leaves no other trace.
- **A checkout reached through a symlinked ancestor is refused as another project's.** Git reports
  a worktree by its resolved path and the harness names a transcript store after the working
  directory *as the session saw it*, so the two never meet and that tree's whole store is dropped.
- **A store is globbed from the configured root alone**, so a tree cut outside that prefix is never
  a candidate. Both of these lose minutes with no symptom but a low total. Under § 10's current
  placement, one level under the harness's own managed directory, trees sit inside the globbed
  prefix and lose nothing this way; the symlinked ancestor is unaffected.
- **A pattern can stop matching what the harness injects.** A role installed as a
  plugin injects its preamble at the plugin's path, which a `.claude/skills/` anchor
  cannot see; and a namespaced invocation changes the string. One store can carry both the bare and
  the namespaced form of the same role, so both are read.

### What a configuration can and cannot state about the day

Two projects may differ on every axis the day is measured by — the grid, the tie, whether the grid
is asserted, the exclusion set, the section shape, the register and the language — so each is
stated. A day in progress is not comparable: two runs on one can disagree, the later having more of
the day in it.

What a configuration could **not** state is a shorter list and all of it is one facet or one
open item:

- **A repository with two package roots and nothing at the top cannot state a command once.** Every
  `mirrors` in its facet carries the directory inline, which is #61 read from the other
  side: the key that would factor it out is the one that is open.
- **A runner block is all three of its keys or none**, and the account's capacity and a job's
  budget are facts about the account rather than about the repository — so a project whose
  jobs run on its own scale set may state no block, and the reader reports that rather than the
  default being read as the answer.
- **A role of the loop is work, never bookkeeping.** Filing, starting, finishing, reviewing,
  deploying, and the session summary, the billing
  report and the hours breakdown are the work, and only the two bookkeeping roles and this one are
  the upkeep. The deduction is about the carrier's name, so a project whose own list discounted one
  of the loop's roles reads a little longer days on the shared closed list.
