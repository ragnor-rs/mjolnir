## Beside the claim: the sweep that removes a tree whose branch has landed

`plugins/mjolnir/scripts/_prune_suite.py --self-test` runs in the `Landed trees` workflow, with no
credential and no network. Unlike every other run in the list, which fails by reporting something
wrong, this one can fail by **deleting a working tree** — the only copy of everything in it that
version control does not track.

The rule is
[schema § 10 → Pruning a tree whose branch has landed](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed),
and the module carries no second reading of *has this landed*: it imports the claim's own, and its
suite asserts that the surface still states the subsection it performs and that the carrier still
calls it on the event that opens a session.

| # | Check | Scope | Kind |
|---|---|---|---|
| 0 | A landed tree is **removed**, and the local branch goes with it | a clone whose branch landed by content, with no host asked | computed |
| 1 | A branch that has not landed is never removed, and the report says which reading kept it | one clone, one tree | computed |
| 2 | A branch whose landing the host could not answer for is kept, and the missing answer is named | a liveness reading carrying an unestablished half | computed |
| 3 | A tree holding an ignored file no rebuild writes again is kept and the file **named**; declaring that path regenerable removes the same tree | one tree, both directions | computed |
| 4 | An ignored symlink is never precious, and what it pointed at survives the removal | a symlink to a file and a directory of symlinks, both ignored | computed |
| 5 | A bare entry matches the path wherever it appears, a directory entry covers everything beneath it, and a name matching nothing covers nothing | the matching rule alone | computed |
| 6 | An untracked change keeps the tree **even with everything declared regenerable** | one tree, the list set to match all | computed |
| 7 | The main checkout is not a tree the sweep looks at | every entry of a worktree listing | computed |
| 8 | A tree another live session occupies is kept, the occupant named; an unreadable table keeps it too | the occupancy reading in each of its three answers | computed |
| 9 | The caller's own tree is **stopped on**, and a later session standing outside it removes the same tree | this process's own working directory, moved and moved back | computed |
| 10 | A tree the harness cut inside the checkout is named and not removed | a real nested worktree | computed |
| 11 | The published ref is reached under `procedure` and left standing under `host` and under `never`, the tree and local branch going either way | three configurations, one per value | computed |
| 12 | A budget that runs out stops the sweep and **names** every tree it did not look at | a clock the suite advances | computed |
| 13 | A kept tree is read again on the next sweep rather than recalled, and nothing is written into it | two consecutive sweeps over one tree | computed |
| 14 | A project that states no configuration, and one that cuts no tree, are each answered with silence | two synthesised projects | forbidding |
| 15 | A configuration that is stated and does not resolve is reported, and a sweep that cannot run reports examining nothing | a project whose file is broken | computed |
| 16 | The budget plus one tree's reserve is shorter than the timeout the carrier registers | the carrier and this module together | computed |
| 17 | A landed tree carrying a commit the reading never saw is kept, the commit **named**, and the person told; with nothing unpushed the same tree is removed | a branch pushed, landed by content, then committed to without pushing | computed |
| 18 | A ref the host deleted on merge still answers *landed*, read from the branch on this machine, and the sweep prunes under `delete_branch: host` | the same fixture with its published ref deleted | computed |
| 19 | A tree **outside** the stated tree directory is named and not removed, whether a harness cut it inside the checkout or a person cut it beside one; a tree **under** a tree directory that is itself inside the checkout is pruned | three real worktrees across two repositories | computed |
| 20 | A reading that raises for one tree leaves the other's verdict standing, the removal that happened still reported; only a failure to list the trees at all is the run's | one tree's reading raised deliberately | computed |
| 21 | A removal that reported success while the tree is still there is not a removal, and the person is told | a remover that returns success and removes nothing | computed |
| 22 | An ignored path whose own name carries the rename separator is read whole, and one outside ASCII arrives unquoted | two such paths in a real tree | computed |
| 23 | A registration whose directory is gone is read as prunable and cleared, rather than reported at every session open | a tree removed from under its registration | computed |
| 24 | The stop reads the directory it is **handed** — the session's — so a session standing in its own tree holds it whatever this process's cwd is | both answers of the shipped reading | computed |
| 25 | The event hands the sweep the configured list, `delete_branch`, the tree directory resolved against the code root, and the session's directory | the arguments captured at the boundary | computed |
| 26 | An entry naming nothing exempts nothing; an entry anchored at the root matches there and nowhere else | the matching rule alone | computed |
| 27 | A tree whose contents could not be read is unestablished, never empty; an unreadable directory is not all-symlinks | a directory with its mode taken away | computed |
| 28 | A worktree registered **inside** a work tree is outside the scope, being a level deeper than the leaf, while the work tree itself stays this project's — and that work tree is then kept, with the nested path named as a reader would want it | a real worktree cut inside a work tree, in a project whose tree directory is inside its checkout | computed |
| 29 | A stated teardown runs before the removal and is told the tree; one that failed, outlasted what is left of the bound or had too little left to start keeps the tree and reaches the person; a kept tree is never torn down | one landed tree, the clock stated | computed |
| 30 | A landed tree whose resource check names something is kept and the name reported; one whose check failed, or that the bound left no time for, is kept and reported unanswered; one whose check names nothing is removed; the event hands the sweep the configured check | one landed tree, its check answered each way, and the arguments captured at the boundary | computed |
| 31 | An entry under the tree directory that is no registered tree and holds no file is removed, an empty tree of directories and one of symlinks alike; one holding a file is kept and the file named; a registered tree, a symlink to one and an entry registered between the reading and the removal are untouched; a list-only run lists and removes nothing; an unreadable directory is unread and an absent one is silent — [schema § 10 → A directory under `tree_dir` that is no longer a tree](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-directory-under-tree_dir-that-is-no-longer-a-tree) | a tree's recreated shell beside a file, a stray file, symlinks and a live tree | computed |
| 32 | What a landed tree's stack left is removed with the tree and told to the person, or kept and told with the reason; a sweep out of time removes neither; a list-only run names it and removes nothing, and says it is not established where a teardown runs first | one landed tree, a file standing for what is left | computed |
| 33 | After a merge the host reports, a clean shared checkout on the base is fast-forwarded under `auto_when_proven`, under `ask` and with no mode stated, by the finishing role's command and by what the opening sweep is handed. One on another branch, with a changed or an untracked file, or with a commit of its own is not moved and the case is said; a fetch or a git read that failed is a failure and never work held there; a change open, closed unmerged or unread moves nothing — [schema § The loop → The shared checkout after a merge](../../plugins/mjolnir/config/schema/03-the-loop.md#the-shared-checkout-after-a-merge) | one shared checkout and a second clone for each of the three modes, the host's record injected | computed |
| 34 | A fast-forward skipped, an opening sweep handed none, and a checkout moved without its status read are each caught, by the assertions row 33 reads the shipped acts with | three planted acts for each of the three modes | computed |

Check 16 holds, for the reason § 10 gives about a carrier the harness kills, that the timeout
covers the budget **plus** what one tree is allowed to cost.

### What this check deliberately does not hold

- **The host's own record of a merge, and with it the whole merge-commit shape.** The landed
  reading's second test needs a credential and the suite's remote is a bare repository on disk, so
  what carries every verdict here is the **content** arm. A branch that landed as a **merge commit**
  is an ancestor of the integration branch and carries no commits of its own, so the content arm
  does not fire and the host's record is the only test that recognises it. Ancestry would separate
  the two shapes and § 10 forbids it by name — a claim taken a minute ago is an ancestor too.
  Without a credential a merge-commit landing reads as an orphaned candidate and the tree is
  **kept**, so what accumulates is a disk cost rather than a data one.
- **The occupancy reading itself.** Every sweep arm in this suite injects it, because a machine
  where the open-file table cannot be read is not a fixture that can be built either way. What is
  held here is that each of its three answers reaches the right verdict; what holds the reading is
  the claim's suite, against a real process.
- **A session a harness genuinely refuses to let out of its tree.** Check 9 moves this process's
  own working directory, which is the whole of what the reading asks — but the *unavailability* of
  an exit is a property of the harness, so a launch-pinned session is reasoned about rather than
  built. The two cases are indistinguishable from inside the sweep: both are a tree the caller is
  standing in, and both are kept.
- **Whether a `regenerable` entry names something a rebuild really writes again.** That is a
  project's claim about its own build and no check can verify it. The failure direction is a
  tree removed with a file in it, which is why the surface states the empty list as the safe form
  and why the entry's shape is refused by the reader rather than tolerated.
- **That a removal was what somebody wanted.** A merged branch is removed without asking per
  occasion, deliberately — asking per occasion leaves landed trees to accumulate. What stands in for
  it is that nothing uncertain is ever removed, which is checks 1, 2, 3, 6 and 8 together.
- **The trees a harness cut for its own helpers.** Checks 10, 19 and 28 hold that they are named and
  left alone: at the managed root, where the harness cuts them, one level above the configured
  directory's own trees, and at another depth under that directory, which check 28 constructs. That
  a harness cuts one at such a depth is not established. Reaping them is a different question with a
  different owner, and a sweep that removed them would be removing trees whose branches it never
  read. Check 28 also records the price: a work tree holding a worktree of any kind is itself kept,
  that directory being untracked content no rebuild writes again, so the accumulation moves up one
  level.
- **Ignored files inside a submodule.** The superproject's status says nothing about them — a
  submodule holding only ignored content is clean — while the removal takes the submodule with the
  tree. No check here holds it: the fixture would need a submodule, a shape this project does not
  have.
- **A long-lived process of the person's own, in the same login session.** The occupancy reading is
  the POSIX session, which is what tells a run's own helper from another session; the inverse case
  is a server started from the same terminal the session was launched from, which shares its
  session and reads as *not another session*. Narrowing it would let a keep-awake helper hold every
  tree forever.
- **What one tree's own calls cost.** The reserve keeps a tree from *starting* without headroom; it
  cannot bound a call already running, none of which carries a timeout of its own. A tree whose
  host lookup hangs still outruns the event's limit, and a killed carrier emits nothing.
- **A worktree path containing a newline.** `-z` is what makes the parse correct for one; the
  fixture's path carries **spaces** rather than a newline, which is not a directory this suite
  will create. What is held is the parse's shape; that
  the record boundary is the separator git documents is reasoned.
- **That anybody reads the report.** It is addressed to the person on the event that opens a
  session, and no gate holds a person to having read it.
