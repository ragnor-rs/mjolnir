---
name: cut-release
description: Turns landed work into a released version. Use when asked to cut a release, bump the version, tag a version, write the changelog entry, publish a version of this project, or announce one that is already tagged.
argument-hint: "[<the version to cut>]"
---

# Cut a release

The outcome is **one version, written in every file this project says carries one**, with the
changelog written or its refusal named, and everything the release did not do — a tag nobody made,
a package nobody published, a grouping nobody closed — named in the reply.

This role states no version scheme, no build file's syntax, no tag format, no registry and no
publishing command. Every one of those is the project's, reached through what its configuration
states, by
[`§ What the procedure models`](../../config/schema/01-what-the-procedure-models-and-what-it.md#what-the-procedure-models-and-what-it-only-names-and-calls).
No pattern, replacement or version-carrying file's path appears in this file: the one path below is
this toolkit's own carrier, which reads a project's.

The facet is
[`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes)
and this file states none of it again.

This is not the deploy role. That one names a target environment and is refused without an
explicit go for a live one; this one names a **version** and is refused without landed work to carry
it. The distinction is stated at
[`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes),
where both roles read it.

⛔ A part only some runs take is in `references/`, named where it applies with its condition, and
read whole before that step goes on wherever it holds: nothing a script prints stands in for it.
It is read unsubstituted: its commands' plugin-root placeholder stands for `${CLAUDE_PLUGIN_ROOT}`.

## 1. Resolve, and say what was resolved

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets release host language carriers test_tiers
```

⛔ In the same request as the reader, each a call of its own: step 2's `release.py`, its
`--skills-root` the directory this role was invoked in, where the invocation names no version. None
is acted on before the reader's `unavailable` list is read
([`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)).

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

⛔ A project stating `release.carrier: none` is a **stop naming that key** — no file here carries a
version, which
[`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#34-the-files-that-carry-a-version-and-what-cutting-a-release-writes)
makes a stated configuration rather than a gap, and never an invitation to go looking for a file
that might. It is also not a statement that nobody releases this project: somebody may cut one by
hand, which neither the configuration nor this role reports.

Which code root the files are in is § 1's, and the carrier below resolves it: a project with
several roots has a release per root, and the reply names which one was edited.

## 2. Which version

**Named on the invocation** — the argument is the version, as the project writes it.

**A version already cut and tagged**, where the project states `release.announce` ⇒ this run is the
announcement alone. Steps 3 to 8 and the development version are done and are not entered again: go
straight to [step 9's announcement](#the-release-announced-to-a-visitor), and the reply says that
nothing was cut. A tag pushed later, a changelog entry CI had not written yet and a second run for
one version all arrive this way.

**Nothing named** — ⛔ **ask, showing what every file carries now.** The reading is the carrier's:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release.py" --skills-root <the skills root>
```

What comes back is each file, which edit it takes, whether it is marked optional, and **the version
it carries at this moment**, read out of that file's own capture — the only thing this route learns
about a project's scheme.

- ⛔ **The version is never derived.** What the next one is depends on what landed, and no rule here
  has that as an input. Show what landed since the version the files carry, so the person answering
  chooses from evidence.
- **Two files disagreeing about the current version is a stop with both named**, not a majority
  to be taken.
- **A file whose pattern matches nothing is the same stop**, reported against the **pattern**,
  not the file: the file is there, and what is wrong is the configuration that describes it.

### A version kept on a branch of its own

⛔ Read [`references/release-branch.md`](references/release-branch.md) when the person names a
version to branch, when the project's grouping states a `ref_prefix` and the version being cut has
its branch on the remote, or when that branch's fixes are to be brought back: the branch step, the
cut from the branch and the bring-back are there, before step 4 plans anything.

## 3. Landed work is the precondition, and this role does not assume it

A release carries what has landed, and work that has not is not in it. Which items those are
is read where a deploy's batch is read, by
[`§ 33 → The batch`](../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#the-batch-and-the-two-ways-of-assembling-one-that-are-wrong)'s
rule: **the tracker's answer and the project's own command, neither alone**.

- **Where the project states no such command, the batch is reported as unread**, never as
  empty, by [`§ 2`](../../config/schema/05-s2-code-host.md#2-code-host)'s rule that absence of signal is not an
  answer. The release may still be cut; the reply may not say it carried nothing.
- **An open change under the version being cut is a stop for the person**, naming it.

### The full test suite at the head being released

⛔ **No version is written until the project's full test suite has passed on exactly this commit, or
the project states that it has no tests**, by
[`§ 56`](../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases). It runs before
the plan, in a clean tree at the commit being released, started in the background by
[`§ 2 → A check run and a wait for one are started in the background`](../../config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background). The items are the batch this step read:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_runs.py" run --skills-root <the skills root> \
  --root <the tree being released> --version <the version> --item <each item the batch carries>
```

- **It exits 0** ⇒ every suite passed at this commit, or the project has no tests. The plan and the
  apply are handed the same `--item` list, since a record taken for another batch is refused. A
  commit made after it moves the head and the suite is run again; the version bump this role writes
  is the one commit the record stands across.
- **It exits 5** ⇒ the person is asked what `question` states, and nothing else. Run it again as
  the question says: a paid suite's `--spends` call is itself what asks them, a workflow started by
  hand takes their answer under the flag the question names, and a no to either is `--refused`.
  ⛔ A silence is not a yes.
- **It exits 1** ⇒ a stop before anything is written. The reply names every refusal as it came
  back, each suite with what to do about it. A project stating neither its suite nor that it has
  no tests is refused here: put both ways to the person, and never write the reason for them.
- **It exits 2** ⇒ a stop, naming what could not be read.

⛔ **`says` is the one sentence about the suite.** It goes into the changelog entry of step 6 and
into the reply as printed, and this role writes nothing else about whether the tests passed.

## 4. The plan, which writes nothing

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release.py" plan \
  --skills-root <the skills root> --version <the version> [--item <each item the batch carries>]
```

Nothing is written by this step — it reads the tree and says, per file, what the edit would do and
whether it can be made at all.

| what the plan says | what this step does |
|---|---|
| every file holds | go on to step 5 |
| a file is missing and marked optional | **nothing** — that is the flag working, and the reply names the file as skipped |
| a file is missing and is not marked | **stop**, with the file named |
| a pattern matches nothing, or matches two versions | **stop**, with the pattern named |
| the changelog already carries this version | **stop** — a release somebody started, which this role has no standing to finish |
| the full test suite has not passed at this commit (§ 56) | **stop**, with every refusal named; step 3 runs it |

⛔ **A stop here comes before any write**
([`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-files-a-version-is-written-in-and-the-two-kinds-of-edit)): a
release with half its files bumped is worse than a release not cut, because the half that moved is
what every later reader believes.

## 5. Write the files, together

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release.py" apply \
  --skills-root <the skills root> --version <the version> [--item <each item the batch carries>]
```

Where the write lands as a change of its own, its worktree is claimed first and released once it has
landed, by [`§ 10`](../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes).

⛔ **One call, and every file or none.** The carrier re-establishes the plan, composes each file's
new text, and only then writes — so a plan that stopped wrote nothing, and the reply reports the
files it named as written.

The write is not atomic against a crash, as the carrier states in its own report: it can be
interrupted between two files. The reply names what was written, and an interrupted run is
reported as that, not as a release that did not happen.

A commit of this role's that is pushed has the checks its push starts run on it first, by
[`§ 18 → The checks a push starts, run here before it`](../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it),
started in the background, with what its `report` prints in the reply:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_checks.py" run --root <the tree being pushed> --skills-root <the skills root>
```

An exit of 4 is a branch in conflict with its base and no failure:
[`§ 2`](../../config/schema/05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does)
states what is done first.

## 6. The changelog, written or refused

⛔ **Where the project states that CI owns the changelog, this role writes none — and says so.**
That is the one absence on this route that changes what the procedure **does**
([`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-changelog-ci-owns-which-inverts-the-role)); writing the file
anyway would produce a conflict on every release. A reply that does not mention the changelog reads
as a release that wrote one.

**Where this role does write it**, the entry's language, register and audience are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)'s, per
artifact, read there and not defaulted here. A project stating nothing for that artifact has stated
nothing, so the entry is written to `language.repo` and the reply says the register was unstated.

What goes in the entry is what landed, read off the batch in step 3 — never off the diff's shape,
and never a sentence about the release having been cut, which is
[`§ An artifact states what is true now`](../../config/schema/03-the-loop.md#an-artifact-states-what-is-true-now)
applied to the one artifact this role authors. The entry closes on step 3's `says`, as printed.
Where CI owns the changelog the sentence goes in the reply alone.

## 7. Ask, once, where the act is the person's

⛔ **Before anything is published or tagged, step 3's record is read again at the commit being
released**, by
[`§ 56`](../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-refuses-the-release):
the version can land after another change did. That commit is the one carrying step 5's write, once
it has landed and been fetched:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release_runs.py" read --skills-root <the skills root> \
  --root <the tree being released> --version <the version> --at <that commit> \
  --item <each item the batch carries>
```

Exits 0 and 3 let this step and step 8 go on. ⛔ Exit 1 publishes and tags nothing, and the reply
names every refusal: step 3's `run` is taken again in a clean tree at that commit, then this read.
Exit 2 is the same stop, naming what could not be read.

⛔ **One question about packages, for this release, and `publishes_packages` decides whether it is
put.**
The test is
[`§ The loop`](../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)'s —
whether the act is the person's — and
[`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#what-a-release-publishes-and-what-this-section-does-not-carry) is
where this role reads the answer. An approval obtained for another version is not one for this.

| the facet says | what this step does |
|---|---|
| `publishes_packages: true` | **asks**, and silence is not a yes: nothing is published, the files stay bumped, and the reply says the question went unanswered |
| `publishes_packages: false` | **does not ask** — no package leaves this repository, and a question there is the interruption § The loop retired. What step 9's announcement makes public is asked about there |

**Show, in the question:** the version, every file that was written, what the batch says the release
carries, and that a published version cannot be reused. It is put alone, with the header
"Publish: go?", by [`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).

The publishing command is the project's and is not composed here. Where the project states one, it
is run; where it does not, the reply reports that the version is bumped and **nothing was
published**, naming it.

## 8. The tag, and what this role does not close

The tag is the project's act and this role does not invent its format. Where the project
states nothing about tagging, the reply says the version is written in the files and **no tag was
made** — never that the release is complete.

The tag is not what step 7 asks about: a tag can be moved and a published artifact cannot
([`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#what-a-release-publishes-and-what-this-section-does-not-carry)).

Closing whatever the release corresponds to is not this role's, by the same section: it is
[`§ 4.8`](../../config/schema/07-s4-work-item-facets.md#48-grouping--what-a-set-of-items-is-planned-into)'s question, and
this role names **the grouping it did not close**.

## 9. The development version, after the tag

Where the project states
[`§ 34`](../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#the-development-version-a-cut-is-followed-by)'s `development`
block, the files move on once the release is tagged, so the code developed after it does not
report itself as the release. ⛔ **After the tag, never before it**: a tag made after the step
names a development version as the release. Where it lands as a change of its own, that change is
claimed first and released once it has landed, by
[`§ 10`](../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes).

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/release.py" develop \
  --skills-root <the skills root> [--next <the next version>]
```

- **Exit 3** ⇒ the project states no development step. Nothing was written, and the reply says
  the files carry the released version.
- **`--next`** is passed only where the person running the release handed in the next version.
  Where `next: given` is stated and nobody did, the carrier stops and the version is **asked
  for**, never chosen here.
- **What the carrier reports is the reply's**: the development version written, the version it
  replaced, and where the next version came from, handed in or the project's rule. The changelog
  gains no entry, and the carrier says so.
- **A stop writes nothing**, the cut's own rule: a capture that would not read the suffix back, a
  file missing, files already carrying a development version. Each is named as it came back. The
  release itself stands, already tagged, and the step is what the person decides to remedy.

Where the project makes no tag, the step follows the commit carrying step 5's write, and the reply
says no tag was made: that commit is then the only mark of the released version in history, and a
step run before it leaves the release in no commit at all.

### The release announced to a visitor

⛔ Read [`references/announce.md`](references/announce.md) when the project states
`release.announce`, once the tag is on the remote: the "What's new" section, the images, the
question before anything is public, and the release page are there. A project that states none
announces nothing, and the reply mentions none.

## 10. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else). What this section
lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states
for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

Register and language are
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#the-reply-to-the-person-running-a-role)'s, with a table where the
content enumerates.

- **the verdict, as the outcome sentence** — cut · cut and not published · stopped, and on what;
- **the version, and the version it replaced** — never the new one alone;
- what was resolved — the project, the configuration file, and **which code root's files were
  edited**;
- **every file**, with what happened to it: written, skipped as optional and missing, or the thing
  that stopped it;
- **the changelog** — written, or **refused because CI owns it**, named either way;
- **step 3's `says`, as printed**, with the answer to each question it put;
- **what the batch says the release carries**, and **that the project's own command is its only
  source of candidates**, so that *nothing landed* and *nobody looked* are not one sentence;
- **whether the go was asked for and what it answered**, with `publishes_packages` named as the
  reason it was or was not;
- **the development version the files moved to after the tag**, the version it replaced and where
  it came from, or that the project states no development step;
- **the announcement**, where the project states one: whether the person approved it, the section
  and images that landed, and the release page's address, or that none was published and why. A
  stop names the command and what it printed;
- **what the release did not do** — no tag made, nothing published, no grouping closed, work
  still open under this version;
- anything that could not be established, **named rather than omitted**
  ([`§ 11`](../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish));
- anything that needs the person running this, **asked with the options**
  ([`§ Nothing is deferred`](../../config/schema/03-the-loop.md#nothing-is-deferred)): a version nobody chose,
  two files disagreeing about the current one, a file the configuration names and the tree does not.

## What this carrier is

```yaml
# carrier: release
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it).
