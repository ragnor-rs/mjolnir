## 1. Roots

```yaml
roots:
  code: "."                # the path every git and gh call addresses, or the block below; required
```

**The code root is configured, never inferred.** `git rev-parse --show-toplevel` from the skills
root is wrong wherever these differ, and a `gh` call that inherits the working directory addresses
the wrong repository. Every `git` and `gh` invocation in the shared procedure names its root
explicitly.

A code root that is a git-ignored subdirectory of the skills root — its own repository, possibly
under a different owner, and not a submodule — is an ordinary value of that key rather than a case
a second key announces. Branches, pull requests and CI then belong to the inner repository and the
engagement material to the outer. A skill stops rather than proceeding when a `code` root that
should exist does not — a fresh clone of the outer repository does not have it.

```yaml
# retired: roots.code_is_own_repo
```

**`roots.code_is_own_repo` is retired, and a configuration that still declares it is refused
with the key named.** It said whether the code root was a repository of its own, and no script and
no role read it: the two rules keyed to it — the ownership of branches, pull requests and CI above,
and § 11's `committed` placement — are each addressed to a person, and the value is derivable where
a rule does want it, from `rev-parse --show-toplevel` at each root with `.gitmodules` separating a
submodule from an ignored nested repository. Derivability alone does not retire a key — the code
root is derivable too and is configured anyway, because deriving it is *wrong* wherever the two
roots differ. What retires this one is the pair: nothing read it, and what it stated can be
established at the point a rule needs it.

### A project's code is not always one repository

```yaml
roots:
  code:                    # one path, as above, or a block of named roots
    app:
      path: "<a subdirectory>"
      host: { repo: "OWNER/APP", checks: [...] }    # § 2's block, this root's own
    site:
      path: "<another subdirectory>"
      host: { repo: "OWNER/SITE", checks: [...] }
      branch_model: { kind: in_place }              # § 10's block, where this root's differs
```

**The grain is per repository and not per project**, for three axes at once: the path above, the
host with its `checks` ([§ 2](05-s2-code-host.md#2-code-host)), and the branch model ([§ 10](13-s10-branch-model.md#10-branch-model)).
Measured on a project whose code is two repositories nested inside the checkout its skills run in
and ignored by it: the two share nothing but the host kind — disjoint check sets, a different
number of long-lived branches each, and a deploy that takes a ref on one side and no ref at all on
the other
([the measurement](../../../../docs/build-surface.md#a-verdict-is-a-command-a-root-and-a-condition)).

**The single form stays valid and keeps its meaning.** A project with one code repository writes
the path above, with `host` and `branch_model` at the top level; the reader resolves it to one named
root, under the key `code`, which is what a report names it by. The collection is what a project
with two writes, never a migration a project with one performs.

**An entry's `host` and `branch_model` are read key by key over the project's own.** A key an
entry states is that root's; a key it does not is the project's, read exactly where a single-root
project's is read. The slug and the `checks` beside it are what travel with the root they describe,
and `kind`, `landing` and the rest are ordinarily the project's.

**A fact some entry of several states is refused at the project level, with the roots named.** A
role asking for one answer where the configuration holds two is handed a stop and never the first of
them — [§ 2](05-s2-code-host.md#2-code-host)'s rule that absence of signal is not an answer. A fact no entry states is
not refused, there being one answer to give, and neither is any fact of a collection carrying
**one** root: every project-level read there is that root's, its entry's blocks included.

**A call is held to the root it stands in.** A guard, which is handed a call and no root key,
resolves the root whose path contains the call's working directory, the deepest where entries nest.
One root answers wherever the call stands. A call inside none of several is a configuration that
does not resolve for that call, named with the reader's stop and failing in the direction
[§ 7 → Which direction a guard fails in](10-s7-carrier.md#which-direction-a-guard-fails-in) states.

**No two entries may resolve to the same `host.repo`, and no two may name the same `path`.** Two
names for one repository is the defect this facet exists against, reached either by stating a slug
twice or by leaving it off an entry so that the project's own answers for both.

**A role handed a root key this block does not carry stops and reports, naming the keys it does
carry.** Which root a given work item belongs to is the item's own fact, read off it by
[§ 4.7](07-s4-work-item-facets.md#47-code-root), so the key reaching the rule above is the name this collection gives a
root and not a guess about one.

### A command root is not a code root

```yaml
roots:
  code:
    app:
      path: "<a subdirectory>"       # the code root, as above
      command_roots:                 # where a command of this root runs; absent means the code root
        web-client:
          path: "<a package root, relative to the code root>"
        api-service:
          invoke: "<the form a command in this root is run through> <command>"
      code_root_runs_nothing: true   # ⛔ no command is valid at the code root itself
```

**The directory a command runs in is a fact of its own, and no other key on this surface states
it.** Measured over six stacks: three run a verdict command somewhere other than the code root, and
one of the three has **no command valid at the code root at all** — two package roots, each with
its own manifest, and no manifest at the top
([the measurement](../../../../docs/build-surface.md#a-verdict-is-a-command-a-root-and-a-condition)).

This is not the collection above. That collection is per *repository*, for the three axes that
differ with one — the host, its `checks` and the branch model. These roots differ in the directory
alone and share all three, so a repository entry per package root would duplicate those blocks
identically and leave [§ 4.7](07-s4-work-item-facets.md#47-code-root)'s question of which repository an item belongs to
with no meaning; the alternative inside that collection is one entry whose `path` lies about where
commands run.

**Absence keeps today's meaning, and is the ordinary case.** A project whose commands run at the
code root states nothing here and is never asked for a root; no key of this block is ever required,
which is the obligation [the subsection below](#the-surface-is-resolved-beside-the-configuration)
puts on a change that makes one required.

**Every key here names which root it means.** The surface already carries a skills root and a code
root, so a third sense of the bare word would be read as one of those two at every site that states
it.

**A command root states `path`, or `invoke`, or both, and one stating neither is refused.** A root
with neither is the code root wearing a name.

- **`path` is the directory the command runs in**, relative to the code root — the package root
  with its own manifest, and the one a host workflow reaches by setting a working directory.
- **`invoke` is the form a command in this root is run through**, and it carries `<command>`
  **exactly once**. **A form carrying none is refused**: it would run and report a verdict having
  run something other than the command. **A form carrying two is refused as well** — a command run
  twice is a repair performed twice wherever the command is not the pure check it was taken for
  ([§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s distinction).
- `path` is absent where `invoke` reaches the root. One of the six runs its linters through a
  container exec, against a directory no checkout holds and named inside the image, which no path
  relative to the code root could state.

**A key of this block written with nothing after it is refused rather than read as the absence
it looks like**, by [§ 2](05-s2-code-host.md#2-code-host)'s rule for every key whose omission is itself an answer: a
`command_roots:` with nothing under it, a `path:` or an `invoke:` left blank, and a
`command_root:` written empty beside a command are each the same text as a key somebody meant to
fill in. A `command_root` that is written at all is reported as written, never as an omission: the
flag's stop below names a key the file does not carry, so a blank or a non-string value falls to
this rule instead.

**`code_root_runs_nothing` is held to being boolean and is read for neither truth nor
presence.** Read as truthy, `false` spelled as a word would stop every command in the project; read
as presence, the key written `false` would do it too. `false` is admitted and means what the
omission means, which is what lets an entry of the collection above override a `true` the project
states for every root.

**A key beside `path` and `invoke` is refused with its own name**, by the rule the collection above
states for a named root's blocks: it would be a fact about where a command runs that nothing reads.

**A command root is named across the project, and two code roots declaring one name are
refused.** A reference is written beside a command, and § 17's list is the project's rather than a
root's — so one name answering in two places would resolve a project-level verdict into whichever
repository happened to be read first.

**The block itself is one code root's: stated above several, it is refused.** A `path` here is
relative to *a* code root, so a block above two answers for neither. It is refused rather than
inherited because inheriting it makes both roots declare every name, and the rule above would then
fire naming a key neither entry carries. `code_root_runs_nothing` is not refused there, a boolean
above several roots being one answer they may legitimately share.

**What names a root is `command_root`, written beside the command and never inside it.**
[§ 2](05-s2-code-host.md#2-code-host)'s `mirrors` carries it, a job of a workflow carries its own, and § 17's
`command` carries it. **A directory is never a flag buried in a command**: buried, it is a fact no
consumer can read, and the guard that refuses a local run the host has already made then cannot
tell two roots' identically-named commands apart — in one of the six, `lint` is a fixer in one
package root and a pure check in the other, and that project's own guard declines to classify it
for exactly this reason. The rule is stated at the key and refused by nothing: a flag a project
writes inside a command is a flag some command legitimately takes, so a reader forbidding one by
name would refuse a verdict command that needs it. What a role is held to is the sweep that forbids
a directory flag inside a *role's* own text, whose reach and its limit are in
[`docs/single-source-of-truth.md`](../../../../docs/single-source-of-truth.md#what-this-sweep-deliberately-does-not-check).

**A command stating no `command_root` runs at the code root, and `code_root_runs_nothing: true`
stops that command with the roots named.** The flag is what makes the omission a question, and it
is not derivable from the roots that are listed: a project with a command root beside a code root
that also runs commands and a project whose code root runs nothing state the same list.

**The flag stops a command where it is about to run, and is not a refusal of the configuration**
— the one rule of this subsection that is not refuse-at-read. The gate
[the install step](62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out) writes
registers a `host.checks` entry of its own, mirroring a command **of the toolkit's** that runs at
the code root and names no package root; refused at the load, that entry would make this facet and
the install step mutually exclusive on exactly the projects the facet was written for. So § 2's
facet is not held to the flag and
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s list is: that section
states only commands a *role* runs for a verdict, and nothing the toolkit installs is registered
there. **A name no root declares is refused at the load on both.**

**The root an entry states is the root that produces the verdict anybody reads**, not merely a
root the command will run in. This is stated at the key, not refused by the reader — § 17's form
for its sibling rule that a verdict changes nothing: measured on the project whose linter, run from
the package root, does not reproduce the finding the host's own invocation reports, and nothing
tells those two roots apart mechanically.

**A command that could not be run in its root is reported against that root, and never retried
at the code root** — a container that is not up, a form whose target is absent. A root stated as a
`path` is held to existing, exactly as the code root above is; a root reached through a form alone
is reported **unestablished**, there being no directory for this surface's reader to test.

One pairing no check holds: a `path` here and the working directory of the workflow job mirroring
that command are two statements of one directory, and
[the comparison against the host's own definitions](05-s2-code-host.md#the-facet-against-the-hosts-own-definitions)
reads neither. What would close it is a reading of the job's own block.

### The skills root is where the role runs

**The skills root is the directory the role was invoked in. It is procedure, and this surface
carries no key for it.** It is where `.claude/mjolnir.yaml` is *found*, so it is needed before
any configuration can be read at all. The reader takes it as an argument whose default is the
working directory, which is how a role addresses a project it is not standing in.

This is not the inference the rule above forbids. A fact the configuration *could* state and a role
derives anyway is an inference — the code root's case. A fact no configuration can state is a
definition. The test is whether a project could have written the value down.

**A role reads what it resolved before it acts, and names it in its reply: the root, the file it
read there, the surface that file was held to, and each code root with the repository it
addresses.** The reader reports each of them, so this costs the role a sentence and no work. *Each* code root, because a role
naming one of several has stated a fact about the wrong half of the work; the reader reports them
keyed by the name the collection above gives each.

**That naming is the only guard, and it is weaker than a stop.** Run from a directory with no
configuration, a role stops; run from a *sibling project that has one*, it resolves that project
correctly and proceeds — and since the absolute code root is the configured `code` joined onto
the resolved root, every `git` and `gh` call then addresses the other project's repository. No
in-band test tells that apart from a deliberate run on that project, so the answer must be stated
where the person can see it, which is the reply and no line before it, by
[§ 8](11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role):
the person reads which project a run addressed once it has run. What such a run may write onto the other project's surface is held
apart: [§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#an-outward-text-names-only-the-project-that-owns-the-surface-and-the-toolkit)
refuses the session's own project's names there.

```yaml
# retired: roots.skills
```

**`roots.skills` is retired, and a configuration that still declares it is refused with the
key named.** It was read by nothing, and because the file is found *at* the root that key
described, the only value it could ever hold was the one it already held; a project that pointed
it at a subdirectory was ignored in silence.

### The surface is resolved beside the configuration

**A project that ships this surface is held to its own copy of it; one that only consumes it is
held to the installed plugin's.** The reader looks for the surface under the skills root, at the
path the plugin occupies in the tree that carries it, and reads the installed copy where the root
carries none. It is the surface that moves and never the configuration — a project's facts are
read where the skills root states them and nowhere else, so a tree carrying the configuration under
work keeps it.

**The copy is the part files in the directory beside its index.** The path looked for is the
index's, and every reader reads the surface as each part in that directory, in the order their
names sort, never the index, which lists the parts and states no rule. A copy with no such
directory is one file and is read as it stands.

The case this exists for is a work tree, and it is a correctness requirement. A harness serves the
plugin from one installed path, which is a checkout of the integration branch; a role runs in a
tree whose branch is somewhere else. Under § 10's worktree model those are two commits of one
repository, and holding the tree's configuration to the installed branch's surface refuses it for
every key the branch has not caught up to yet.

Measured on this repository: a key newly marked as required made the configuration unreadable in
every tree cut before the marker landed, and each guard that reads a configuration to decide what
to hold held every command to nothing, in a project that had configured them. In a project that
only consumes this surface, the rule above has nothing to prefer: it carries no copy of its own, so
it is held to the commit the install serves, and a key marked required there invalidates every
configuration written before it at the instant that commit lands — no install step run, no session
restarted
([the measurement](../../../../docs/configuration-surface.md#the-same-failure-in-an-adopter-which-no-resolution-rule-reaches)).
A guard saying it cannot read a configuration and a project that never wrote one are the same
silence to whoever is reading.

**So a change that makes a key required owes the configurations it invalidates, and no check
here can reach them**, they being files in repositories this one cannot open. The change states the
key's absent form in the same commit, and says in the record it lands with that configurations
outside this repository are now refused. This holds whether the key is made required by a marker
or by a rule of the reader: § 4.8 makes `carrier` required without a `# required` marker, for a
reason that section states. Which projects those are is not written down here: a repository this
one names is a fact about somebody else's work, and the convention against it is held by a check.

**A shape rule may not answer whether a key is written**, for the same reason. Requiredness is
the marker's question, checked before any shape rule runs; what a stated value has to *be* is the
rule's. A rule refusing absence as well states the marker's fact a second time, and the second
statement outlives the first exactly where the resolved surface stops marking the key — the tree
above.

The surface is one of the items a resolution names because two copies can answer the question, so
which one ruled is a fact about the resolution, not a constant a reader could have assumed.
