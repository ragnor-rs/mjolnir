## 34. The files that carry a version, and what cutting a release writes

```yaml
release:
  carrier: list | none         # required; absent_reason
  files:                       # required_when: release.carrier = list
    - path: "<the build file the version is declared in>"
      kind: regex
      pattern: 'version = "(?P<version>\d+\.\d+\.\d+(?:-SNAPSHOT)?)"'
      replace: 'version = "{version}"'
    - path: "<the changelog>"
      kind: changelog
    - path: "<a file quoting the current version to a reader>"
      kind: regex
      pattern: 'Latest: \*\*v(?P<version>\d+\.\d+\.\d+(?:-SNAPSHOT)?)'
      replace: 'Latest: **v{version}'
      optional: true
  publishes_packages: false    # required_when: release.carrier = list
  changelog_ci_owned: false    # required_when: release.carrier = list
  development:                 # optional: absent, a cut writes the version cut and nothing after it
    suffix: "-SNAPSHOT"        # required in the block; a non-empty string
    next: given | major | minor | patch   # required in the block
  announce:                    # optional: absent, a release is announced to nobody
    tag: "v{version}"          # the tag a release carries; required in the block
    readme: "<the front page>"   # the file with the "What's new" section; optional
    images:                    # optional
      command: "<the command that makes them>"   # required in this block
      dir: "<where they are kept>"               # required in this block
    page: true                 # whether a release page is published; optional
    changelog: "<the changelog>"   # required where `files` names no changelog
  absent_reason: "…"           # required where the carrier is none
```

The vocabulary an entry of `files` draws on, stated under the key it belongs to — the device
[§ 32](35-s32-a-status-that-moves-backwards.md#32-a-status-that-moves-backwards) and
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) already use, because a member of a
list sits at no path a marker can reach:

```yaml
release:
  files:
    path:     "<the file, relative to the code root>"
    kind:     regex | changelog
    pattern:  "<a regular expression carrying a version capture, where the kind is `regex`>"
    replace:  "<the matched span's replacement, `{version}` standing for the version being cut>"
    optional: false            # omitted, the file must exist — stated below, not marked
```

[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes) states what a target is; this section
states where a version is written. The two are different roles and the preconditions are the test: a
deploy names a target environment and is refused without an explicit go for a live one, while a
release names a version and is refused without landed work to carry it. The ruling is recorded
against the copy this facet was read out of
([the measurement](../../../../docs/configuration-surface.md#the-release-half-one-copy-that-arrives-as-data)).

It states no version scheme, no build file's syntax, no tag format, no package registry and no
publishing command. Two exceptions are ones a project opts into: `development.next`'s increment
rules, which apply only to three dotted numbers, and `announce.tag`, where the project writes its
own tag format. Each is
[the boundary](01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls)'s middle column read
against this role: the one copy this facet was extracted from arrives already written as data, so
what varies here is a project's file list and not its process.

The facet is absent-capable rather than required, which is where it differs from § 33's list. A
project that ships continuously cuts no version at all, and `carrier: none` with a stated reason is
how it says so. ⚠️ **`files: []` is the wrong spelling of that**: it reads as a project that cuts
releases and has not found the files yet.

### The files a version is written in, and the two kinds of edit

A version is written once, in as many files as carry it, and those files are configuration. The role
is handed `(path, kind, pattern, replace)` and performs the edit without reading what the file is
for.

| `kind` | what the edit is | what the entry states |
|---|---|---|
| `regex` | the matched span becomes `replace`, with `{version}` standing for the version being cut | `pattern` and `replace` |
| `changelog` | the version's section is inserted at the head of the entries | neither |

The list is ordered, and the order is the project's. Nothing here derives it: a project whose readme
quotes a version its build file declares has a file that must be edited after the one it quotes.

Where a changelog's entry goes is positional and this section declares no key for it: the entry is
inserted above the first thing in the file that looks like an entry of the same level, and after
whatever precedes it where there is none — with a blank line between. A heading abutting the line
above it is a heading the renderer does not read as one, and a file whose last line carries no
newline is otherwise run into by the entry. ⛔ **A changelog already carrying the version being cut
is a stop naming it** — a release somebody started, which nothing here merges into. One observation
is behind the level the insert looks for; the trigger for stating a key is a project whose changelog
keeps its entries at another level.

⛔ **A key an entry states that its kind never reads is refused with its own name, in both
directions** — a key the kind wants and the entry leaves out, and a key the entry carries and the
kind never looks at (a `pattern` beside a `changelog` entry). A key this section declares on no
entry is refused the same way, by the rule [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root) states for a
named root's blocks.

`pattern` carries a capture named `version`, and a pattern without one is refused where
it is written. The capture is what the role reads the *current* version out of — a pattern that
matches the version without capturing it leaves the role able to write a version and unable to say
which one it replaced.

The expression is the carrier's own engine's, so the spelling of a named capture is
`(?P<version>…)`. The copy this facet was read out of wrote the same capture in its own stack's
spelling, which this surface translates rather than accepts — the rule
[§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project) states for a slug. It is compiled
at the load, so an expression no engine can parse is refused where it is written.

⛔ **A pattern matching nothing in the file it names is a stop, and it stops before any file is
written.** A release with half
its files bumped is worse than a release not cut, because the half that moved is what every later
reader believes.

An entry that says nothing about `optional` names a file that must exist. The key's parent is a
list, so there is no path a default marker could hang on — § 33's position for its own `none` — and
the reader says in as many words that it is reading a value this section states.

The plan and the write are held to
[§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#what-refuses-the-release)'s gate too.

The strict direction is the opposite of § 33's ruling on `not_live`. There, a key read as absent
would make a live target not live and the failure is silent; here, a file this project does not have
and did not mark gets the release stopped with the file named, which is loud. The permissive reading
would let a path typo pass as a file that happens not to exist; one of three files in the copy
surveyed is absent in that project outright.

### The development version a cut is followed by

Between two cuts the files that carry a version still name the last release, so code developed
after it reports itself as that release. `development` states the step that closes the gap: after
the tag, every `regex` file is written with the next version and the suffix appended
(`0.3.0-dev` after a cut of `0.2.0`). **Absent, a cut writes the version cut and nothing after
it**, which is what a cut did before the key existed.

| `next` | the version the step writes, before the suffix |
|---|---|
| `given` | the one the person running the release hands in; with none handed in, the step stops and asks for it |
| `major`, `minor`, `patch` | the version the files carry, with that part incremented and the parts after it zeroed |

⛔ **The next version is never derived silently.** A version handed in is written whatever `next`
states, and the report names which of the two produced it. An increment rule applies only to a
version of three dotted numbers; any other scheme stops and asks for the version to be handed in. A
version handed in that is not after the one the files carry is a stop, and so is one already ending
in the suffix, which the step appends itself. Only three dotted numbers are compared. For any other
scheme, whether the version handed in is after the current one is reported as not established and
the version is written: no rule here orders a scheme the project has not stated.

**The suffix is accepted inside each pattern's `version` capture**:
`"version": "(?P<version>\d+\.\d+\.\d+(?:-dev)?)"`. A capture that takes the suffix in is what
lets a cut read a file between two releases. The file reads as `0.3.0-dev`, and the cut writes
`0.3.0` over the whole span, which drops the suffix. ⛔ **A pattern whose capture would not read
back the version the step writes is a stop before any file is written**: the step composes every
file's new text and reads each pattern over it first. A file left carrying a version its own
pattern cannot read is a file the next cut would refuse. A suffix matched *outside* the capture,
as in `(?P<version>\d+\.\d+\.\d+)(-SNAPSHOT)?`, is tolerated by a cut and stops this step.

What the step does not write follows from the same rule as the cut's: every `regex` file moves
together or none does, a file that cannot be opened for writing stops it before any is written, a
file marked optional and missing is skipped, and **the changelog gains no entry**, since nothing was
released. A file quoting the current version to a reader moves too, so between two cuts it quotes
the development version. Files carrying a version that already ends in the suffix are a
stop: the step follows a cut, and a tree already between two releases has had it.

### A version kept on a branch of its own, and its fixes brought back

Where a grouping states a `ref_prefix`
([§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)), a version's branch is
`<ref_prefix><version>`, composed by the one composition and read on the remote by
[§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s targeting rule. This role owns the branch's whole
life, and no step of it is done by hand:

| step | what it does, and what refuses it |
|---|---|
| **branch** | run when the person names a version to branch. It creates the ref on the remote at the remote default's tip under the claim's create-only lease, and reads the creation back. A ref that exists is refused by name, even behind the default, where a plain push would fast-forward it; a grouping stating no `ref_prefix` is refused naming the key. Every open claim of the version is named: each was cut from the default and stops at the finishing role, and the person decides each |
| **the default's next version** | on a branch cut from the default, the development step with the branched version: the files move from its development version to the next one's, and the change lands through the finishing role. The branch keeps the branched version's development version |
| **the cut** | where the remote holds the version's branch, the plan and the write are refused in a tree whose `HEAD` is not at that branch's remote tip, naming it, and nothing is written. The write lands on the branch as a change through the finishing role. The reply names the commit on the branch the tag belongs on, read off the remote with its files carrying the version; the tag stays the project's act. The development step after the tag runs on the branch too, in a tree at its remote tip, and moves it by a patch whatever `next` states (`0.2.1-dev` after a cut of `0.2.0`), so it never takes the version the default carries |
| **bring back** | after the cut, and on request, on a branch cut from the default: every commit on the version's branch since it forked that the default lacks, read three ways, since a squash landing of several picks defeats patch equivalence and may rewrite their messages: `git cherry`'s patch equivalence, the `(cherry picked from commit …)` lines already on the default, and whether the commit's patch already applies in reverse at the branch's head. Each is replayed with `cherry-pick -x`, the rebase shape [§ 2](05-s2-code-host.md#which-way-history-moves-between-an-item-branch-and-its-base) admits for a release onto the integration branch, so the change holds no merge commit and lands through the finishing role |

**What the bring-back does not carry is the version.** A commit that changes only version captures
is a version write, the cut's or the branch's development step's, and is named, not carried. In a
commit carrying more, a moved version capture is written back to the default's own before the commit
is kept, and a commit left empty is dropped and named. A merge commit on the version's branch
refuses the bring-back: a fix lands there as one commit. A conflict stops on the commit, left in the
change's branch to resolve by § 2's rule for an item branch; the carrier then commits it with its
`-x` line, which git writes only for a clean pick, and the default moving meanwhile does not refuse
the resumed pick.

**The branch is kept.** No role deletes a version's branch after its cut, and a release of a claim
pointed at one is refused: a later item of that version whose branch were gone would read as having
none, and be cut from the default.

### The changelog CI owns, which inverts the role

⛔ **Where `changelog_ci_owned` is true this role does not write the changelog, and says so rather
than skipping silently.** It is an absence that changes what the procedure *does*: a role that wrote
the file anyway would produce a conflict on every release. A release whose reply does not mention
the changelog reads as a release that wrote one.

The key is a project's statement about who owns the file and not a reading of the file. A changelog
CI writes and a changelog nobody writes look identical in a tree, and [§ 2](05-s2-code-host.md#2-code-host)'s rule
that absence of signal is not an answer is why this is configured rather than inferred.

A `changelog` entry stated beside `changelog_ci_owned: true` is refused where it is written, which
is earlier than meeting the contradiction with a version already spent.

### A release announced to a visitor

`announce` adds a front page to a release: a "What's new" section in a readme, images of the
released version, and a release page on the code host. Absent, a release writes and asks what it
would without the key. Stated, it names the tag's format and at least one of the three parts:

| part | what the step does |
|---|---|
| `readme` | writes the two or three changes a user would notice most, and every breaking one, in place of the section of the release before |
| `images` | runs the project's command on the released code, and keeps what it made in a directory of its own for each version under `dir`. The images the replaced section showed are removed |
| `page` | publishes the changelog entry for the tag, with the same images. A project whose host has no release pages can state it, and is told each time that none was published |

`images` needs one of the other two to be shown in. A command that spends or reaches a live
environment is refused, by [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)
and [§ 21](24-s21-a-command-that-could-open-a-session-on-a.md#21-a-command-that-could-open-a-session-on-a-live-machine).

**The step runs after the tag**, so the images show the tagged code and no commit goes between the
runs of [§ 56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases)
and the tag they were taken for. The tag stays the project's act: one missing on the remote stops
the step, and nothing here creates it.

**The command runs in a clean copy of the tagged code**, and two variables tell it where it is:
`MJOLNIR_OUT` is an empty directory it writes the images to, and `MJOLNIR_CODE_ROOT` is the
checkout the release runs from. Beside them it is handed the variables `environment.inherits` names,
less every name that reads as a credential. It prints one line, `captured: <version>`, naming the version it
read from the copy. ⛔ It is never told the version being released, since a command told it could
print it back. The images are of a demo project or made-up data.

| what came back | what the step does |
|---|---|
| the command failed, ran out of time, left no image, or left a file named as one that holds none | stops, naming the command and what it printed |
| a version other than the released one, or no such line | stops, naming both |
| no changelog entry for the version | stops. Where CI owns the changelog the entry is read on the default branch, and none is written here |

⛔ A stop publishes nothing, and an earlier release's images are never offered in place of the
ones that are missing. The tagged release stands.

**One question comes before anything is public**, put alone, with its header `Public: go?`. It
shows both texts and names every image, and it is owed whatever `publishes_packages` states.
[§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#an-outward-text-names-only-the-project-that-owns-the-surface-and-the-toolkit)'s
check reads text and cannot read a picture, so the question asks the person to look in the images
for private names, paths and data. ⛔ The approval is of those exact texts and images: one changed
character or byte is asked about again, and a declined or unanswered question leaves no branch
pushed, no readme changed and no page. The readme and the images then land as a change with its
own merge approval, and the page is published after that merge.

**The section stands between two lines the project places once**, where it wants the section to be.
Each is an HTML comment alone on its line: the first holds `mjolnir:whats-new`, the second
`/mjolnir:whats-new`, with one space on each side. The stop over a file without them prints both
lines, ready to copy.

The step replaces what is between them and writes the version into the first, so a second run
leaves one section. A file with no pair, half of one or two of them is a stop, never a place to
append. A section naming a newer version is left alone, as a fix release of an older version would
otherwise replace it. Where either version is not three dotted numbers, which one is newer is not
established and the section is left alone too: a person who wants it replaced takes the version out
of the first line.

**A page already there is named in the question** and changed only where the person picks that. One
that changed on the host after the approval is not overwritten. Where the readme's section is left
to another version, a new page is not marked as the latest release, and the question says so. An
image on a page is addressed at the commit that landed it and never at a branch, so a later release
that removes it from the tree leaves the earlier page as it was.

### What a release publishes, and what this section does not carry

⛔ **`publishes_packages` decides whether publishing packages is asked about**, which is
[§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s only admitted test for an
ask. A published package version cannot be reused, so the go is asked for per release, for this
release, with a previous one clearing nothing — the reasoning
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#the-three-shapes-a-target-is-reached-by) states for the one surveyed target that spends a
version for ever.

The tag is not what the ask is about. A tag can be moved and a published artifact cannot, so a
project that publishes no package and states no
[`announce`](#a-release-announced-to-a-visitor) reaches no ask here — not a claim that a tag is reversible, only that
the irreversibility this surface asks about is measured on the registry rather than on the ref.

Three things this section does not carry:

- **The audience and the register the changelog entry is written in** are
  [§ 8](11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)'s, per artifact, and this facet
  states no default for them.
- **Closing whatever the release corresponds to** is
  [§ 4.8](07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s question. In the copy surveyed a
  release and an iteration closed together, one to one — one project's coincidence, so this facet
  carries no vocabulary for the subset a release closes and the role reports what it did not close.
- **Which work a release carries** is read where a deploy's batch is read, by
  [§ 33 → The batch](36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)'s rule: the
  tracker's answer and the project's own command, neither alone.
