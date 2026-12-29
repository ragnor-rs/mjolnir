## The reasons behind the branch rules

[`schema.md § 10`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#10-branch-model) keeps
the rules of where a branch is cut, how a claim is read and what a sweep may remove. The reasons
behind them are here, each under the § 10 subsection it supports. A word in square brackets replaces
a reference that names a place in § 10 relative to itself.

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
  location it manages. On `claude-code`, the tool's own permission check answers *allow* for a path
  resolving under `<checkout>/.claude/worktrees/` and *ask* for every other path, and the ask is
  returned before any permission rule is read, so a project cannot clear it by configuring one.
- **The harness's own trees.** One level under it, not at its top, because the harness cuts its own
  trees there: a tree a harness cuts for a helper goes directly under the managed root and can
  outlive the merge, so a project whose own trees sat beside them would have no location that tells
  the two apart.
- **The anchor.** The managed root is anchored on the primary checkout, not on the tree a session
  stands in. The harness refuses to move a session already standing in a tree into a worktree under
  *that tree's* own `.claude/worktrees/`, and names the primary checkout's directory as the only
  place it would switch into.
- **A helper process is not a session.** A run's own helpers inherit its working directory and
  outlive its use of the tree, so counting every process holding that directory keeps trees nobody
  is working in. A keep-awake process the harness starts while the session is in its tree would
  refuse that tree's cleanup after the session has left.
- **A helper's tree.** The trees a review's verifiers are given can be cut inside the checkout and
  outlive the merge with nothing reaping them. With a nested tree holding the item's branch, a
  branch-to-tree resolution that counts it answers a release with it: a finished helper's tree is
  removed as though it were the item's, and a live helper's instead demands the override [§ 10]
  reserves for breaking another session's work.
- **Nesting below the checkout.** As a test it breaks in each direction: the branch-to-tree
  resolution goes blind to a live sibling's tree and refuses every release of an unlanded claim, and
  the sweep [of § 10 → *Pruning a tree whose branch has landed*] reads every work tree as a helper's
  and prunes nothing.

### What a session standing in a tree can run

For
[`§ 10 → What a session standing in a tree can run`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#what-a-session-standing-in-a-tree-can-run).

- **The source.** The refusals are those of one harness build, and another can answer otherwise.
- **What runs.** Each alone with every word a literal, these run: a pipeline, a `;` list, a
  conditional, a `for` loop, a glob, an arithmetic expansion, a redirection to a path outside the
  tree, and a three-segment chain that `cd`s out of the tree, redirects to a path relative to that
  `cd` and reads the file back.
- **Where the rule is live.** Only in a session standing in a tree: `diff <(echo a) <(echo b)` is
  refused in a tree and runs unchanged outside one. So a row rests on the construct run alone in a
  tree the session is pinned to.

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
- **A reused name.** Read by name alone, a ref published a moment ago reads as **landed** on a pull
  request that merged hours earlier, against a deleted ref that held the same name — on an item
  another session has just taken.
- **A named tree in another repository.** Both halves are read because a branch namespace is per
  repository and a name is only a string: an unrelated repository with a branch of the same name
  checked out would answer *held here*, and a claim read that way is released with no override at
  all.
- **The cut window.** Between the publish and the cut no arm of the liveness test answers yes.
  Without the window, a start beside a sibling's reads `orphaned-candidate` against a ref a live
  session published seconds earlier, and the same ref, untouched, reads `live` minutes later.
- **What the tracker says.** A person who assigns themselves, or moves the item to a status past the
  first by hand, publishes no ref, and a claim that read only refs would take the item over in
  silence.

### The branch name a claim is taken on

For
[`§ 10 → The branch name a claim is taken on`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#the-branch-name-a-claim-is-taken-on).

- **The derivation.** A slug described in prose is followed differently by two readers: one carries
  the first few words of the title and the other the whole of it, so one item is started twice under
  two names. Each push **creates** the ref, so the common arm of the test-and-set [of § 10 → *The
  claim on a work item*] never engages and the tree directory arbitrates a step later. Such names
  can differ in length alone, with every word spelled alike.
- **A read before the attempt.** It can miss in two ways. A filter asked about a *name* the sibling
  did not use misses its ref, which asking about the item fixes. One asked about the right name at a
  moment when the answer genuinely is *free* can be overtaken before the push, which nothing asked
  beforehand can fix.

### Pruning a tree whose branch has landed

For
[`§ 10 → Pruning a tree whose branch has landed`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed).

- **Accumulation.** Without the sweep landed trees accumulate, each holding a checkout of the
  repository.
- **A merge commit.** Four local tests misread a branch whose pull request has merged: the commits
  ahead of the integration branch, `--merged`, the patch-ids, and a comparison of the two trees once
  the integration branch has advanced.
- **Clean is not disposability.** A porcelain status does not report ignored files and a removal
  deletes them anyway — so a tree holding a session credential for an external service, or an output
  directory pulled back from one, reports clean and loses both, and such a credential may only be
  re-minted by an interactive login.
- **A commit is not a file.** Where the tree is removed and the local branch force-deleted, a
  follow-up fix committed there and never pushed survives only as an unreachable object.
- **A kept tree is never remembered.** A verdict recorded once turns a refusal with a five-minute
  lifetime into a tree kept forever: a keep-awake helper holds a tree's working directory for `300`
  seconds, after which the identical call succeeds with nothing overridden.
- **The scope.** Reading *nesting below the checkout* instead fails from both directions: a project
  whose `tree_dir` is **inside** its checkout reads every one of its own trees as a helper's and
  prunes nothing, while a worktree somebody cut by hand beside the checkout reads as a candidate and
  has its branch and its published ref deleted on a landed verdict.
- **The depth.** A tree a harness cuts for a helper goes directly under the managed root that
  `tree_dir` sits one level below, so *one level under `tree_dir`* separates the two populations and
  *at or below it* does not: an enumeration reading the second classifies a helper's trees as the
  project's own.
- **The anchor.** Joined to the tree instead, `../<trees>` resolves one level too deep to a
  directory that does not exist, every real tree reads as outside the scope, and the sweep becomes a
  no-op, green and saying nothing.

### A directory under `tree_dir` that is no longer a tree

For
[`§ 10 → A directory under tree_dir that is no longer a tree`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-directory-under-tree_dir-that-is-no-longer-a-tree).

A build daemon that has served released trees can start a build for the main checkout and in the
same second recreate empty cache directories at each of the old paths, holding no file, which
nothing removes.
