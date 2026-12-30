## 18. The guard on a command the host has already run

```yaml
already_run:                 # the guard on a local run the host's own runs have already made
  never_guard: ["<a command this guard never refuses, whatever the host has run>"]  # required
  escape: "<the environment variable that stands one refusal down>"  # absent where there is none
  operational_when: "<a command printing `operational` where the host can run these jobs>"
  unguarded_when_set: ["<a variable a call sets, which takes it out of this guard>"]  # absent where none
```

**The act is a local run of a command [§ 2](05-s2-code-host.md#2-code-host)'s facet says the host mirrors**, and the
refusal is the inverse of the one [§ 7](10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads) states: that
guard refuses an act nobody answered for, and this one refuses an act somebody has already paid for,
or will pay for once the code is pushed. The record it reads is the host's own runs and the facet's
statement of which of them reach a change — a record in § 7's sense, written by another leg and
never by the act in hand. Forgetting it is paid twice: the minutes of the run and the place a [§
10](13-s10-branch-model.md#exclusive-resources) lease holds while a parallel session waits for it.

**Whether a check runs here before the push is a setting**, `host.run_checks_locally`, on where
nothing is stated, and [the order it asks for](#the-checks-a-push-starts-run-here-before-it) is stated
below. The two paragraphs on *the host's to run* and that row of the table hold where it is off, and
for a check that pass leaves out. The rest of this section holds either way.

⛔ **With the setting off, a mirrored check is answered by the host's run on the pushed commit, and a
local run of it is reserved for nothing a push answers**: a command no workflow mirrors, which is
[§ 17](20-s17-the-local-verdict-and-the-conditions.md#a-local-check-the-host-already-runs-is-a-misconfiguration)'s complement, or a planted-defect
probe, which the escape below admits by name. **One exception, for the tests a change needs green
before it exists for the host to run**: the commands
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)
names for the session's own machine, which are let through with the setting on as well. An edit, a
fix or an unpushed commit is committed, pushed and read through the runs port's `settle`. Measured
on one session before this was a rule: it ran its suites, the strict typing gate and every mirror —
68 commands in one sweep — locally before each push, then waited for the host to run the same
commands on the same code.

**Which direction it fails in is already decided.** A local run is a call that can be run again, so
§ 7's [table](10-s7-carrier.md#which-direction-a-guard-fails-in) puts every unestablished fact on the *proceeds*
side: a host that could not be read, a client that did not answer, a change whose base or paths
could not be read. ⛔ A change not pushed, not opened or not run yet is none of those: it is a
fact, read on the change below, and not an absence of one. The
asymmetry against the merge guard is deliberate: a needless local run costs minutes, and a merge is
not undone.

**What it reads.** **No consumer carries a workflow name, a trigger pattern or a path filter, this
one included**: which run mirrors the command in hand is § 2's facet, read by the [workflow name and
never a job name](05-s2-code-host.md#2-code-host), and whether that run reaches a given change is
the [four answers](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is) — of which only
**reached** is a run to read. Two unrelated workflows can name their job identically, and a guard
keyed on the job would refuse a build on the strength of a check that only validates a title.

**Three of § 2's four preconditions are read here and the fourth is not.** A run exists
for this commit, it is **in flight or executed a step**, and it is visibly operational: those three
are what make the local run a duplicate. How it concluded is not among them — a red run has spent
the time and answered, and the code it answered about is still the code in the tree. What answers a
red is an edit. With the setting off it is pushed, and a local run of it is the duplicate the next
paragraph refuses; with it on, it is run here before the push.

**The second of those is two states, not one.** § 2's *executed steps* is a test for a run that is
**over**; a run the host is still working on has executed nothing yet and is the duplicate this
guard exists for, the time being spent as the call is made. A run that concluded without reaching a
step is no answer — cancelled in the queue, skipped, or concluding neutral having started nothing —
and that is read on the workflow's own jobs, not inferred from a conclusion word, which keeps this
rule out of the host's cancellation vocabulary. A run cancelled in the queue is routine where an
account's runners take one job at a time, and refusing on one refuses the only check there was. A
run cancelled after it had started, in which nothing had failed, is no answer either, by
[§ 2](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is), and the command proceeds. It
proceeds too on a run its own time limit ended, which the host gives the same word: this guard asks
the host for the jobs alone, and a local run too many is the cheaper mistake.

**A command that is [a step of a shared job](05-s2-code-host.md#several-checks-in-one-job-each-a-named-step)
is answered by that step**, found by its name in the run's own jobs, and the refusal names the check
and its result, not the job's: another check's failure turns the job red and says nothing about this
one. A step that was skipped, cancelled or is not there answered nothing, so the command proceeds. A
listing that came back full without the workflow in it is *unestablished* and never *no run*.

**With the setting off, and no run for the code in hand, whether one will exist is read on the
change.** A tree
carrying edits, a commit not pushed, a change not opened and a pushed commit whose run the host has
not created are each one step short of the run that answers for the command — the state a session
is in while it iterates, and the one a guard reading only the runs lets every call through in. The
change is what a push of the tree's branch produces: a `push` to that branch, and — where the
branch is not its own base — a `pull_request` against the base, the one
[§ 10](13-s10-branch-model.md#where-a-tree-is-created-and-how-the-session-comes-to-be-in-it)'s claim recorded or the
remote's default. Its paths are every path the tree differs from that base by, committed or not.
A mirroring workflow whose triggers and path filters reach either event, read by
[§ 2's four answers](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is), answers for the command once the
code is pushed, so the call is refused. One that reaches neither is a run the host never makes, and
the call proceeds. Which type the next `pull_request` carries — `opened` for a change's first head,
`synchronize` after it — is not read, so a type clause naming one of the two and not the other is
*unestablished* rather than reached. The host is not asked, not even whether the change is
conflicted: which workflows reach a change is the facet's, the change is the tree's until it is
pushed, and a merge state the host has not computed yet is the ordinary state just after a push.

A command two entries mirror is answered on whichever of them the host ran: § 2's own ranking —
`reached` outranking the rest wherever more than one entry could answer — applied here and not
re-derived, because an arm reading one record reports *nothing has run* while naming a workflow that
is not the one the run belongs to.

**A host client's exit status is not the answer.** The measured client exits non-zero while runs
are *pending* and also when one has *failed*, so reading it makes the guard a no-op while the host
runs and a blocker once it has finished. A pending run does not read as green and a failed one does
not read as absent: both are a run that exists for this commit, which is the question asked here.

**The five answers.**

| Answer | What it is | What it does |
|---|---|---|
| **already run** | a run mirroring this command exists for this commit, executed steps and is operational; or, with the setting on, the check is already green here on exactly this content | refuses, naming the check, the run and what unblocks it, or the result kept here |
| **the host's to run** | with the setting off, no run of it exists for the code in hand yet, and a workflow mirroring it reaches the change the tree is pushed as | refuses, naming the workflow and the remedy: commit, push, and read the run through `settle` |
| **nothing has run** | no run of it answers about this code, and none will — a trigger that does not fire on the change, a path filter that legitimately excludes it, a run that started no step, or a job the run never executed | proceeds: the local verdict is the only one there is |
| **nothing can run** | the change is conflicted, so the host produces no run for it at all | proceeds, **and says so rather than reporting the answer above**: the remedy is to resolve the conflict, and a reader told *no checks, go ahead* is sent to run a suite whose result cannot land |
| **unestablished** | the host could not be read, its client did not answer, the commit in the tree or the change it is pushed as could not be read, or a stated probe could not say whether the host can run these jobs | proceeds, naming which half was unestablished ([§ 11](14-s11-session-context.md#a-report-names-what-it-could-not-establish)) |

*Nothing has run* and *nothing can run* are the same shape from the host and have opposite
remedies, which is why the second exists as its own value — § 2 already records that *no checks
reported* is almost always the conflicted case and reads as *nothing to wait for* to anyone who has
not been told. A command no run exists for yet is read on the change before the host is asked
whether the change is conflicted, so a conflicted change a mirroring workflow reaches is refused as
*the host's to run* rather than answered *nothing can run*: the refusal names the conflict, which
`settle` reports, and resolving it is what produces the run.

### The checks a push starts, run here before it

**Commit, run the checks the push would start on that commit, fix and commit until none fails,
push, then wait for the host's runs.** A check that fails on the host is one more message to a
person who could do nothing about it, and most of what fails there would have failed here first.
The host's runs are still waited for and still decide the merge: a local pass admits none, and
[§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened)'s
reading of it can only withhold the ask or the automatic merge. The pass is
started in the background:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_checks.py" run --skills-root <the skills root>
```

**Which pushes.** Every push that carries a change to a branch: the first one, a review's fix, a
merge of the base, a fix for a run that failed on the host, and the saving and releasing roles'
own. A push that differs from the base by nothing, as a claim's publication does, starts no check
and runs none. What a push carries is read from the commit it names and never from the tree.

**Which checks.** The ones [§ 2](05-s2-code-host.md#2-code-host)'s facet says that push starts, on the branch or on its pull
request, and no second list. One whose triggers or path filter leave the change out is not run and
not named as missing. A command two workflows mirror is run once. ⛔ Where [§ 2's
`selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)
holds, the change's radius decides which of them run, and each one left out is named with the radius
and the reason. It is a state of its own and no pass. `--check` runs one all the same.

**A check that cannot run here is named as not run, with its reason, and never shown as passed.**
The host's run answers it, so it does not hold the push. The reasons are these and no others:

| Reason | Where it is read |
|---|---|
| the project says why it is not run here | `not_locally`, beside the command |
| it is an end-to-end or acceptance tier, or one started only when asked | [§ 31](34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) |
| it spends money | [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without) |
| no local command is stated for it, or whether the push starts it is not known | § 2 |
| a tool or a language version it needs is not on this machine, or what it runs with could not be prepared | the pass itself, which says what is missing. A tool the command sets up for itself is not missing: that check runs, and what it exits with is its answer |
| where it runs is not on this machine, or could not be told: a command root behind a form, one that did not resolve, a directory that is not here | [§ 1](04-s1-roots.md#1-roots) |
| the machine could not start it | the pass itself, with the error |
| the machine fails it and the change does not | `excuse`, below |

**What each result is worth.** A result is kept for one commit, one state of the tree and one
configuration, and answers for nothing else: an edit after a green pass makes it out of date. A push
is answered only by results taken at its own commit with nothing uncommitted, or by [one that
stands from an earlier commit](#a-passed-result-that-stands-at-a-later-commit).

| The result | What it does to the push |
|---|---|
| passed | lets it go |
| failed | holds it, naming the check and what it printed |
| started and not finished, by a stop, a kill or the time bound | holds it: it is not a pass |
| waiting for a place on [an exclusive resource](13-s10-branch-model.md#exclusive-resources) | holds it, and is not reported as a failure |
| not run here, with its reason | lets it go |
| passed at an earlier commit, and nothing it read has changed | lets it go |
| left out of this change | lets it go |

The radius is read once for a commit and kept with its results, so the guard on the push reads the
same choice. With no reading kept for the commit, every check is owed.

A passed result keeps the count its output printed in
[§ 16](19-s16-what-a-run-executed-and-the-count-that.md#16-what-a-run-executed-and-the-count-that-is-the-only-evidence-it-ran)'s
form, or that it printed none. A push reads no count. [What a change opens
on](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened) does, for a unit suite.

**While fixing, the check that failed is run alone**, with `--check <check>`, on the edited tree
if that is quicker, and the exit status is then that check's alone. A check is named by its own
name, a step of a shared job by the step's, and a shared job's workflow picks every check of it.
**The full pass is then taken
once, over the commit that will be pushed**: it runs only what has no green result there. Where the
tree carries edits that are not part of the push, `--in-a-clean-tree` takes the pass in a temporary
clone of the commit, and not in a second worktree: a check may read the branch it is on, and git
checks one branch out in one worktree only. Where the push updates another branch than the tree is
on, or the tree is on none, `--branch <name>` names the one it updates, since that decides which
checks it starts.

**The pass runs checks side by side, on half the machine's processors.** Each takes its places on a
limited resource as any other command does. A check is started without the variables the harness
sets for a session, since the host has none and a check reading one would answer about this
session. One that failed beside others is run again alone, and that second answer stands; a pass
reached that way is reported as one. A check is stopped at `host.runner.budget_minutes`, or at 30
minutes where none is stated. Whatever a check started in the background is ended with it, as the
host's machine is thrown away.

**`excuse --check <check>` answers a failure the machine causes.** It runs the check at the
commit the change is based on and reads the host's result of that one check there, not of the job
it shares. What it answers holds for
that commit until an edit, and a later pass there does not take the check again.

| At the base commit, here | At the base commit, on the host | What it says |
|---|---|---|
| passes | not read | this change broke it; the failure stands |
| fails | green | the machine causes it: named as not run, with both outputs |
| fails | red | a real defect, fixed in this change |
| fails | not known | nothing is excused, and the read that failed is named |

**A pass ends itself when the branch comes into conflict with its base**, and one on a branch
already in conflict does not begin. It exits 4, keeps no pass and counts as none, by [§ 2 → A branch
in conflict with its base](05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does).

⛔ **Three whole passes in a row on one branch that end with a check failing are a stop**: the
failure is put to the person with the options and what each costs. They are counted apart from [§
2's fix cycles](05-s2-code-host.md#reading-a-runs-answer-and-what-a-failure-is).

`figures` prints what the kept passes cost, apart for each radius and for passes with and without
[§ 2's `selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them):
how many checks ran, were left out and were not run again, and the seconds of the checks added
together. It lists each check first seen red on the base too, where the selection holds. A pass kept
without the selection has no radius of its own, so it is worked out from its commit and today's
files. Records are kept for 30 days.

The pass is started in the background and the role goes on when it ends, by [§ 2 → A check run and a
wait for one are started in the background](05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background).
`report` prints the lines the reply and the change's own plan carry. What refuses a push
whose checks have no answer is
[§ 7's](10-s7-carrier.md#a-push-whose-checks-have-not-passed-here-held-at-the-call).

⚠️ What it does not prevent: a check can pass here and fail on the host, on another operating
system, on a base that moved meanwhile, or because it was one named as not run.

### A passed result that stands at a later commit

**Where [§ 2's `selection`](05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them)
holds, a check that passed is not run again while nothing it read has changed.** The pass records
which files a check opened, and keeps the result with them. At a later commit the result stands
where each of these is the same:

- the command, the folder it runs in, and the platform;
- the Python that ran it, with its packages. A file of a package it opened counts as below; only
  the standard library does not, since the Python's own version stands for it;
- the content of every file it opened, in the repository and outside it, and of every file its own
  lists name;
- the absence of each file of the repository it tried to open and did not find;
- which files the repository tracks. A tracked file added or removed runs every check again, since a
  check can look for a file without opening it.

**What stands is reported as passed at the commit it ran at, and as not run again.** The change's
table shows that commit too. `--check` runs the check whatever stands.

⛔ **These are never reused:** a failed result, and one kept before the check failed, over an edit
not committed too; an end-to-end result; a result a release rests on; and any check that a push to
the branch starts by itself, which is the full run on the base.

⛔ **A run that could not be recorded whole is never reused**, and the record of the pass says why
under `unwatched`. These are such runs:

- the check is not one Python command, or its Python does not carry the recorder;
- it starts a Python without the recorder or without the setting that turns it on;
- it starts a program that is no Python in the repository, or hands it a path there. A few `git`
  commands that name files and read none are excepted, and so are `ps`, `uname`, `sleep`, `true`,
  `false`, `id`, `kill`, `hostname` and `sw_vers`, which read no file they are not handed;
- it reads the repository's own state, such as its branch, a commit, a setting of git or a record
  kept in the clone, unless it wrote that record itself first;
- it reaches another machine.

⛔ **A check that opens a file its own list lacks fails**, though its command passed, and the report
names the file: a change to that file alone would not start the check. Add the file to its `paths`.
A script it runs counts as a file it opens. A module it imports does not, since how far a list
follows imports is the project's choice, and neither does a file under `watched_by_all`. A check
with no list, and a run nothing recorded, are not read this way.

**The recorder is put into the Python that `host.local_environment` prepares**, by that Python:

```bash
<the prepared Python> "<the toolkit>/scripts/_reads.py" --install
```

Without it every check runs at every commit, as without the selection.

⚠️ What it does not see:

- an environment variable a check reads, and the date;
- the size or the time of a file it never opens;
- whether a file the repository does not track is there, inside it or outside, where the check only
  asks and never opens it;
- the state of the machine: its processes, its name, its version, and what a service on it answers,
  such as a database or a container engine;
- what a program outside the repository reads by itself.

The host still runs the checks of the change and decides the merge.

### What may be guarded, and the two ways a refusal stands down

**Only a command that produces a verdict and changes nothing may be refused.** That is [§
17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s
rule at its own `command` key: a command that repairs what it judges is work, not a duplicated
verdict, and refusing it refuses the fix. The surface cannot tell the two apart mechanically — one
command name can be a verdict under one root and a rewrite under another — so `never_guard` is where
a project states the ones this guard leaves alone, and a call of one is not held to [the
background](05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background) as a
mirrored command either. Among them: the fixing variants of a project's
checks, a command that is a fix in one package and a pure check in another, and paid suites the host
never runs at all.

**The match is on the command's position and never on the text of the call.** A call whose *prose*
carries a guarded command — a search for it, a message naming it — runs something else, and a
predicate matching the raw string takes a build slot for a text search. The comparison itself is §
17's, the command as both sides wrote it with only its runs of whitespace normalised, and where in
the call it has to appear is [§
19's](22-s19-a-command-that-spends-and-the.md#the-command-position-and-why-the-whole-call-is-not-one),
read at the outermost position of each segment: a command behind a wrapper is not read as the
mirrored one.

**A compound command is matched as the commands it runs, in order and with nothing between them.**
Cut at its separators it is several segments, and a call running the same ones one after another is
that compound whichever separator joins them. The prefix rule reaches the last of them only: a flag
after the chain's last command is that command's flagged form, and a flag on one before it is a
different chain. A part of a compound is not the compound; a part the run answers for on its own is
[§ 2's `parts`](05-s2-code-host.md#a-command-that-runs-other-commands-and-the-parts-its-run-answers-for), which this
guard reads as the command.

**`unguarded_when_set` takes out a call that sets one of the variables it names.** A run against a
project's own billing or test database is a different run from the host's, and the call says so in
the variable it sets rather than in the command it runs — so the command matches, and the verdict it
would duplicate is not the one the host produced. The entry is a name and never a value
([§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#what-the-shell-inherits-is-a-list-of-names)), and the answer names the variable and not
what it was set to. What counts is what the call itself sets for the mirrored command —
an assignment standing before that command in its own segment, or an `export` of it earlier in the
same call. An assignment before another command reaches only that one, one standing alone sets a
shell variable no command is handed, an assignment after the command is an argument like any other,
and a value the shell already holds from an earlier call is a fact about the shell rather than about
this call. A command behind `env` is not named here because it is behind a runner, which the rule
above already leaves unguarded.

**A command
[§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)
names for the session's own machine is taken out, and nothing beside it.** The match here is exact:
the call's own segment is that command, or one of its stated parts, in its root, with no argument
added. The prefix the refusal reads would let a longer mirrored command in under a shorter admitted
one. A substitution counts as an argument, matched by its own text. ⛔ It is read per command and
never per call, so a second mirrored command joined to it is judged as it would be alone. A refusal
of a suite that section covers names the command it admits.

**`escape` is a variable's name and never a value**
([§ 14](17-s14-what-a-role-holds-and-what-may-cross-the.md#what-the-shell-inherits-is-a-list-of-names)), and what stands the refusal down is the
variable set to one of the reasons this list admits, written as the kind, a colon and why. The call
setting it for the mirrored command counts as `unguarded_when_set` reads one, and the environment
the guard runs in answers only where the call sets nothing: a hook does not run in the call's shell,
so an inline assignment read from the environment alone stood nothing down.

| Value | What it admits |
|---|---|
| `probe: <the defect planted>` | a planted-defect probe — the run is wanted red against a defect no pushed commit carries, so no host run can answer it |

⛔ **Nothing else stands a refusal down**, and what is left off the list is the defect: an escape
honoured whatever it says is set to *the tree changed since the host's run* on every call, and the
guard records overrides instead of preventing duplicates. A tree that changed, a commit not pushed
and a run not created yet are the states the guard refuses in, so none of them is a reason. A run a
person wants is not one either: the guard is on a session's calls, so that run is the person's to
make. A blank value, a kind with nothing after it and a kind not in the list stand nothing down, and
the refusal names the value with the one that would. The escape keeps the guard from being deleted
the first time a probe needs the local run, and a guard somebody deletes holds nothing at all
afterwards. **It stands down one call and is not a configuration key that turns the guard off** —
that key is the one § 7 refuses by name, one guard over.

**`operational_when` is the one condition a project may answer in place of the host.** Where a
project already owns a probe answering *can the host run these jobs*, pointing at it keeps one
implementation of that question. It reaches that condition and no other — whether a run exists,
whether it mirrors this command and whether it saw this code are per-commit facts a project-level
probe does not answer, so those three are read from the host whichever way this key is stated.
**Anything but `operational` proceeds**, the fail-open direction arriving at a command somebody else
wrote: a probe that cannot answer is not a host that can.

**`never_guard: []` is the stated absence and `already_run` is written by every project**, for the
reason [§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)'s empty list is: a
project that has looked at its mirrored commands and found none to exempt and a project that has
never looked read identically otherwise. A project whose `checks` is empty is guarded by nothing, §
2's absence meaning there is no mirrored command to match — a configuration, not a misconfiguration,
and the same reading § 7 gives a project that states no exclusive resource.

### How often an answer that holds the call to nothing is said

**A refusal is given on every call it applies to, and says why each time.** The cadence below
reaches the answers that let the call proceed, and no other: the three proceeding answers of the
table above, and the four ways a call is taken out of the guard — a `never_guard` command, an
`unguarded_when_set` variable, a command § 31 names for the session's machine and a stood-down
`escape`.

**Such an answer is said where it is first given, and again where it changes.** It asks nothing of
anyone: the call proceeds either way, and the sentence reaches the person, who did not make the
call. A session running a check no run reaches, or a `never_guard` form of one, runs it many times
over, and each of those calls has the same answer. Said on every one it is the same line many times
in a row, which is the reason
[§ 19](22-s19-a-command-that-spends-and-the.md#how-often-a-configuration-that-does-not-resolve-is-reported) gives for its own cadence: a
message on every call is one somebody stops reading.

**Two answers are the same where the sentence is the same and so is the commit it was given at.**
The sentence carries the reason and whatever the host reported, so each of these is a different
answer and is said: the tree becoming clean, the commit moving, the host's runs for the commit
changing what the guard reads, and a different reason applying. An answer that comes back after
another one is said again. What is remembered is what was said last, never everything said so far.

**What is remembered is kept per session and per tree**, so two sessions, or two trees of one
checkout, do not silence each other's first answer. Within a tree it is kept per mirrored command,
and per way a call was taken out of the guard: two checks run in turn each keep their own answer,
and neither reads as changed because the other ran between. It is kept in the per-session store
§ 19's cadence uses, under a name of its own.

**An answer is remembered once it is the one the call is answered with, and not before.** Another
guard on the same call may refuse it, and the refusal is then the whole answer. A proceeding answer
dropped that way was never said, so it is still owed to the session's next call.

**Every way of not knowing answers by speaking.** A call naming no session has nothing to key the
answer on and is answered every time, and a store that cannot be read or written is spoken past,
not obeyed: saying it twice is noise, and silence about a guard that held nothing is the one answer
[the proceeding direction](10-s7-carrier.md#which-direction-a-guard-fails-in) does not allow.

An answer says that this is its cadence, so one line seen once is not read as a guard that has
stopped looking.
