## The branch model, measured

[`schema.md § 10`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#10-branch-model) keeps
the rules of where a branch is cut, how a claim is read and what a sweep may remove. The reasons and
measurements behind them are here, each under the § 10 subsection it supports. A word in square
brackets replaces a reference that named a place in § 10 relative to itself.

### Where the work happens

For
[`§ 10 → Where the work happens`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#where-the-work-happens).

Two positions: a project that cuts trees can work in its shared checkout whenever that checkout is
free, or never do so, since work in it can switch the shared checkout off a branch another session
is mid-flight on.

### Where a tree is created, and how the session comes to be in it

For
[`§ 10 → Where a tree is created`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it).

- **The managed root.** A harness that moves a session's working directory holds that move to a
  location it manages — measured on `claude-code` 2.1.233, where the tool's own permission check
  answers *allow* for a path resolving under `<checkout>/.claude/worktrees/` and *ask* for every
  other path, and the ask is returned before any permission rule is read, so a project cannot
  clear it by configuring one.
- **The harness's own trees.** One level under it, not at its top, because the harness cuts its
  own trees there: a tree a harness cuts for a helper goes directly under the managed root —
  measured as the three per-agent trees of one review, cut there and outliving the merge — so a
  project whose own trees sat beside them would have no location that tells the two apart.
- **The anchor.** The managed root is anchored on the primary checkout, not on the tree a session
  stands in — measured by asking this harness to move a session already standing in a tree into a
  worktree under *that tree's* own `.claude/worktrees/`, which it refused by name, stating the
  primary checkout's directory as the only place it would switch into.
- **A helper process is not a session.** A run's own helpers inherit its working directory and
  outlive its use of the tree, so counting every process holding that directory keeps trees nobody
  is working in — measured as a keep-awake process the harness had started while the session was
  in its tree refusing that tree's cleanup after the session had left.
- **A helper's tree.** Measured on this repository 2026-10-20: three per-agent trees a review's
  verifiers were given were cut inside the checkout and outlived the merge with nothing reaping
  them. Reproduced in a throwaway repository, with a nested tree holding the item's branch, the
  branch-to-tree resolution a release reads answers with it: a finished helper's tree is removed
  as though it were the item's, and a live helper's instead demands the override [§ 10] reserves
  for breaking another session's work.
- **Nesting below the checkout.** Each direction was measured on the arm it breaks: the
  branch-to-tree resolution went blind to a live sibling's tree and refused every release of an
  unlanded claim, and the sweep [of § 10 → *Pruning a tree whose branch has landed*] read every
  work tree as a helper's and pruned nothing.

### What a session standing in a tree can run

For
[`§ 10 → What a session standing in a tree can run`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-session-standing-in-a-tree-can-run).

- **The corpus.** The refusals were read out of session transcripts, every one of them on a single
  harness build.
- **What ran.** Each run alone with every word a literal, a pipeline ran, a `;` list ran, a
  conditional ran, a `for` loop ran, a glob ran, an arithmetic expansion ran, a redirection to a
  path outside the tree ran, and a three-segment chain that `cd`s out of the tree, redirects to a
  path relative to that `cd` and reads the file back ran whole.
- **The dates.** The corpus above spans sessions standing in a tree and sessions standing in none,
  and the rule is live only in the first — `diff <(echo a) <(echo b)` is refused in a tree and runs
  unchanged outside one. What a row rests on is the construct run alone in a tree the session is
  pinned to, measured 2026-10-22 and the fourth row 2026-10-25.

### What entering a tree does to the agents a session dispatched

For
[`§ 10 → What entering a tree does to the agents a session dispatched`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-entering-a-tree-does-to-the-agents-a-session-dispatched).

Agents dispatched from the shared checkout can still be running when the session enters an item's
tree. From that call on, every shell call they make from the checkout is refused as resolving
outside the tree. Such an agent cannot finish its cleanup, and works again only once it moves its
own working directory into the tree.

### The claim on a work item

For
[`§ 10 → The claim on a work item`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-claim-on-a-work-item).

- **The assignee.** A write left to the session is a write a session skips, and then the tracker
  shows a held item as unstarted.
- **The status.** An assignee says who took an item and no status says it is under way, so a board
  read by status shows claimed work as unstarted from the claim to the merge, and an ordering that
  offers every `initial` item keeps offering it.
- **A reused name.** Measured 2026-10-19: a ref published at 14:47:34 read back as **landed** on a
  pull request that had merged sixteen and a half hours earlier, against a deleted ref that had
  held the same name — on an item another session had taken thirty-three seconds before.
- **A named tree in another repository.** Both halves are read because a branch namespace is per
  repository and a name is only a string — reproduced: an unrelated repository with a branch of
  the same name checked out answered *held here*, and a claim read that way is released with no
  override at all.
- **The cut window.** Measured 2026-11-05, three sibling starts inside seven minutes: a refusal
  read `orphaned-candidate: no arm of the liveness test answered yes` against a ref published **36
  seconds** earlier by a live session, and the same ref, untouched, read `live` five minutes later.
- **What the tracker says.** A person who assigns themselves, or moves the item to a status past
  the first by hand, publishes no ref, and a claim that read only refs took the item over in
  silence. That was found on 2026-12-09 (#587).

### The branch name a claim is taken on

For
[`§ 10 → The branch name a claim is taken on`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on).

- **The derivation.** A slug described in prose is followed differently by two readers — measured
  2026-10-19, when three items were started twice under two names each, one session carrying the
  first few words of the title and the other the whole of it; each time the push **created** the
  ref, so the common arm of the test-and-set [of § 10 → *The claim on a work item*] never engaged
  and the tree directory arbitrated a step later. All three divergences were length, not spelling.
- **A read before the attempt.** Two misses were measured on 2026-10-19: one filter was asked about
  a *name* the sibling had not used, which asking about the item fixes, and the other was asked
  about the right name at a moment when the answer genuinely was *free* and was overtaken before
  the push, which nothing asked beforehand can fix.

### Pruning a tree whose branch has landed

For
[`§ 10 → Pruning a tree whose branch has landed`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed).

- **Accumulation.** Without the sweep landed trees accumulate, each holding a checkout of the
  repository.
- **A merge commit.** Four local tests were measured against a branch whose pull request had
  merged and all four misread it — the commits ahead of the integration branch, `--merged`, the
  patch-ids, and a comparison of the two trees.
- **Clean is not disposability.** A porcelain status does not report ignored files and a removal
  deletes them anyway — so a tree holding a session credential for an external service, or an output
  directory pulled back from one, reports clean and loses both, and such a credential may only be
  re-minted by an interactive login.
- **A commit is not a file.** Measured on this rule's own carrier: the tree was removed and the
  local branch force-deleted, and the follow-up fix survived only as an unreachable object.
- **A kept tree is never remembered.** A verdict recorded once turns a refusal with a five-minute
  lifetime into a tree kept forever — measured on a keep-awake helper holding a tree's working
  directory for `300` seconds, after which the identical call succeeded with nothing overridden.
- **The scope.** Measured from both directions in one review: reading *nesting below the checkout*
  instead makes a project whose `tree_dir` is **inside** its checkout read every one of its own
  trees as a helper's and prune nothing, while a worktree somebody cut by hand beside the checkout
  reads as a candidate and has its branch and its published ref deleted on a landed verdict.
- **The depth.** A tree a harness cuts for a helper goes directly under the managed root that
  `tree_dir` sits one level below, so *one level under `tree_dir`* separates the two populations
  and *at or below it* does not — measured: three per-agent trees of one review outlived the merge
  with nothing reaping them, and the enumeration supposed to name them had classified them as the
  project's own.
- **The anchor.** Measured on this repository: joined to the tree instead, `../<trees>` resolved
  one level too deep to a directory that does not exist, every real tree read as outside the
  scope, and the sweep became a no-op, green and saying nothing.

### A directory under `tree_dir` that is no longer a tree

For
[`§ 10 → A directory under tree_dir that is no longer a tree`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-directory-under-tree_dir-that-is-no-longer-a-tree).

A build daemon that has served released trees can start a build for the main checkout and in the
same second recreate empty cache directories at each of the old paths, holding no file, which
nothing removes.
