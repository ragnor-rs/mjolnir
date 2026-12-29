## The axes, and why each is independent

The axes are stated in
[`schema.md § The loop`](../../plugins/mjolnir/config/schema/03-the-loop.md#the-loop). What makes each
independent:

1. **Work-item tracker.** The kinds are GitHub Issues, GitHub Projects, Jira, Trello, and **none**.
   The port's implementations are one module per kind; a project whose work items are files on disk
   moves onto a real tracker rather than the toolkit growing a filesystem adapter — and the
   trackerless case is carried, because a project adopting this may have no tracker on its first
   day.
2. **Code host.** The host is a separate axis from the tracker, because a project's cards can be
   somewhere its code is not. The host's own runs need a facet inside the axis,
   [`schema.md § 2`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host): a guard
   keyed on job names can refuse a build on the strength of a check that only validates a title,
   because two unrelated workflows may name their job identically — and a conflicted pull request
   produces **zero** runs, which reads as green to anything that treats an empty check list as a
   pass. Hence `checks` keyed by workflow name, with absence-of-signal-is-not-an-answer stated
   beside it.

   **A second facet inside the same axis is how a pull request lands** — squash, a merge commit, or
   rebase. It is read in three places: the role that performs the merge, the commit-message hook
   that has to survive a concatenated message, and the role that prunes a landed tree and deletes
   its branch. A reader that *tolerates* every shape hides the gap: with no key for the method, the
   merging role silently **assumes** one of them.

   Two properties of a host and its history are why the key exists:

   - **A landing with no stated method has to guess it.** A linear integration branch is equally
     consistent with squash and with rebase, so inferring squash from it is a coin toss that reads
     as a reading. What establishes the method is that a branch of several commits adds **exactly
     one** commit to an integration branch that carries no merge commit at all, which neither a
     rebase merge nor a merge commit can do.

     The `(#N)` suffix on a commit's subject is not the host's squash marker: this project's
     finishing role **passes** that subject itself, because a host appends the reference only to a
     subject it generates — so the suffix is evidence of the convention and not of the merge method.
   - **The host may constrain nothing.** `allow_squash_merge`, `allow_merge_commit` and
     `allow_rebase_merge` can all be true while `delete_branch_on_merge` is false — so every method
     is available, nothing on the host enforces the convention the history implies, and the branch
     deletion that *looks* like the host's job is nobody's until a project says whose it is.

   Hence [`schema.md § 2 → How a pull request lands`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#how-a-pull-request-lands),
   which also rules what the host's own setting is for: read from the host as a constraint on the
   stated method, never restated as a second copy of it. The facet does not make the landed reading
   cheaper: that reading keeps both of its tests, for the reason the section gives.

   **A third facet inside the axis comes from the account the runners are on.** A host account can
   carry its own runners — and a job asking for the host kind's default label on such an account
   **never starts at all**. A generated gate carrying the default is a check that never reports,
   replacing one that did, and a run that never reports is the absence-of-signal case this same
   section already refuses to read as green. So where the jobs run is stated, an installer writes
   it, and the statement is held to the workflow files —
   [`schema.md § 2 → Where the host's jobs run`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#where-the-hosts-jobs-run).

   Two further consequences of such an account:

   - **Where its runners take one job at a time, a job's budget is spent queued.** A short check at
     the back of the line is cancelled having never started — no runner recorded, no step run — and
     the pull request then carries a conclusion indistinguishable from a failing check. That is why
     the capacity is on the surface beside the budget rather than left as a fact about a runner: at
     one job, `budget_minutes` is a queue budget, and a consumer that read the conclusion and
     stopped would send somebody to fix a diff over a queue.
   - **The number of jobs a workflow splits into is what decides how long the queue is.** A
     mirrored command with a workflow of its own costs a machine, a checkout and an installation,
     and on a single-runner account also a place in the line. Short checks may therefore share a
     job, each as a step named after it, because a result can still be read for each one
     ([`schema.md § 2 → Several checks in one job`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#several-checks-in-one-job-each-a-named-step)).

   Three keys beside `checks` say how the same commands run on a session's own machine before a
   push ([`schema.md § 18 → The checks a push starts, run here before it`](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)):

   - **`run_checks_locally` is on where nothing is stated.** Off by default, the cost it exists
     against would stay in every project that never read about it: a person emailed for each
     failure a session could have seen first.
   - **`local_environment` is a command and never a list of versions.** The versions are already in
     the host's workflow definitions, and a second list here would drift from them with nothing
     comparing the two.
   - **`not_locally` sits on the entry it is about and carries a sentence.** A list of excluded
     names elsewhere would outlive a renamed workflow, and a bare flag would leave the reply with
     nothing to say about why.

   What a check watches is stated on its trigger and not on its entry, so a pull request can start
   some of the checks while a push to the main branch starts all of them
   ([`schema.md § 2 → What a check watches`](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)):

   - **One `paths` for the whole entry could not say that.** It filters the push too, and the full
     run after a merge is what finds a break the selection missed.
   - **`paths` and `imports` are two lists** because they say two things: what a check reads by
     itself, and what it only reaches. One list would leave a reader that weighs how much a change
     can break with nothing to tell the two apart by.
   - **The filter is stated here and written into the workflow file**, and the comparison with the
     host's definitions holds the two to each other. A file somebody missed then shows as a red
     check, and never as a check that quietly did not start.
   - **`selection` is off where nothing is stated.** It rests on lists a project has to keep and on a
     radius it has to read, and a host that requires a check holds the merge when a filter skips it.
   - **How far it goes follows the radius and is no key of its own.** A second statement of how much
     a change can break would be free to disagree with the one that sets the review's depth.
   - **A result that stands at a later commit, and the hold on a check red on the base, come with it
     and are no keys.** The first follows from the files a check opened, so there is nothing to
     state. The second is what makes it safe to leave a check out: without it a break the selection
     missed would be built on.

   The surface does not carry the default itself. A per-kind table of runner labels here would be a
   second statement of the host's own naming, wrong silently the next time the host changed one —
   the same argument that keeps the event vocabulary off this surface. A project that writes no
   `host.runner` has nothing for the drift check to hold its files to, and that check says so
   rather than guessing.
3. **Code root.** A project's code can be a git-ignored subdirectory that is its own repository
   under a different owner, not a submodule. So the root is written explicitly into every git call,
   and a role stops if the directory is absent, because a fresh clone of the outer repository does
   not have it. The failure mode behind
   [`schema.md § 1`](../../plugins/mjolnir/config/schema/04-s1-roots.md#1-roots): a skill that takes
   the top level of the repository it is installed in commits the notes there and never touches the
   code; a host CLI call inheriting the working directory addresses the wrong repository. Both fail
   quietly, having done something plausible first.

   A project can carry several such repositories, each with its own host, its own checks and its own
   verdict set, which makes the grain of this axis per repository rather than per project —
   [`build-surface.md § A verdict is a command, a root, and a condition`](../build-surface/01-a-verdict-is-a-command-a-root-and-a.md#a-verdict-is-a-command-a-root-and-a-condition)
   has the reason and
   [`schema.md § 1 → A project's code is not always one repository`](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-projects-code-is-not-always-one-repository)
   is the shape it forced. The root is still configured rather than inferred, and still stated in
   every call; what changes is how many of them there are.

   **The same section's other root is the one root the surface cannot carry.** The shared reader
   resolves `.claude/mjolnir.yaml` against the skills root, so that root is needed before any
   configuration can be read. No in-band candidate reaches it:

   | Candidate | What it gives |
   |---|---|
   | `${CLAUDE_PROJECT_DIR}` | not set in the environment a skill's command runs in |
   | `${CLAUDE_PLUGIN_ROOT}` | the plugin's own location — outside the project entirely under a user-scope install |
   | the repository top level, from the version-control tool | wrong wherever the two roots differ — which is why the rule above bars it for the code root |
   | a key on this surface | inside the file the key is needed to find |

   So it is stated as a definition rather than configured —
   [`schema.md § 1 → The skills root is where the role runs`](../../plugins/mjolnir/config/schema/04-s1-roots.md#the-skills-root-is-where-the-role-runs).
   A key declaring it would carry `"."` in every configuration and be read by nothing — worse than
   absent, because a project that pointed it at a subdirectory would be ignored in silence. The
   costs are stated in that section: the naming requirement is a statement rather than a stop, and
   the argument form stays, because a role has to be able to address a project it is not standing
   in.
4. **Carrier.** See [the carrier as an axis](02-what-a-role-is-keyed-on-and-what-a-status.md#a-roles-carrier-is-an-axis-beside-its-name). A project can also run process hooks.
5. **Audience and language.** A project can write its items in one language and its repository in
   another, split by audience. Where the item title and the branch slug are in different languages,
   a **translated** slug is not stable: two sessions can translate one title two ways and claim one
   item twice, so § 10 gives such a project the number alone. The day log's reader differs too: a
   technical register for the project itself, or a business register for a reader outside the build.
   Three settings, not one — hence
   [`schema.md § 8`](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project).
   A seventh setting in the same axis is [prose
   width](04-prose-width-is-a-habit-and-the-habits.md#prose-width-is-a-habit-and-the-habits-differ).

   **One artifact in that map is fixed rather than configured.** The reply a role writes in the
   session is an artifact like the day log, and for several roles the only output, and it is the one
   whose register is easily left unstated. It has one reader — the person running the role — so
   there is no divergence to reconcile and nothing to make configurable from.

   What it states instead is *procedure* rather than a setting, for the reason the rule itself
   gives, at
   [`schema.md § 8 → The reply to the person running a role`](../../plugins/mjolnir/config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role),
   which this document does not restate.
6. **Branch model.** A project cuts a working tree per work item or never does. Even one that never
   does is not indifferent to it: a session opened in a worktree *the configuration cannot reach*
   writes its transcripts elsewhere and is invisible to the evidence script, so the day comes out
   under-measured and is reported as under-measured rather than silently short. The split alone
   would make this configuration. What makes it an **axis** is that, stated in no one place, the
   layers that read it can disagree: a starting role that aborts on a dirty tree — the in-place
   behaviour — beside hooks that exist to manage parallel worktrees and the resources those trees
   contend for. What it prevents is a `git checkout` in the shared clone that switches it off the
   branch another session is mid-flight on. See
   [`schema.md § 10`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#10-branch-model).

   What gives § 10 its shape rather than merely its existence:

   - **The steps belong in a reference file, not in a skill.** One file carries the routing, the
     setup steps and the teardown, and the rule is read-it-from-one-place again: a skill on the
     route **names** that file rather than restating it. That is the shape the facet's `mechanics`
     pointer keeps, rather than growing those steps into the shared procedure.
   - **The routing itself has two positions, not one.** A project can work in its shared checkout
     whenever that checkout is on the integration branch, clean and unoccupied, and take a tree
     otherwise; or never work in it at all, every item getting its own tree, so that no session can
     switch it off a branch another is mid-flight on. Both are `kind: worktree`, so a single routing
     rule stated as procedure would impose one policy on the other — hence `work_in_shared_checkout`
     and
     [`schema.md § 10 → Where the work happens`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#where-the-work-happens).
   - **A tree is released, not just created, and the release is read from the same place.** The
     mechanism ends with teardown — drop what the tree held, then remove the tree, on the merge as
     the signal. So the facet is read by the role that finishes work as well as by the one that
     starts it, which is why `mechanics` points at setup *and* teardown.
   - **The half that *deletes files* needs a carrier of its own, and it is the half that destroys
     data.** The merge is only one of the two moments a tree stops being wanted: a change merged in
     the host's web interface, or in another session leaves a tree nothing is watching, and the
     trees then accumulate until somebody notices —
     [`schema.md § 10 → Pruning a tree whose branch has landed`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#pruning-a-tree-whose-branch-has-landed)
     states both carriers. The subsection reads as several rules rather than one because each points
     at a different half — what *landed* means, what makes a tree disposable, and how long a kept
     verdict is good for.
   - **A removed tree can come back as a shell, and only a sweep over the directory sees it.** A
     build daemon that has served a released tree can recreate empty cache directories at its path
     when it next builds for the main checkout. Git no longer lists them, so neither carrier above
     reaches them, and the cause is a build tool's that no ordering of the release prevents — hence
     [`schema.md § 10 → A directory under tree_dir that is no longer a tree`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#a-directory-under-tree_dir-that-is-no-longer-a-tree),
     which removes an entry only where it holds no file.
   - **`regenerable` is the one key that half needs, and it is a key for the reason `claimed_by`
     is.** What a rebuild writes again is a project's own — a build directory, a dependency cache, a
     service stack's volumes — and a carrier shipping any of those names would be this toolkit
     carrying a project's value. What the empty form costs, and the exemption without which the rule
     would prune nothing at all, are stated with the key.
   - **A verdict has to name its tree, because the failure is silent and passes.** A check run
     against whichever service stack happens to be up is a check of another branch's code, and an
     idle stack is not an unused one; a capacity hook that resolves its project root relatively
     leaves a session in a tree blind to a build running outside it. Neither failure announces
     itself — hence
     [`schema.md § 10 → Which tree a verdict belongs to`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#which-tree-a-verdict-belongs-to).
   - **Exclusivity is a list with a cap, not a name.** A project can cap several resources
     differently: a local application instance or a service stack at one, a build daemon's slots at
     more. A scalar naming one exclusive resource cannot state that, and a facet implying a cap of
     one would reduce the build capacity of a project that has more — hence the list in
     [`schema.md § 10 → Exclusive resources`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#exclusive-resources).
   - **What holds a place differs too.** A ticket can belong to the **working tree**, so two
     sessions in one tree share a place and two trees queue against each other; or be taken **per
     call**, so that releasing one build does not release its sibling. Hence `subject`.
   - **The waits are not interchangeable, which is why contention is the hook's to rule and not this
     facet's.** A long wait for a build slot is reasonable where the same wait for a service stack
     is not: a build is certain to finish, while a stack can stay up indefinitely.
   - **Placement and setup are both local, and they are local in different ways.** The setup —
     copying untracked assets into the tree, separating its environment file before a stack's first
     boot so that the new stack does not silently rebind the shared checkout's volumes — does not
     generalise and stays behind the `mechanics` pointer. The **placement** is a path, nested or
     beside the main checkout, and differs in the value rather than in the steps — so it is a key,
     [`schema.md § 10 → Where a tree is created`](../../plugins/mjolnir/config/schema/13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it).
     The value is fixed rather than left to each project: one level under the agent harness's own
     managed directory, the only placement a session is moved into without a person answering a
     prompt the project cannot configure away. It stays a key — the depth is the rule, the directory
     is each project's to state, and a project carrying several code roots takes the prompt on the
     roots it crosses. The same subsection carries the next reason: **cutting a tree is not working
     in it**, and a role that stops at the cut leaves the session standing in the checkout the
     branch model forbids.
