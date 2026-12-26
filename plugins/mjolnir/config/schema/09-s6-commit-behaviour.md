## 6. Commit behaviour

```yaml
commit:
  staging:                                   # required; one entry per role that commits
    session: explicit | all
    finish: explicit | all
    review: explicit | all
  trailer: none | read_from_history | "<literal trailer line>" # required
  branch_rules:                              # default: []
    - branches: ["release/*"]                # globs on the branch the commit lands on
      paths: ["docs/*", "*.md"]              # what a commit there may contain
      otherwise: stop | leave_out | commit_local
      push: always | never                   # absent, the commit is pushed as today
```

### What staging is per, and the two rules that hold regardless

**`staging` is per role, and a single value for a project is refused.** The entries the block
above shows are the roles that commit; the block is the statement, and no prose here repeats them.

One project holds both positions in two of its own carriers: one of them stages every change with
no exceptions, the other names the paths it means, both are correct for what they are, and a
project-level key cannot express that project without making one of the two wrong. The two copies
and the reason each is right are in
[`docs/configuration-surface.md`](../../../../docs/configuration-surface.md#staging-is-per-role-measured-inside-one-project),
beside the other measurements on this surface.

One of those roles reaches a commit only where it is configured to — the bookkeeping role, whose
commit is a third of itself ([§ 23](26-s23-session-bookkeeping--which-thirds-a.md#23-session-bookkeeping--which-thirds-a-project-runs)) — so
**an entry for it is required where that third runs and refused where it does not**: a staging mode
stated for a commit the project never makes is a project believing it configured something that
runs on whatever the role does instead. The other entries carry no such condition: a role
mapped is a role that commits.

**An entry is required for every committing role the project maps, and refused for a role it does
not map** ([§ 7](10-s7-carrier.md#7-carrier)'s `carriers`). A project mapping none of them states an empty block,
which is a decision rather than a gap; a project mapping one and stating nothing for it is refused
with the role named, because the alternative is a commit whose staging nobody chose.

A project whose own carrier for some other role commits is a stop. The entries above are the roles
this procedure commits in, so an entry for any other role is refused naming the ones that do — and
the remedy is this block growing an entry, not a project writing one the reader would then hold to
nothing.

**`all` means no path filtering, never no scanning.** Two rules hold under both values: the
parallel-session exception — another session live, or status showing files this session never
touched ⇒ stage explicit paths and name what was left alone — and the secret-and-client-material
scan, which **stops rather than commits**. The strictest copy of the `all` position names a
credential file outright, so the scan is not what the two values are about.

A configuration stating a single project-level value stops loading, with the key named and the
per-role form in the message — the same cost
[§ 2](05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command) states beside its own withdrawn
tolerance, and for the same reason: a second way of stating one fact is a second way for two roles
to disagree about it.

### What a commit may contain on a given branch

`staging` says how a role picks its paths. `branch_rules` says which paths a commit may carry at
all, by the branch it lands on. The measured case is a bookkeeping commit that has to keep code
off a release branch while documents may go there, which no per-role value can express.

- **A rule applies to a commit whose branch matches one of its `branches` globs.** The branch is
  the one the commit lands on, read in the tree, never composed.
- **A path is admitted when it matches one of the rule's `paths` globs**, in
  [§ 30](33-s30-the-changes-that-do-not-go-through-the.md#30-the-changes-that-do-not-go-through-the-loop)'s glob grammar: matched against
  the repository-relative path, with `*` crossing a directory separator, and `**` refused.
- **Where several rules match one branch, every one of them applies.** A path has to be
  admitted by each, so adding a rule can only narrow what a branch accepts.
- **`otherwise` decides a commit carrying a path that is not admitted.** `stop` makes no commit and
  names every such path. `leave_out` commits the admitted paths alone and names every path it
  left out. `commit_local` commits the admitted paths and pushes them, then commits the rest
  after them and does not push that second commit. Where any matching rule that refused a path
  says `stop`, the commit stops. A path refused under both `leave_out` and `commit_local` is left
  out.
- **`push: never` commits what the rule allows and pushes nothing.** Such a rule may state no
  `paths`, and then it allows every path: that is how a branch that takes commits and publishes
  none is stated. `commit_local` is refused under it, since every commit there stays local
  already.
- **A push publishes everything under it, so a push never goes over a commit a rule kept
  local.** A role asking about a branch whose rule says `commit_local` passes `--ahead` with every
  path the branch's unpushed commits carry, or with no path where there are none. Where one of
  them is a path the branch does not admit, nothing is pushed and the whole commit stays local.
  The answer refuses to be given without `--ahead` on such a branch.
- **A commit kept local is named in the reply, and is never rewritten or dropped.** It stays in
  the branch's history. It reaches the remote with a later push that carries it through review,
  such as the finishing role's push of the change it belongs to.
- **What was left out is named in the role's reply, and is left in the tree untouched.** A
  path dropped silently reads exactly like a path that was never changed.
- **A `leave_out` that admits nothing makes no commit**, and says so, rather than making an
  empty commit.
- **A branch that no rule matches behaves as it does today**, and so does a project that states
  no rule. The answer then says the branch is unruled, which is a stated absence rather than an
  admission.

**One command answers, and every committing role asks it before its commit.** That is each
role [§ 6's block](#6-commit-behaviour) gives a `staging` entry to, and the commit's staged
paths are what is handed over:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --commit-rule-for <staged paths> --on-branch <branch> \
  [--ahead [<unpushed paths>]]
```

The answer names the paths for the first commit and whether that commit is pushed (`push`), the
paths for the second commit, which is never pushed (`local`), and the paths left out. The
bookkeeping role reads `push`. The finishing and reviewing roles push a change's branch, and that
push puts the commits in front of review, so they read `push_for_review`, which only
`push: never` makes false.

The rule is read and applied by the role, and nothing on the host enforces it. A commit
made by hand, outside every role, is held to nothing here.

### Authorship is procedure, not configuration

**The only author is the code host's authenticated user.** That user is the author and the
committer. **No tool, assistant, model or generator is recorded as an author, a committer or a
co-author, and no generated-by marker appears in a commit message or a pull request body.** A
person who actually worked on the change may be credited; nothing else may.

This is not a per-project preference and there is no setting that turns it off. Attribution is a
claim about who is answerable for a change, a tool in the contributor graph of every repository it
touched is noise rather than provenance, and the record of which tool produced what belongs in the
session transcript rather than in permanent history.

⚠️ **`trailer: read_from_history` is the trap.** It reads the signature *in use*, and history that
already carries a tool trailer will hand one straight back. Where history carries one, **it is not
a signature**: treat `none` as the answer and do not copy it forward.

**The rule binds what is written from now on, and nothing else. Existing history is left
alone.** A project adopting this will usually have a past full of tool trailers; that past stays as
it is. Rewriting it means a history rewrite and a force-push per repository, which breaks every
existing clone and defeats ancestry checks. So the rule is **not** an invariant over history and
must never be read as licence to rewrite it. The only thing it asks of the past is that
`read_from_history` not mistake it for a signature.

- `staging` is the only part of this section that is configuration, and what it is per — along
  with the two rules that hold under either of its values — is
  [the subsection above](#what-staging-is-per-and-the-two-rules-that-hold-regardless).
- **The message is written with repeated `-m`, one per paragraph.** No temporary file, so no race
  between two sessions; no heredoc, so no permission-allowlist accumulation; a trailer, where a
  project has a legitimate one, still parses as a final paragraph.
- **Concise by default, and history is not read for style cues.**
- **A dirty tree at start is not configured** — it is derived from `branch_model.kind` (§10).
  `worktree` reports it, states plainly that nothing was stashed or moved, and continues;
  `in_place` aborts.

### The rail under the authorship rule, and the three halves it cannot reach

**The rule above is held by a `commit-msg` hook and not by prose.** An agent setting is not
honoured when the commit is made by a shell command rather than through an internal commit path —
the common case for a procedure made of commands — and an instruction in a project's rules file
survives neither a compaction nor a new agent arriving. A git hook runs below both, on every commit
from any path.

**It is procedure like the rule it holds, so no project configures it and no key turns it off.**
It is one of
[the artifacts the install step writes](62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out),
and it is the one that reads **no** configured value: a project that could state its own recognition
list would be stating which tools it credits.

It is a git hook and not one of [§ 7](10-s7-carrier.md#7-carrier)'s: those fire on tool events inside a session,
and this fires on `git commit` whoever runs it. **Neither substitutes for the other and they are
not merged.**

**What decides that a line is a tool's, and the direction the decision fails in:**

| | |
|---|---|
| **The address, never the display name** | A co-author trailer is taken out on the strength of the **address** it carries, and a display name decides nothing a person could have chosen. Measured: the vendor product name in use here is also an ordinary given name, so a rule reading the name eats a human co-author — the one outcome the rule above forbids outright, pairing credit being legitimate and the rule having only ever excluded tools |
| **One marker is read across the whole trailer** | The host's `[bot]` suffix, which it writes in the display name as often as in the address — a bot whose address is a numeric login carries it nowhere else. The stated exception to the row above: it is admissible because it is not a name anybody chooses, the host reserving it for an account that is not a person, so it cannot collide with a human the way a product name collides with a given name |
| **A list, because there is no shape** | Nothing in a trailer identifies a tool structurally, so what is recognised is a list of vendor domains plus the host's own marker for an account that is not a person. **Every entry states what it is on the list for**, a list whose members carry no reason being one nobody can audit |
| **An unrecognised tool keeps its trailer** | The safe direction. A trailer that survives is visible in the message to whoever reads it and comes out of the next commit once the list grows; a human co-author eaten by a rule that guessed is gone from the record and nothing reports the loss. ⛔ **So the residue is stated and never closed by widening the match** |
| **Every block, never the last one** | A squashed message concatenates many messages, so one message legitimately carries several trailer blocks with human co-authors among them. Measured against a rule scoped to the final paragraph: the earlier blocks kept every tool trailer they had |
| **A message that is nothing but attribution is refused** | The commit is stopped and the message file left as it was, rather than a message being written out empty. Not a collapse to nothing — there is no message left to commit, and the person writes one |

The only whitespace it touches is the trailing run of blank lines a removed final trailer
leaves behind. Blank lines left in the *middle* stay exactly as they are: collapsing them is a
change to the project's own text, and git's own cleanup already does it.

**Three halves of the rule no `commit-msg` hook can reach:**

- **The author and the committer.** They are headers rather than message text and no hook is given
  them. What holds those is the host's own authenticated identity.
- **A pull request body.** No git hook sees one, so the marker that goes in a description is the
  finishing role's to not write — [the subsection below](#the-pull-request-title-and-body) states
  it there.
- **Existing history.** The rail rewrites the message being written and nothing else, which is the
  forward-only carve-out above. **It is not a licence to run over a past full of tool trailers.**

**No route carries the rail across a fresh clone, and which gap a project gets is the one thing
the repository decides.** A hooks directory git answers with is inside the git directory, which a
clone does not carry; a tracked directory selected by `core.hooksPath` is carried and **not called**,
that key being repository configuration rather than content. **So the install step reports what a
clone would have at whichever route answered**, and the first is what a repository stating nothing
gets: an absent file reads as absent to anything that looks, while a present file git is not
calling reads as installed.

### The pull request title and body

Like authorship, this is procedure rather than configuration — the per-project facts it reads are
already stated elsewhere: the repository (§1, §2), the closing capability (§3), the title's own
reference form ([§ 2](05-s2-code-host.md#what-a-pull-request-title-opens-with)), the language and register (§8).

- **A change carries the base, the head, the title and the body, and no other field**, and is
  opened through the finishing role's own command,
  [`open_change.py`](10-s7-carrier.md#a-change-opened-outside-the-finishing-roles-command-held-at-the-call),
  which a create made by hand is refused for. A milestone, a label, an assignee, a reviewer, a
  project or a draft state is set by no step, so none is set on the change.
- **The body is a summary and the change's own plan, and that plan is driven rather than
  published.**
- **It is opened only on test results that passed**, and its `Evidence` section shows them, by
  [§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).
- **What the title opens with is
  [§ 2 → What a pull request title opens with](05-s2-code-host.md#what-a-pull-request-title-opens-with)** — one
  statement read by this role and by the gate that refuses a title. It is a third fact and not
  either of the two beside it: a project may carry a title reference and no closing form, a closing
  form and no title reference, or both.
- **The closing reference is whatever `link_for_close` (§3) says** — a keyword in the body on one
  tracker, a bracketed number in the title and never a hash on another, and legitimately absent on
  a third, where the item moves separately and neither title nor body carries a closing form.
  Where open and closed are the tracker's only record, it is withheld while the item holds a
  criterion answered only after the merge, by
  [§ 41](44-s41-what-a-deployed-item-is-judged-against.md#a-criterion-only-a-deploy-target-can-answer-and-what-holds-it-past-the-merge).
- **Title and body are written in the repository's language and register (§8)** — which one
  project's split-by-audience rule makes different from its tracker's — and neither is
  hard-wrapped, by [§ 8 → Prose line width](11-s8-language-register-audience--per-artifact.md#prose-line-width).
- **The authorship rule above binds the pull request as it binds the commit**: no generated-by
  marker, no tool credited. ⚠️ **Nothing enforces it here.**
  [The rail](#the-rail-under-the-authorship-rule-and-the-three-halves-it-cannot-reach) is a
  `commit-msg` hook, no git hook is given a pull request body, and the host offers no equivalent —
  so this half of the rule is held by the role composing the body and by nothing else, however
  covered the commit makes the body look.
- **The body is held to [*Nothing is deferred*](03-the-loop.md#nothing-is-deferred)**, which is where the
  open-items statement and what reads it back are ruled.

**The reconciled shape of the summary and the change's own plan lives in the finishing role's
skill**, at
[`skills/finish/`](../../skills/finish/). The rules above are what is shared; nothing in an old copy
that contradicted them survived.
