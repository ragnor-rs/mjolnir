## 2. Code host

```yaml
host:
  kind: github                               # required
  repo: "OWNER/NAME"       # stated, never inherited from the working directory; required
  checks:                  # the host's own runs, keyed by workflow name — never job name; required
    - workflow: "…"
      mirrors: "<local command>"   # the local command whose verdict this run duplicates
      command_root: "<name>"       # § 1's root it runs in; omitted where that is the code root
      parts: ["<local command>"]   # the commands it runs, each answered for by this run; omitted
                                   # where no part of it is run on its own
      triggers: "<event>(<types>) -> <ref>"  # what starts it; a list when there is more than one
      paths: ["…"]                 # the paths it watches, or the other sense below; omitted where
                                   # the workflow runs on every change
      not_locally: "<why>"         # why this command is not run on a session's machine; omitted
                                   # where it is
  run_checks_locally: true     # whether the checks a push starts run here first; default: true
  local_environment: "<command>"   # prepares what the local checks run with; omitted where nothing
  selection:                   # which checks a change runs; omitted where every change runs all
    mode: none | radius        # default: none
    watched_by_all: ["…"]      # the files that make a change large; stated with `radius`
    read_by_none: ["…"]        # the tracked files no check reads; omitted where there is none
```

Independent of the tracker. A project may keep its cards in one system and its code in another.

**This block is read per code root.** Where [§ 1](04-s1-roots.md#a-projects-code-is-not-always-one-repository)
carries named roots, an entry's own `host` is read key by key over this one, and the slug and the
`checks` beside it are the repository's rather than the project's — that section states the
resolution, what it refuses and the two keys no two roots may share.

**`checks` is the single statement of the host's workflows and jobs** — which runs exist, which
local command each one mirrors, what triggers it, and which paths it watches. Every consumer reads
it and none carries the facts itself: the preconditions the subsection below states, the reviewing
role driving those runs green, the finishing role refusing to merge without them, and the guards
that refuse a local check the host has already run. The facet is mandatory on a project whose host
runs anything; `checks: []` is the one legitimate absence and means every verdict is local — and
those verdicts are stated at
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts), this facet's complement.

**The mapping is configured, never inferred.** A run's name does not say which local command it
duplicates, so no consumer derives the map from the host at run time — the host is read only for
live state: which runs exist for this commit, and how each concluded.

**The key is the workflow name, never the job name.** Two unrelated workflows named their job
identically, and a job-keyed map refused a build on the strength of a check that only validated a
title. **An entry stating no workflow name has no key at all and is refused** — every consumer
reads this facet by that name, so entries without one collapse into a single answer and a refusal
then names a workflow the repository does not contain.

**No name twice: a second entry keyed on a name an entry already states is refused, with the name
in the refusal.** Measured with two entries differing only in `mirrors`: the configuration loaded
and `Config.mirrors()` returned two records both naming the workflow, so every consumer that
resolves by that name got one answer for two entries — each command mapping to *the `A run`
workflow*, which sends a reader to a name the facet states twice without saying which entry answers
for it. The check holding this facet to the host's own definitions reported zero problems in both
directions: two entries naming one definition each find a match, so neither direction sees the
repeat. So two statements of what one run mirrors are refused where they are written.

One command mirrored by two entries is a different shape and this rule does not reach it — the
per-command map resolves it to whichever entry comes **first in the file**, document order and not
sorted order, so a second entry's name is never reported. That one is
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s question from the other
end.

**`run_checks_locally` says whether the checks a push starts are run on the session's machine
before it**, by [§ 18's order](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it). It is `true` where nothing is stated. `false` is for a project
whose checks are too slow or too heavy for the machines its sessions run on: its checks are then
answered by the host alone. A value that is neither is refused.

**`local_environment` is the command that prepares what those checks run with**: a language
version, a checker, a package. It is run once before a pass, at the code root, and prints one
directory, which is put first on `PATH` for every check. The tests a session runs on its own
machine (§ 31) are prepared by it the same way. The versions it installs are stated where the host's
own workflows read them, and this key repeats none. Omitted, both run with what the machine has. A
blank command is refused.

**`not_locally` is the reason one command cannot be run on a session's machine**, written beside the
`mirrors` it is about, on the entry or on the job member. The reason is shown wherever the check is
named as not run, so a blank one is refused. On an entry whose commands are its `jobs` each member
states its own. A reason the project writes on an entry the install step registered is the
project's own, and an install keeps it.

**The comparison is the name as written, and case is not folded** — unlike
[§ 20](23-s20-the-sections-a-pull-request-body-must.md#20-the-sections-a-pull-request-body-must-carry)'s heading, whose own collision rule folds
it because a body spells a heading however it likes. A workflow name is held against the host's own
definitions character for character, so two entries differing only in case name two workflows a
repository may really both define.

**A workflow that changes its name takes a new file.** GitHub lists a run under the name its default
branch holds for that file, so on a change that renames a workflow in place the new name reads as a
check with no run until the change has landed.

An entry states one mirrored command, or the jobs that mirror several. The second form is the
subsection below; a second command written in a comment beside the facet is a fact the surface
does not hold under either of them.

**`command_root` names the directory the mirrored command runs in, and it is
[§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root)'s key.** That section states what a command root is, what
a reference resolves against and what an omitted one means; this facet's own fact is only that the
reference sits here, beside the command, because `mirrors` is one command stated whole. It is a
property of the command and not of the workflow, so a `jobs` member carries its own — the
subsection below.

**Where a project does control its own workflows, each mirrored command takes a workflow of
its own, or a named step of a job it shares with others**, by
[the subsection on shared jobs below](#several-checks-in-one-job-each-a-named-step). A workflow of
its own costs a machine, a checkout and an installation per command. A shared job pays for those
once, and is allowed because each result can still be read by the check's own name. A long check
keeps a workflow of its own: in a shared job the others would wait for it. The parts a long check is
split into may share one job of their own, since they wait only for each other.

**Absence of signal is not an answer.** A conflicted pull request produces zero runs; a
billing-suspended run fails in seconds having started no steps; a path-filtered workflow
legitimately runs nothing on a change outside its paths. An empty or silent check list reads as
*no answer* — never as green, and never as coverage.

### What a trigger states: the event, the types of it, and the ref

```yaml
host:
  checks:
    - workflow: "…"                                   # the key, as above
      triggers: "<event>(<type>, …) -> <ref pattern>" # one pattern, or a list of them
```

**Three parts, and the middle one is the optional one**: the event the host fires, the types of
that event the workflow listens for, and the ref the run is against, with `*` for any.
`pull_request -> main`, `push -> main`, `pull_request(edited, ready_for_review) -> *` and
`pull_request_review(submitted) -> *` are each one trigger.

The value is one pattern or a list of them, never a conjunction improvised inside one string.
**A second event kind is a second member of that list and never a second key**: a workflow
listening for a pull request and for a review on one has two triggers.

**The types sit inside the pattern rather than in a key beside it**, for two independent reasons.
A workflow with two events gives each of them its own type list, so a sibling key would be a second
list kept in step with this one by position — the shape this facet refuses one subsection down. And
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change)'s `counts_when` is stated in this same form
on a `checks_local` entry, which has no sibling to carry it: a key beside `triggers` would leave
one mapping stated in two vocabularies.

**An omitted type clause means the workflow's event block states no `types:` key**, and never
the host's default set for that event. The defaults differ per event and this surface does not
carry them; read as *the file states no filter*, the comparison is one the file answers by itself.
**So an entry whose workflow states a `types:` key states it here too.**

**A clause written empty is refused rather than read as that absence, and so is a type written
blank inside one.** `pull_request() -> *` is the same text as an entry that meant to state its
types and stated none, and `pull_request(edited, ) -> *` states a type matching nothing while
reading as a type somebody wrote.

**The types are a set, and their order carries nothing** — the host's own block is a list that
reads as one. What compares the two compares sets, so a reordering is not drift.

**The event vocabulary is the host's, and this facet neither enumerates it nor holds a name
against it.** Writing an event here does not make it one a workflow may listen to —
`pull_request_review_thread` is the measured case, a webhook the host sends and not a trigger a
workflow file may name. What refuses such a name is the host as the file loads.

**The ref is required, and `*` is how a trigger states that it filters on none.** An event the
host scopes by no ref — a schedule, a manual dispatch — is written `-> *` too, and that is the
whole of what this facet states about such a run: a cron expression or a dispatch input is stated
nowhere here. Every consumer of this key asks whether a run exists for *a change*, and a change has
a ref.

A consumer that cannot parse a trigger has no answer about the run, which the absence rule above
already covers.

### What a check watches, and the change that starts only some of them

```yaml
host:
  checks:
    - workflow: "…"
      triggers:
        - trigger: "pull_request -> <ref pattern>"   # the pattern, as above
          paths: ["…"]         # the script of the check, its test, and the files that test reads
          imports: ["…"]       # the code it reaches as a direct dependent; omitted where none
        - "push -> <ref pattern>"
    - workflow: "…"
      jobs:
        - step: "<the check's name>"
          watches:             # the same two lists, for one check of a shared job
            paths: ["…"]
            imports: ["…"]
```

**A trigger can state its own paths, so a pull request starts some checks and a push starts all.**
A `triggers` member is then a mapping: `trigger` is the pattern, and `paths` and `imports` are what
the check watches. Every reader of `triggers` gets the pattern back, whichever way it was written.

- **`paths` is required, and `imports` is stated where the check reaches code through another
  file.** The first is what the check reads by itself, and the second what it only reaches. A pull
  request that changes a file of either starts the check. A document or a configuration file the
  test reads is in `paths`, like code.
- **The lists stand on a `pull_request` trigger and on no other.** On a push they are refused: the
  full run after a merge is what finds a break the selection missed.
- **`paths` on the entry or on one of its jobs is refused beside them**, and beside a `watches`. It
  filters every event, the push included.
- **Two `pull_request` triggers of one entry state the same lists**, because the host has one filter
  for one event.
- **A check that is a step of a shared job states `watches` on its own member**, and its workflow
  states none. The host cannot filter a step, so its workflow starts where one of its checks is
  needed.
- **A check that states neither always runs.** A shared job with one such check is never filtered.
- **A list that lacks a file its check opens is a failure of that check** in the pass before a push,
  as [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#a-passed-result-that-stands-at-a-later-commit)
  states.

**`selection` turns this on, and is off where nothing is stated.** Under `radius` a pull
request starts the checks that watch a file it changes, and what runs on the session's machine
follows how much the change can break too, as the table below states.
`watched_by_all` is then required: the files that make a change large, which every check watches.
`read_by_none` names the tracked files no check reads. Its form is held, and nothing here compares
it with the files of the repository.

**The selection holds only where all of these are true, and everything runs where one is not:**

- `mode` is `radius`;
- `levels.radius.mode` is `read`;
- each workflow with a check that states what it watches also has a `push` trigger for the branch
  its `pull_request` trigger names. Where that one is a pattern, a `push` trigger states the same
  pattern, `*`, or a branch by its full name.

**Where it holds, the filter of the workflow file is `paths`, `imports` and `watched_by_all`
together, under `pull_request` alone.** For a shared job it is that of all its checks together, and
whether the host answers for one of them is read from that check's own lists.
Where the selection does not hold, the lists state no filter, and a file that carries one does not
agree with this facet.

**Which checks run, where it holds.** The radius is
[§ 57](60-s57-the-model-and-the-reasoning-effort-a.md#a-level-follows-what-the-change-can-break)'s,
the largest reading taken for the item:

| Radius | On the session's machine, before a push |
|---|---|
| `small` | the checks with a changed file in `paths`. Where no check has that file in `paths`, those with it in `imports` |
| `medium` | the checks with a changed file in `paths` or in `imports` |
| `large`, or a radius that was not read | every check |

A changed file in no list and not under `read_by_none` runs every check there too, since what it
reaches is not known. A check that states no list runs at every radius. On the pull request the host
reads the filter alone, so a small change also starts the checks that reach what it changed.

⛔ **A check left out was not run, and is never shown as passed.** Each is named with the radius and
the reason in the pass before the push
([§ 18](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it))
and on the change ([§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)).
`settle` ([§ 29](32-s29-the-hosts-run-operations.md#29-the-hosts-run-operations)) names those the
host's filter left out, with that reason alone, since no radius decided there. A list with a pattern
that cannot be read leaves nothing out.

**A shared job asks which of its checks to run in the last step of its setup**, and each check's
step runs where its name is in the answer. The host has no session's plugin, so the setup checks the
toolkit out first, and `<the toolkit>` is where:

```bash
python3 "<the toolkit>/scripts/host_checks.py" selected --workflow <the workflow> \
  --event <the host's event> --ref <the base, or the branch pushed to> --since HEAD^1 >> "$GITHUB_OUTPUT"
```

It prints `checks=` and the names. On a push, over a change it cannot read and for a base no full
run covers, it prints every name. The job's checkout fetches two commits, so that `HEAD^1` is there.

⚠️ **A host can hold a merge on a check a filter skipped.** GitHub leaves a required check pending
when its workflow did not start. Setup says so before it speaks of `selection`, and proposes no
filter where a check is required or where that could not be read. A trigger that names its branches
by a pattern other than `*` is such a case.

### A check red on the base, and the merges it holds

**Where the selection holds, a merge can break a check the change left out, and the full run on the
base is what finds it.** So that run is read, and a check red there holds every merge but the fix.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/base_runs.py" read --skills-root <skills-root> [--root <one code root>]
```

- **What is read is the newest result of each check on the base**, from the push runs there, newest
  first. A green run answers for each check in it. The jobs of a run are read only where it is red,
  to name the check and not the job it shares. A check that run did not reach is read at the run
  before it. A run that failed before any of its checks is red by its workflow's name.
- **A run that is cancelled, or not finished, answers nothing**, and the one before it stands. A red
  run being made again stays red by its earlier attempt until the new one ends.
- **One listing of the newest 100 runs is read, and one of the newest 500 where a check has no
  result among those.** A check with no result there is named, and holds nothing.
- **The start of an item names each red check and the commit it is red at.** A run not finished is
  named and holds nothing. A host that did not answer is named as not read.
- ⛔ **A red check holds every merge, whoever approves it**: the merge ask is withdrawn and
  `land.py` refuses, before anything is merged. One change is let through: one whose own head
  contains the red commit and passes that check there. That is the fix, or the revert. A merge made
  in the clone, with no change on the host, is held the same way.
- ⛔ **A fix or a revert whose own files do not start the check adds those files to
  [the check's lists](#what-a-check-watches-and-the-change-that-starts-only-some-of-them).** The
  lists missed them once, which is how the break landed, and the check then runs at the fix's head.
- **The hold ends when the newest result of the check on the base is green.** A failure the
  change did not cause ends the same way, once its run is made again and passes.
- **At a merge a host that does not answer is no green.** The ask and the merge wait until it does,
  and so do they where the jobs of a red run could not be read.
- **Where a project has several code roots**, the one read is the change's own, by the repository it
  names. A change of a repository the project does not state is not read.
- **Each break is recorded once, by commit and check**, beside the results of the checks a push
  starts, so how often a selection missed one can be counted.

Where the selection does not hold, every change runs every check, and nothing here is read.

### A workflow whose jobs mirror more than one command

```yaml
host:
  checks:
    - workflow: "…"            # the key, as above — a workflow's name and never a job's
      triggers: "<pattern>"    # the workflow's own event block; a job carries none
      paths: ["…"]             # the filter on that block, in either sense; omitted where it carries none
      jobs:                    # stated instead of `mirrors`, never beside it
        - job: "<the job's id, as the workflow file spells it>"
          step: "<the check's name, which is its step's>"  # only where the job is shared by checks
          mirrors: "<local command>"
          command_root: "<name>"   # § 1's root this job's command runs in
          parts: ["<local command>"]  # this job's command's own parts, as above
          paths: ["…"]         # this job's own filter, in either sense; omitted where it carries none
          watches: {paths: ["…"], imports: ["…"]}   # what this check watches, beside a `step`
          not_locally: "<why>" # why this job's command is not run on a session's machine
```

**The form is for a project whose workflows are not the toolkit's to reshape, and for checks that
share a job.** The first kind of workflow runs
several jobs behind one name, sharing one checkout and one build. Against one `mirrors` per entry a
consumer can answer only about the workflow: it cannot refuse a local run of one job while letting
another through, and a change touching one subtree reads as covered on the strength of jobs that
never ran for it.

**`mirrors` and `jobs` are exclusive, and an entry carrying both is refused.** An entry carrying
**neither** is a run the host makes that duplicates no local command, and is read as mirroring
nothing rather than as an entry with something missing.

**A key written with nothing after it is refused rather than read as that absence**, and that
covers `mirrors`, `jobs` and a path filter written as an empty list alike: an entry that meant to
state one of them and stated none is the same text as an entry that meant to state nothing. So the
exclusivity above is read on the key being there and never on its value — blank, a `mirrors`
beside a `jobs` list satisfies *states no command* and *states no second form* at once.

**A job's name is scoped by the entry naming its workflow, and is never a key.** A job's id is
unique within its own workflow file by the host's own grammar, and nothing looks a job up except
inside the workflow whose entry names it. A run is keyed on the workflow's name and on no other; a
check that is a step of a shared job is found by its workflow, its job and its step together.

**`mirrors` is one command, and a list of them is refused.** Several behind one workflow name are
its jobs, each stating the command its own run answers about — a list cannot say which job or which
filter a given command belongs to. Configurations written with a list stop loading.

Two members may name one job, where that job's steps mirror two local commands: the mapping runs
from a command to the job mirroring it, and it is many-to-one in that direction. Without a `step`
the two share that job's one result.

**`command_root` sits on the member and never on the entry**: the event block is the workflow's
and no job's, while the directory a command runs in belongs to the command. **An entry stating
`jobs` therefore states no `command_root` of its own, and one that does is refused**: it would read
as a default the members inherit, and nothing at the entry's level is inherited by a member.

**`paths` sits at the level the workflow file states it at**: the entry's is the filter on the
event block, and a member's is that job's own where the job carries one. **Neither is inherited
and neither overrides the other** — a command's run covers a change that is within both, and a
level stating no filter bounds nothing. Making one the other's default would turn the effective
filter into a derivation no check comparing this facet to the workflow files could perform.
**Which sense each level states it in is the subsection below's**, and the level rule holds
whichever sense a level is written in.

**`triggers` stays the entry's**, the event block being the workflow's and not any job's — types
and all.

**A generated gate takes a workflow file of its own, and an installer never appends a job to a
workflow it did not write.** A file of its own is removed as a file, and a later run can tell its
own artifact from the project's, while an appended job is a surgical edit to a file the project
edits too. **Where the file it would write already exists, the installer stops and names it**,
rather than appending to it or writing over it.

### Several checks in one job, each a named step

**A `jobs` member that states `step` is one check of a shared job, and the step's name is the
check's name.** The host returns a result for each step, so the check keeps a result of its own
while the job pays for one machine. Every reader names the check, and never the group alone.

- **A check name is used once in the whole of `checks`**, the names of the workflows included. A
  repeated one is refused, since a reply or a release list could not say which of the two it means.
- **Every member of an entry states `step` once one of them does**, a job with one command
  included. A member without one would be named by the workflow, whose result is red for another
  check's failure.
- **`paths` beside `step` is refused.** The host filters a workflow or a job and never a step, so a
  filter written there would state a run that does not happen. What one such check watches is its
  [`watches`](#what-a-check-watches-and-the-change-that-starts-only-some-of-them).
- **A tier of [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) names no workflow that holds steps**: its count is read
  from the whole log, where the other checks print theirs.

**The step in the workflow file has one form**, and the comparison with the host's definitions
holds each stated step to it:

- it runs unless the run was cancelled, and only where the setup succeeded:
  `if: ${{ !cancelled() && steps.ready.outcome == 'success' }}`, `ready` being the `id` of the last
  setup step. An earlier check's failure then stops no later one, and after a failed setup no check
  runs;
- where the check states `watches` and the selection holds, the condition may also name it among the
  checks that setup step selected, and in no other form:
  `if: ${{ !cancelled() && steps.ready.outcome == 'success' && contains(fromJSON(steps.ready.outputs.checks), '<the check>') }}`;
- it states no `continue-on-error`, under which the host reports a failure as a success;
- its name is on one step of the whole workflow, and each step that runs a command after the first
  stated one of its job is itself stated.

**Each check has one of the five readings
[a run has](#reading-a-runs-answer-and-what-a-failure-is), whatever the job's own
conclusion is**:

| the check's step | its reading |
|---|---|
| ran and passed | green |
| ran and failed | failed |
| was skipped, as after a failed setup | never started, with the setup step that failed as the reason |
| was cancelled before it started | never started, with the cancellation as the reason |
| was cancelled after it had started | stopped by a cancel |
| is not in the run | never started, with that as the reason |
| has a name two steps carry, or could not be read | not established, and reported as unread |

A job that is green while one of its checks never started is therefore not a pass, and a reader
that takes the job's conclusion for its checks is wrong in that case. A check that never started is
reported as not run, with its reason.

### A command that runs other commands, and the parts its run answers for

**A mirrored command that runs several tasks answers for each of them, and the facet cannot see
that from its text.** A task runner's whole suite and one of its tasks are two strings, and the
second is not a flagged form of the first, so a consumer matching the command alone reads a local
run of one task as a command nothing mirrors. **`parts` is where a project states which of them
the run answers for**, beside the `mirrors` whose parts they are — on the entry, or on the job
member that states it — and a consumer reads a part as that command: the same run, the same
triggers, the same filter.

- **A part the list does not state is not one**, whatever it shares with the command. Which
  tasks a runner's whole suite covers is the project's fact and not a derivation from a name, and
  a task outside the list is run here because no run answers for it.
- **Each part runs in the command's root and is matched as that root runs it**, by the
  resolution [§ 1](04-s1-roots.md#a-command-root-is-not-a-code-root) states for the command itself — a part matched
  in its written form would never recognise a call made through a root's `invoke` form.
- **`parts` stands beside a `mirrors` and nowhere else.** On an entry whose commands are its
  jobs, each member states its own, for the reason `command_root` sits on the member; and on an
  entry mirroring nothing it names parts of no command, which is refused rather than read.
- **Omitted is the stated absence, and `parts: []` is refused**: it is the same text as a list
  somebody meant to fill in.

### The two senses a path filter states, and why they are one key

```yaml
host:
  checks:
    - workflow: "…"
      paths: ["…"]           # the paths this run watches
    - workflow: "…"
      paths:
        excluding: ["…"]     # or every change but one whose every path this list matches
```

**A run's filter has two senses and a host writes both of them**: one names the paths a run
watches, the other names the paths it does not and runs on everything else. **The sense is the
value's shape and never a second key** — a list is the watching sense and a mapping under
`excluding:` is the other — so a level states exactly one of them and no consumer composes
anything. A workflow may filter in the excluding sense and in no other, and without it every
consumer would read that workflow as running on every change.

Two keys would be two filters free to disagree, the shape `mirrors` beside `jobs` is refused as one
subsection up. A translation is not available either: the complement of a glob list is not a glob
list, so an entry cannot restate an excluding filter as a watching one.

The host's own key for it is not what this states. That spelling is one key of one host kind, and
[the event vocabulary rule above](#what-a-trigger-states-the-event-the-types-of-it-and-the-ref)
keeps a host's names off this surface.

**What each sense answers about a change** — the two are not mirror images, the asymmetry being the
host's own:

| the filter states | the run covers this change when |
|---|---|
| the paths it **watches** | **at least one** path the change touches matches a glob of the list |
| the paths it **excludes** | **not every** path it touches matches one — a single path outside the list is a change the run covers |

So a change whose paths are not in hand is answered by neither sense: both readings are about the
whole set of paths a change touches, which is the *no answer* the table of answers below gives a
filter it cannot match a change against.

**An empty list is refused in either sense**, and so are a mapping carrying any key but
`excluding`, a mapping carrying none, and an `excluding:` written with nothing after it — each
refused with the key named, by the rule one subsection up that a key written blank is never read as
the absence it looks like.

**Both levels take either sense**, and the conjunction above is untouched: a command's run covers
a change within the workflow's filter *and* the job's, each level read in whichever sense it
states. The two levels need not agree on the sense.

### Where the host's jobs run

```yaml
host:
  runner:                 # where this project's jobs run, omitted where the kind's own answers
    label: "<the label every job of this project's workflows states>"
    concurrent_jobs: 1    # how many jobs the account's runners take at once
    budget_minutes: 30    # one job's budget, spent queued as well as running
    supersedes: "<the group a newer run retires an older one in>"   # or `per: pull_request`
```

**A generated workflow has to say where its jobs run, and `checks` above does not carry it.**
[A generated gate takes a workflow file of its own](#a-workflow-whose-jobs-mirror-more-than-one-command),
and a file has a `runs-on` whether or not anybody decided one. **Where the block is stated, an
installer writes it and chooses nothing** — the label, the budget and the group come from here, and
a literal of the installer's own beside a statement that disagrees with it is the drift this facet
exists against.

**The whole block is omitted where the host kind's own default runner is the answer, and that
absence is the ordinary case.** What that default is, the surface does not state — it is the
host's, as the event vocabulary is. What an installer writes for a project that states nothing is
its own template's label, which is where the per-kind fact already lives.

**Stated, the block states all three of `label`, `concurrent_jobs` and `budget_minutes`, and
none of them is defaulted.** Each is a measurement of an account rather than a preference about it.
`supersedes` is the one key whose omission is a statement: no run of this project's retires one
made for another event. A newer run of the same workflow for the same commit and the same event
retires an older one whatever this key says, since an event that runs a workflow again on an
unmoved head — a body edit, a review — answers what the older run answered.

**A named group is one group for the whole repository**, since the host's groups are: every
workflow written with it serialises with every other, across every pull request, and a newer run of
one cancels a running one of another. **`supersedes: {per: pull_request}` states a group per
workflow and per pull request instead**, a run no pull request started — a manual one — taking a
group of its own. The host kind writes that group as an expression, and the one text it stands for
is the kind's: an installer writes it into every generated gate, and the comparison below holds a
hand-written workflow's group to it as text.

```yaml
host:
  runner:
    supersedes:           # the mapping form, in place of a group's name
      per: pull_request   # the one value it takes
```

The account's capacity is on the surface because a host account may carry its own runners: where
they take **one job at a time**, a job's budget is spent **queued** as well as running. A short job
at the back of the line is **cancelled having never started** — no runner recorded, no step run, and
a conclusion on the pull request that reads exactly like a failing check. **So `concurrent_jobs` is
what gives `budget_minutes` its meaning**: at one, the key is a queue budget and not a run budget,
and a consumer meeting a cancelled run on such a project is meeting the queue rather than the
change. The reading itself is the subsection below's.

On a single-runner account the **number of jobs** a workflow splits into decides how long the queue
is, so one workflow per mirrored command is not free there: each checkout is also a place in the
line. Short checks that share a job take one place between them.

**A stated label is held to the host's own definitions**, by
[the comparison this section's last subsection states](#the-facet-against-the-hosts-own-definitions).
A job asking for a label its account has no runner for never starts at all, so a generated gate
carrying the wrong one is a check that never reports. The comparison fires only where the block is
stated: a project that states nothing has declared the kind's default, which this surface does not
enumerate, so there is nothing to hold a file to — a limit rather than a pass.

**A generated workflow grants its job token exactly what its steps read, and that is procedure
rather than configuration.** A job that checks the repository out holds read access to the
repository's contents and nothing more; a job that reads only the event payload holds no scope at
all. The first half is load-bearing on a private repository: there a token with no contents scope
cannot fetch, so the checkout fails before the check runs, and the run reads as a failure about the
change. A public repository masks it, anonymous fetch succeeding. Which half a file takes is read
off its own steps, never stated per project, so no key carries it.

### Reading a run's answer, and what a failure is

Procedure rather than configuration, stated here because the reviewing role drives these runs green
and the finishing role refuses to merge without them.

**Four preconditions, in order, and all four are required before anything here reads as green.**

1. nothing the change touches is uncommitted, and nothing committed is unpushed — an edit the host
   never received is an edit no run answered about. This is not the dirty-tree test, which § 6
   derives from the branch model and which `worktree` mode answers by reporting and continuing:
   a tree may legitimately carry files this change is not about, and what this precondition asks is
   whether the host has seen everything that *is*;
2. a run exists **for this commit**, not for the branch and not for an earlier push;
3. the run **executed steps**;
4. it concluded green.

Precondition 3 stands apart from 4 because a run whose billing is suspended fails in seconds having
started no step, and a conflicted change produces no run at all. **A precondition that fails is
reported as the step it was**, never folded into the conclusion. *No checks reported* is almost
always the conflicted case, and reads as *nothing to wait for* to anyone who has not been told.

#### A change's merge state is read before its runs

⛔ **Before any role lists or waits on a change's runs, it reads whether the change conflicts with
its base** — [§ 29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)'s `merge_state`, and the same
reading made first inside `runs_for_ref`, `conclusion` and `settle` wherever they are handed the
change. A conflicting change gets no run of its own event for its head, so the precondition that
fails is none of the five: it is the one before them, and it is reported as itself.

| Merge reading | What the role does | What it is never |
|---|---|---|
| **conflicting** | reports the conflict, resolves it on the change's own branch — the base merged in — and pushes, then reads the merge state again before any run is listed or waited on | a wait. ⛔ An empty run listing for this change is the conflict, never precondition 2 unanswered and never *nothing to wait for* |
| **uncomputed** | reads the merge state again: the host has not yet said, and a read is what starts its computation | clean, and never conflicting |
| **not conflicting** | lists and reads the runs under the four preconditions above | green, or a statement that the change may merge — which is the landing's own question |
| **not open** | reports the change as merged or closed and waits on nothing through it | uncomputed. ⚠️ Measured: the one host read answers a merged change's merge state as not yet computed for ever, so this reading is what keeps *read again* from being a loop |

⚠️ Measured twice in this repository: main moved under a change while a fix was pushed, the host
marked it conflicting and made no run for the new head, and a wait for the checks was started that
could never end.

**How a run concluded is one of five readings, and the two preconditions above are what divide
them.** One reading is green, one is about the change, and three are *no answer*, told apart from
each other because their remedies differ: one is waited for, one is read on the newest commit of
the branch, and one is read on another run.

| Reading | What the host's own record says | What it is never |
|---|---|---|
| **green** | the run executed steps and concluded green — preconditions 3 and 4 both met | a statement about any other commit, by precondition 2 |
| **failed** | it executed steps and did not pass: the only one of the five that reaches the change at all | ⛔ a *finding*. A run that executed a step and then lost its credential lands here too, and which of the two it is the paragraph below settles — from the log, never from the conclusion |
| **no answer, never started** | it concluded having executed no step — cancelled in the queue, billing suspended, a runner the label never reached | a failing check. ⛔ Reported as the queue or the environment it was, naming which |
| **no answer, stopped by a cancel** | it was cancelled after a step had started, and nothing in it had failed before: a person did it, or a session whose branch [conflicts with its base](#a-branch-in-conflict-with-its-base-and-what-its-session-does) | a failure of the change, a fix cycle, or green. ⛔ The runs of the branch's newest commit are read instead. A run ended by its own time limit is **failed** |
| **no answer, superseded — read the newer run** | a newer run of the same workflow, commit and event retired it, or of any event for the same group, which a `supersedes` arranges deliberately | an outcome of the code. ⛔ The consumer is sent to the successor, never to a verdict |

**The five divide on whether a step ran, whether somebody cancelled it and whether a successor
exists, never on whether the failure was the change's.** That second question is the paragraph
below's and it cuts *across* **failed** rather than splitting the table — a run that executed a step
and then could not reach a service is **failed** here and no finding there, and a reading that tried
to answer both would need the log, which is not a fact a conclusion carries.

A run that concluded without executing a step is no answer, and a run a successor retired
says *read the successor*. On the one host measured the three no-answer readings share a
conclusion — `cancelled` — and a job over its time limit is given the same word. What separates
them is the step count, a step that was cancelled after it had started, what the host says about
the job beside that, and the existence of a later run. **No consumer keys this reading on a
conclusion name alone**: the word is the host's, carried nowhere here, and one that means several
things cannot be the input. Where what the host says beside it cannot be read, the run is
**failed**. A consumer that reads the conclusion and stops has four of these five collapsed into a
failing check.

Which run to read is the table further down, a different question: that one answers whether a run
exists for this command and this change; this one answers what the run it named concluded.
**`reached` is the input to this reading and never a substitute for it.**

**An environment failure is not a finding.** A run that could not start, an absent credential, a
service the runner cannot reach: each is a fact about where the check ran. Their remedies are
opposite — one is fixed in the diff, the other outside it — and in a log they look alike. Which
failure is a finding however it shows is [§ Nothing is deferred](03-the-loop.md#nothing-is-deferred)'s.
A role says which it has, and **an environment failure consumes no fix cycle**.

**A cap of three fix cycles on the pass, then stop and ask**, with the options and what each
costs. **The cap counts the pass and not a particular red answer**: scoped to one answer, a loop
that turns each red into a different red is unbounded. The cycles count what the host's runs
showed. A check that failed on the session's own machine consumes none, and has
[a bound of its own](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it).

**Never sleep, and never wait in a loop of the role's own.** The wait for a run is [§
29](32-s29-the-hosts-run-operations.md#the-run-operations-and-what-each-absence-does)'s `settle` or `conclusion` asked to wait, which
reads the host on a fixed schedule within the request budget that section states. The wait for a
merge a person makes on the host is its `await_merge`, on the same terms. Each of them [goes in the
background](#a-check-run-and-a-wait-for-one-are-started-in-the-background). ⚠️ No read is
free: every session on a machine spends one account's limits, so the host's own watching client,
which reads every three seconds, is not used either. A sleep worth writing is refused at the start
of a command anyway. A role's own re-listing loop is the poll this rule refuses, and its failures
are silent: a watcher that cannot reach the host reads as *no runs yet*.

**An up-to-date verdict is not a run.** A job reporting nothing to do and a cached pass have both
answered about an earlier state; by the rule above that is *no answer* for this commit, and the
honest report is that the check did not run.

**Where a job mirrors the command in hand, the job is what all four are read on.** A workflow's
run concluding green says nothing about a command whose job was skipped, filtered out of the run or
never started.

**What a consumer answers about a mirrored run is one of four values, and only one of them may
be read as coverage.** This facet states which run answers for a command and what reaches a given
change; the host states how that run concluded. **The three that are not coverage are each
reported as themselves rather than folded into one** — their remedies differ: a conflicted change
produces no run at all, and a reader told *no checks, go ahead* is sent to run a suite whose result
cannot land.

| Answer | What it is | What it is never |
|---|---|---|
| **reached** | an entry mirrors the command, a trigger of it fires on this change — its event, the type of that event, and its ref — and every stated path filter admits it, each in [the sense that level states](#the-two-senses-a-path-filter-states-and-why-they-are-one-key), so this run is the one to read | green. How it concluded is the host's, under the four preconditions above, and this answer is one of their inputs rather than a summary of them |
| **out of scope** | an entry mirrors it, and no trigger of it fires on this change or a filter excludes it — no path it touches within a watching filter, or every path it touches inside an excluding one — so the host legitimately runs nothing and the local verdict is the only one there is | a failure, and never something to wait for |
| **no answer** | nothing to read, or nothing to read it against: `checks: []`, no entry mirroring this command, an entry stating no trigger, or a change whose own event type or paths were not established against an entry that filters on them | coverage, by the absence rule above |
| **unreadable** | an entry mirrors it and states a trigger or a filter no consumer can parse | an answer about the change. The remedy is the configuration, and a local run does not supply it |

**Each of the last three reads as *run it here*, and none of them as covered** —
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#whether-the-hosts-verdict-covers-this-change)'s fail-closed arm at this facet's end of the
mapping. **`reached` outranks the other three wherever more than one trigger could answer** —
a command two entries mirror, and a workflow whose own `triggers` list has several members: a run
that reaches this change exists, so there is something to read, and what it concluded is still the
host's to say. **Both cases take the same ranking**; a consumer applying it to one and not the
other answers two ways about one configuration — measured as exactly that, two triggers reading
`reached` split across two entries and `unreadable` written as one entry's list.

**The path filters rank the other way**, the levels being a conjunction: a command's run covers
a change within the workflow's filter *and* the job's, and a pull request also within what the check
[watches](#what-a-check-watches-and-the-change-that-starts-only-some-of-them), so one level admitting says nothing while the
other excludes, and what the ranking decides there is only which of the three non-covering answers
to report.

### A check run and a wait for one are started in the background

⛔ **Every run of a check on the session's machine, and every wait for a run or for a merge, is
started with the harness's background option, however short it is and whichever role starts it.**
The role goes on with what does not depend on it, and takes it up again when the harness says it
has ended. While such a call holds the turn nothing reaches the session: neither the person, nor
the news that its branch cannot be merged any more, so the run finishes on a commit that is
already out of date.

| What is held | The commands |
|---|---|
| a check run | `local_checks.py run`, `local_tests.py run`, `scenarios.py run`, `release_runs.py run`, `performance.py measure`, and a command an entry of `host.checks` mirrors, made in the root the entry states, one of its parts included |
| a wait | the runs port's `settle` and `conclusion` where they are asked to wait, its `await_merge`, and `enforce.py wait` for a place |

A command the project names in
[`already_run.never_guard`](21-s18-the-guard-on-a-command-the-host-has.md#what-may-be-guarded-and-the-two-ways-a-refusal-stands-down)
is no check run here, though it extends a mirrored one: it repairs what it judges.

⚠️ A place on an [exclusive resource](13-s10-branch-model.md#exclusive-resources) that such a call
takes ends as the resource's `background_end` states. Unwritten, that is the lease's `ttl`, however
soon the check ends, so a resource a check claims states `process` or `probe`.

A command that only reads what is kept, such as `report`, `read` and `plan`, and `settle` or
`conclusion` not asked to wait, answers at once and is made as any other call.

The guard on a shell command refuses one of these made without the option, before it takes any
place, and names the option. An `&` in the command is not the option: the harness is told of no
end, and the session is not brought back. ⚠️ A call an agent makes is let through: the harness
brings a session back when its background command ends, and it does not bring back an agent that
has ended its turn. So an agent makes the call in the foreground, and ⛔ the session
dispatches the agent itself in the background wherever the harness offers the choice, since a
session waiting on it directly is no more free than one waiting on the check.

### A branch in conflict with its base, and what its session does

**A check judges a commit, and a commit that cannot be merged is judged for nothing.** So whether
the work still merges into its base is read by git while local work runs: once before it starts and
every 30 seconds after. The base's newest commit is read from the remote and shared by every session
of the clone for 15 seconds, so a landing is seen within 45. The merge is tried without touching the
tree, the index or a branch, and edits that are not committed count as part of the work.

| Answer | What it means | What it does |
|---|---|---|
| **clean** | the work merges, whether the base moved or not | nothing: what runs goes on, and its results stand. A branch that is only behind is not stopped |
| **conflicting** | the files named cannot be merged | ends the work this section lists, at once |
| **unread** | the remote did not answer, or git could not try the merge | nothing is stopped, and why it was not read is printed once. ⛔ Never read as clean |
| **not read** | there is nothing to hold it against: a merge or a rebase is in progress, the branch is one work merges into, it has landed, or the project has no remote | nothing |

**What ends itself on a conflict**, each naming the branch, the base's commit and the files. Every
message on a conflict names the first 20 files and counts the rest, so that what follows them is
read:

| The work | Its exit | What it leaves |
|---|---|---|
| `local_checks.py run` | 4 | no process and no held place, no pass kept and none counted as failing. A check that had finished keeps its result for that commit |
| `local_tests.py run` | 4 | no process and no record |
| `scenarios.py run`, while a suite runs here | 7 | no process and no result; no other suite is started |
| `enforce.py wait`, for a resource the full local pass claims | 4 | no place held and none in line, so the next session moves up |

**A wait for the host's runs reads the same** on every pass, by the commit it waits on: `settle`,
and `conclusion` for a run `host.checks` states. On a conflict it cancels the runs of that commit
that are still going and ends as conflicting. A base it could not read is said under `base_unread`,
and the wait goes on.

⛔ **Such an exit is no failure**: it counts towards no limit on failing passes or fix cycles, and
nothing is concluded from what had run. The session does this, in this order:

1. stops what else judges the old commit, its runs on the host included, by [§ 29's
   `cancel`](32-s29-the-hosts-run-operations.md#a-cancel-carries-no-go-and-what-holds-it), and starts
   nothing new on it;
2. lets an agent that is writing code or tests finish, since a conflict cannot be resolved while the
   files are being edited, and commits the work;
3. merges the base into the branch, resolves the conflict and commits, by [the way history moves
   between the two](#which-way-history-moves-between-an-item-branch-and-its-base);
4. takes the local checks on that commit, which read the base again before they start;
5. pushes, and waits for the runs of the new commit. No result of an earlier commit is judged.

One check run with `--check` while the merge is in progress is not stopped: it is how a resolved
file is tried before the commit.

**What each running agent is owed.** An agent that only reads judges the old commit, so it is
stopped at once. One that can write is never stopped for a conflict:

| The agent | What the session does with it |
|---|---|
| `mjolnir:critic` in any of its uses, `mjolnir:planner`, `mjolnir:researcher`, and the harness's own read-only `Explore` and `Plan` | stops it before the merge, and dispatches it again on the new commit. ⛔ What it had said is no verdict and no review round, and what it had half written is no finished document |
| `mjolnir:web-reader`, and another that reads outside the repository only | lets it go on: what it reads did not change |
| `mjolnir:test-writer`, and every agent that can write or whose reach is not known | waits for it, and commits what it leaves before the merge. One whose brief only had it read may be stopped |
| an agent of another session | nothing: that session reads its own branch |

⛔ **While a branch is in conflict, or its merge is being resolved, no agent that can write is
started, and none that has ended is sent a message that sets it going again.** The base is merged in
only over a tree with nothing uncommitted and no such agent running, and a base that conflicts only
once the agents to be stopped have ended. A hook refuses each of these.

**How a session that runs no check hears of it.** A hook reads the branches of the claims the
session holds, uncommitted work included:

| The session | When it is read | What happens on a conflict |
|---|---|---|
| is working | after a tool call, where a minute passed since the last reading | the session is told once for each pair of commits: the files, the agents to stop and to wait for, and the `cancel` |
| ended its turn | every 30 seconds for 1 h 50 min | the host's runs are cancelled, and the session is brought back with the same message. Later than that, it is told at its next tool call |
| waits on a question to the person | the same | the host's runs are cancelled at once, and the message arrives with the answer |

A headless session is not watched between turns, since its run would not end. The watch ends too
where no branch the session holds has work left to merge. A conflict the session
was told of does not bring it back again. A base that could not be read is said once and stops
nothing.

### How a pull request lands

```yaml
host:
  landing:
    method: squash | merge_commit | rebase     # how a pull request lands; required
    delete_branch: host | procedure | never    # which side deletes the remote ref afterwards; required
    approval_covers: commit | content          # what a merge approval covers; default: commit
    admin_override: refused | allowed          # whether a merge may override the host's protections; default: refused
    protected: ["release/*"]                   # branches held beside the integration branch; default: []
    bases: ["release/*"]                       # branches a pull request lands on, beside the integration branch; default: []
    unrecorded_merge: deny | prompt            # what a merge no approval covers gets; default: deny
```

**Stated, because the roles that land a change read it and the shape of `main` is not a reading.**
The finishing role names a method in the merge it performs and passes a squash subject under one
of the three values and not the others, a commit-message check meets one message or many depending
on which it is, and whatever prunes a landed branch reads `delete_branch`. **None of them infers
it.** A linear history is equally consistent with squash and with rebase, so the inference is a coin
toss that reads as a reading.

**The facet is mandatory and has no absent case**, for § 10's reason: a project that lands changes
some other way has a different `host` rather than a different shape of this key. A host offering
**one** method only still writes the method down — what is absent there is the project's *choice*
and not the fact, and a host setting changes under a project without the project noticing. A method
imposed by a **policy outside the repository** is written down too: the configuration states the
fact a role reads, and where the decision was made elsewhere this is a copy of it rather than a
second authority over it. **What imposed a fact is not where a role reads it** — the same reason
`checks` names a workflow rather than restating what it runs.

**What the host permits is read from the host and never restated here.** A host's allow-flags say
which methods are *available*; this key says which one the project lands by. Measured here: all
three are permitted and one is used. What they make together is a one-directional check — **the
configured method has to be among the methods the host permits, and one the host forbids is
reported before the merge is attempted rather than by the host's refusal.** A host permitting more
than the project uses is the ordinary case and is no finding. No gate holds that comparison, the
answer being on the host and free to change while the tree does not; the reader holds the *value*
to the alternation above and nothing further, and the comparison belongs to the role that merges.
It is a read of the repository and not of the change, a pull request carrying no merge-permission
field at all. **The procedure does not write the host's setting either** — narrowing what a host
permits is repository administration, not a step of landing a change.

**`delete_branch` names which of the two acts, because both acting is an error and neither acting
is a configuration.** Where the host deletes on merge the procedure must not also ask: a second
deletion is refused, measured as `422 Reference does not exist` against a ref deleted a moment
earlier, and a refused call reads as a merge that did not finish. Where the host does not delete,
nothing happens unless the procedure does. **`never` is a real value** — the host's flag off and the
procedure not deleting is the state a repository is in before anybody decides.

It reaches the remote ref and nothing else. The local branch and the tree are
[§ 10](13-s10-branch-model.md#the-claim-on-a-work-item)'s release, which no host setting touches; a ref the host deleted
is one of the ways a landed claim stops existing, and that release's own test is *landed or held
here* either way.

**`approval_covers` is read by [§ 7's guard on a
merge](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) and by nothing else.** `commit`
is the rule stated there. `content` keeps an approval across a push that leaves the change's diff
against its base the same — the base merged in without a conflict is the case. What is compared is
every line of the diff but the line numbers and blob names. **A diff that could not be read whole
keeps nothing**: a binary file it does not show, a commit the host no longer answers for, or a size
the host refuses. What it does not see is position: one hunk moved between two places whose
surrounding lines are identical reads as the same diff.

**`admin_override` and `protected` are read by the same guard and by nothing else**, and each widens
or narrows a route [§ 7 → Every route to a
merge](10-s7-carrier.md#every-route-to-a-merge-is-held-to-the-one-record) names. `refused` is the
value a project stating nothing gets: an override of what the host holds the integration branch to
is a merge the host's own protections did not admit, so it is one the project says it allows rather
than one the guard assumes. `protected` adds branches to the integration branch, which is derived
and never stated here, and a glob in it is matched against the whole branch name. `protected` also
widens what [the direction rule](#which-way-history-moves-between-an-item-branch-and-its-base)
holds: a local merge into a branch it names, and a push onto one, are held to it as the integration
branch is.

**`bases` says where a change lands when that is not the integration branch alone**, and a role that
reads landed work reads it on every branch the list matches as well as on the integration branch.
Some projects merge each change into a grouping branch and move the integration branch only at
release, by a fast-forward or a rebase of the grouping branch, by [the direction
rule](#which-way-history-moves-between-an-item-branch-and-its-base); a merge of it is what history
written before that rule may still carry. Read on the integration branch alone, the weeks between
two releases show no landed work. Each glob is matched against the whole branch name, on the
remote's copy where the integration branch is read there. **A change is counted once, on the first
branch it landed on**: a commit reached from several branches is one change, and a merge whose other
parent is already on one of those branches' first-parent history only moves landed work between
them, so it is not a change of its own. An empty list, which is what a project stating nothing gets,
reads the integration branch alone, exactly as before the key existed. It is not `protected`: one
says where a local merge is held and the other where work lands, and a project may state either
without the other.

**`unrecorded_merge` is read by the same guard and by nothing else**, and what each value does is
[§ 7's](10-s7-carrier.md#a-merge-put-to-the-person-at-the-prompt-and-the-record-it-leaves) to state. Per
repository, as `approval_covers` is: a repository the project states nothing about gets `deny`.

**A reader of this key reads what to expect, never what it may refuse to handle.** The method is
the project's convention and not a guarantee about a given ref: a check told `merge_commit` still
meets a squashed message the first time somebody merges by hand. So § 10's landed reading keeps
**both** of its tests — content, then the host's own record — and gets no cheaper for the method
being stated.

### A release page on the host

`host.kind` decides whether the host has release pages. `github` has them, and one is made only by
the announcing command [§ 34](37-s34-the-files-that-carry-a-version-and-what.md#a-release-announced-to-a-visitor)
states, once, with the host's option that refuses a tag that is not there. On any other kind no page
is attempted: the command says that none was published and names the kind, and the rest of the step
goes on.

### Which way history moves between an item branch and its base

**History moves one way: the base is merged into an item branch, and nothing is merged onto a
held branch.** A held branch is the integration branch or one [`protected`](#how-a-pull-request-lands)
names, which are the branches a change lands on and the branches a release moves between.

| where the history moves | how | never |
|---|---|---|
| **into an item branch**, from a base that moved or that it conflicts with | the base merged into the item branch, the conflicts resolved in that merge, and the branch pushed | a rebase of a pushed item branch, which rewrites published commits and needs a force push |
| **onto a held branch**, a change landing | the host's merge of the change, by `method` above | a merge commit, under `squash` and `rebase` |
| **onto a held branch**, from its own remote | a fast-forward, `--ff-only`, or for a pull `--rebase` | a pull or merge stating neither, which writes a merge commit wherever the local branch moved |
| **one held branch onto another**, a release onto the integration branch | a rebase or a fast-forward | a merge commit |

**The item branch takes the merge, because it is the branch nobody else lands from.** Its commits
are what a change's reviewers read and what a recorded approval names, so rewriting them invalidates
both; the merge commit it gains is squashed or rebased away when the change lands under `squash` or
`rebase`. ⛔ A role that meets a conflict merges the base in and pushes, and never asks a person to
run a force push for it.

**Under `merge_commit` the host's merge of a change is the one merge commit a held branch takes.**
That is the project's stated method, and the reader admits it rather than refusing it: the method is
a choice of how a change lands, and an adopter states it. Every other merge commit is refused as
under the other two methods — a local merge or pull stating no linear form, and a push carrying a
commit with two parents that no held branch on the remote holds yet. A fast-forward of one held
branch onto another carries nothing new, so it passes. The configuration reader says which of the
three applies, under `history` in what it prints.

[§ 7 → Which way a branch's history moves, held at the call](10-s7-carrier.md#which-way-a-branchs-history-moves-held-at-the-call)
states the guard that holds both rules and what each of its refusals names.

### What a pull request title opens with

```yaml
host:
  pull_request_title:            # what a title opens with; omitted where it opens with no reference
    reference: "[KEY-<number>]"  # one work-item reference, `<number>` where the identifier goes
    repeated: true               # whether a title may open with more than one of them, in sequence
    into: ["release/*"]          # the base refs a title is held on, `*` for every pull request
```

**One fact with two readers.** The finishing role **writes** a title and a host gate **refuses**
one. Two statements of one rule drift in both directions — the gate refusing what the role
legitimately writes, or passing what it should refuse — and the second is the direction nothing
reports.

**The block is omitted where a title opens with no reference, and that absence is a
configuration.** A project whose titles are prose gets **no gate**, and nothing holds its titles to
anything; a reader asked what a title must open with answers *nothing is stated* rather than
*anything is allowed*.

**This is not [§ 3](06-s3-tracker-port.md#the-operations-and-what-an-absent-capability-does)'s closing reference.**
`link_for_close` is what closes the item when the branch lands, and § 6 already states that the
title carries it on one tracker. On the project carrying this gate the closing form rides in the
body, while the title's reference closes nothing — so a project may state either, both, or neither,
and a reader collapsing them refuses a title that is correct under both rules.

**What each key states, and what is refused:**

| Key | What it states | What is refused |
|---|---|---|
| `reference` | one reference, with `<number>` standing where the work item's identifier goes | a value stating no `<number>`, which no role could render a title from, and one stating it more than once, which says nothing about which identifier is which |
| `repeated` | whether a title may open with more than one reference, in sequence | the key's absence, and any value that is not a flag — a string reads as true whatever it says |
| `into` | the base refs a title is held on, in the ref vocabulary [a trigger](#what-a-trigger-states-the-event-the-types-of-it-and-the-ref) already states, `*` for every pull request | an empty list, which is a gate that never fires while reading as one that does |

**Stated, the block states all three, and none is defaulted** — § 2's rule at
[`runner`](#where-the-hosts-jobs-run) one subsection up: each is a fact about a project rather than
a preference about it. A project may close **two items at once** on one pull request, and its titles
then open with two references in sequence; a `repeated` defaulted to one would refuse what the
finishing role there legitimately writes. `into` is required for the reason a trigger's ref is: a
project may hold titles on its release branches only, and a pull request into the trunk then gets no
title gate at all.

**The arrangement is procedure, and only the reference is configuration.** References come in
sequence with nothing between them, then one space, then at least one further character; a project
needing another arrangement states a `reference` the arrangement still composes.

**`<number>` is a run of digits, a stated limit.** Whatever else an identifier carries is constant
for a project — a tracker's own project key, for one — and is written into the `reference`
literally, which is what makes one value serve `[<number>]` and `[KEY-<number>]` alike. **A tracker
whose identifier varies in more than its digits cannot be stated here and is reported rather than
approximated**: a form that nearly matches is a gate refusing titles that are correct.

**Which events the gate listens for is procedure too**, and not a list a project writes: a title
changes under `edited`, the commit a run answers about changes under `synchronize`, and `opened`,
`reopened` and `ready_for_review` are the three ways a pull request becomes one the host has no
run for. **Without `edited` a title fixed in place never re-runs**, so the refusal stands on a
title that no longer exists.

**The gate mirrors no local command, and its `checks` entry states no `mirrors`.** The title is the
host's own field and a tree does not carry one. So
[§ 18](21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)'s guard never refuses a local run on
this gate's account — an entry mirroring nothing matches no command, by that section's reading.

### The facet against the host's own definitions

Procedure rather than configuration: this facet is a hand-written description of files that live
in the same repository, and every consumer reads the description. **So where the host keeps its
workflow definitions in files a reader can open, the facet is held to them mechanically, and no
consumer trusts a statement that can be proved stale.** A renamed workflow, an edited filter or a
changed trigger invalidates an entry without touching it: the guard that refuses a local run on the
strength of a host run then ships unchecked code, and the role that waits for a run waits for one
that will never exist.

**Six dimensions**, and the first four are compared **in both directions** — a renamed workflow
is at once an entry naming a run the host does not make and a run no entry names, so a comparison
run one way reports half of it.

| Dimension | What the facet states | What the host's own definition states | Directions |
|---|---|---|---|
| name | `workflow`, the only key anything is read by | the definition's own name, read from the file and never from a job | both |
| triggers | one pattern per `(event, types, ref)` | the event block: its events, each one's types, each one's refs | both |
| paths | `paths`, in either of [its two senses](#the-two-senses-a-path-filter-states-and-why-they-are-one-key) and omitted where the run covers every change | the filter on that event block, in whichever sense the block's own key states | both |
| change filter | what the checks watch, where [the selection holds](#what-a-check-watches-and-the-change-that-starts-only-some-of-them) | the filter under `pull_request`, and that no other event has one | both |
| jobs | each member's `job`, where the entry states that form | the ids of the `jobs:` block, read inside it and never from the document | one |
| runner | `host.runner`, where the project states it at all | each job's own runner label and budget, and the workflow's supersession group | one |

**The runner dimension is the one that is not an entry's**: the first five are read per entry
while this one is read per project, `host.runner` stating one answer for every job the host runs,
so a definition is compared against it whether or not an entry names that workflow. It is the one
dimension a project may have nothing on either side of — the block omitted and the default
answering — and a comparison then has no subject here rather than a green one, by
[the subsection that states it](#where-the-hosts-jobs-run).

**The jobs dimension is compared one way**, by
[the form's own rule](#a-workflow-whose-jobs-mirror-more-than-one-command): a job mirroring no
local command is left out of a `jobs` list, so a job the file defines and no member names is the
ordinary case and not drift; two members may name one job for the same reason. What a comparison
can say is the other direction — a member naming a job its workflow does not define, which is a run
[the four preconditions](#reading-a-runs-answer-and-what-a-failure-is) could never be read on.

**The runner dimension is compared one way because the other direction needs a fact this surface
refuses to carry.** A job whose label is not the stated one is drift. A project that states no
`host.runner` has declared the host kind's own default, which
[the subsection above](#where-the-hosts-jobs-run) keeps off this surface — so there is nothing to
hold a file to. The budget and the supersession group go the same way: each is compared where the
block states it and is no subject where it does not.

**The derivation runs from the definition into this facet's vocabulary, never the other way.** A
host's own keys are the host's, and what a comparison may do with one is read it: several refs on
one event are several triggers of that event sharing its types. The order of neither side carries
anything — the types are a set, and a workflow's events are a block that reads as one — so a
reordering is not drift.

**Three answers, and only one of them is green.** The two statements agree; they disagree, which
is drift; or a dimension could not be established, which is reported as itself and is never read
as agreement. **Which of the two sides is wrong is not a comparison's to say, and neither side is
ever written** — a check that repaired a facet would have to be believed about a repository's
continuous integration, and one that repaired a workflow file would be editing what the host
executes.

**What leaves a dimension unestablished:**

- **A host kind whose definitions are not files a reader can open.** The comparison is
  undeterminable whole, and consumers proceed on the facet as stated; this is a property of the
  host kind and not of every project.
- **A definition whose own name cannot be read suspends the name comparison rather than failing
  it.** While one file's name is unestablished that file could be the one an entry names. The name
  is never derived from the file's path — a host that names an unnamed workflow by its path states
  that rule itself.
- **A key the event block carries that no trigger pattern has a form for** — a set of refs
  *excluded* rather than named, for one. The dimension is undeterminable rather than compared on the
  part the facet can state: reporting drift against such a workflow is red forever with no edit that
  clears it.
- **An event block stating both of the host's path keys**, each sense of one filter written
  beside the other. [The subsection above](#the-two-senses-a-path-filter-states-and-why-they-are-one-key)
  makes an entry's filter one sense or the other, so such a file states something no entry has a
  form for. Each sense alone *is* compared, against the key it is written under; only the pair in
  one block leaves the dimension unestablished.
- **An entry stating no `triggers` leaves that dimension unstated**: an omitted `paths` has a
  meaning — the run covers every change — and an omitted `triggers` has none, so there is nothing
  for a comparison to hold the file to.
- **A job whose runner, budget or supersession group the file states as something other than a
  plain value** — a label chosen by a matrix, a budget written as an expression the host evaluates
  at run time, a group built out of one: each is a fact about the run rather than about the file.
  The job is reported by name, since the remedy is per job. A group built out of an expression is
  unestablished only against a named group: against `per: pull_request`, whose group is itself
  one, the file's group agrees or drifts as text, the spacing inside an expression aside.
- **A workflow filtering its events differently from one another**, since an entry states one
  `paths` for the whole event block. A manual run's event — `workflow_dispatch` on `github`,
  named by the host kind's own facts — is not a second filter: the host starts it on no change and
  it carries no path filter at all, so written bare beside a filtered event it leaves the
  comparison to that event's filter. A workflow whose checks state what they watch has its filters
  compared as the change filter. In any other workflow a bare event of another kind beside a
  filtered one leaves the dimension unestablished.
- **A supersession group the file states on a job rather than on the workflow.** The host carries
  the key at both levels and this facet states one group for the whole workflow. Read at the
  workflow alone such a file comes back as stating *no* group, which reports a correct project
  wrong and is red forever.

**`checks: []` is *no subject* only where the host in fact defines nothing.** Both sides empty is
the legitimate absence this section opens with, and a comparison says so rather than reporting
green on it. An empty facet with definitions behind it is this facet at its most drifted: every run
the host makes is then a run no consumer knows about.

**A definition that mirrors no local command still takes an entry.** This facet is the single
statement of which runs exist, so the entry stating neither `mirrors` nor `jobs` is how a run with
no local counterpart is stated — and leaving it out is drift of the kind the second direction above
exists to find.
