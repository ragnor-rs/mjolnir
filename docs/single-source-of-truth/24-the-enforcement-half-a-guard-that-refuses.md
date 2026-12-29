## The enforcement half: a guard that refuses, and a place that comes back

`plugins/mjolnir/scripts/_enforce_suite.py --self-test` runs as the `Enforcement` check, a step of the
`Enforcement checks` workflow, with no credential and no network. It runs the cases of `land.py` and
of the approval given in advance too. The two other commands of the finishing role that the guard
admits have checks beside it: `Open change`, by `_open_change_suite.py --self-test`, and
`Merge offer`, by `_merge_offer_suite.py --self-test`. The rules are
[schema § 7 → What a hook refuses, and the record it reads](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-hook-refuses-and-the-record-it-reads),
[schema § 7 → Which direction a guard fails in](../../plugins/mjolnir/config/schema/10-s7-carrier.md#which-direction-a-guard-fails-in),
[schema § 7 → A lease on an exclusive resource](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
and
[schema § 7 → A branch that has fallen behind its base](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at),
and the table below names the arms that carry them.

**One carrier, not several.** The arms are one mechanism read from two ends: a guard that refuses
an act, and the record or count it refuses on. Spread over several hook scripts and inline guards,
the two ends drift: a capacity lease is taken in one script and its release is registered in
another, or in none.

| arm | what it reads | kind | what it does |
|---|---|---|---|
| `guard` (`PreToolUse`) | whether the project states a configuration at all; then a `Bash` command, the record on the change it would merge and that change's head commit, the session's transcript where that record rests on an approval given in advance, the runs the host made for this commit, and the count a project's probe prints | **computed** for the count and the runs, **forbidding** for the record's verdict and commit | denies the call, or takes a place |
| `release` (`PostToolUse`, `PostToolUseFailure`, `Stop`, `StopFailure`, `SessionEnd`, `SubagentStop`) | the leases this session holds, in this repository's store and in every store several projects share | **computed** | gives each place back, a finished call or subagent its own alone and backgrounded ones excepted; a background launch's process is recorded on its lease |
| `release` again, at two of those (`Stop`, and a `PostToolUse` whose call merged) | the tree the event names, the head the remote reports for the base, and the base's commits against this branch by patch | **computed** | reports `level`, `behind` with its figure, or `unestablished` — and refuses nothing, there being no call in hand at either point |
| `record` | nothing | — | writes the answer a guard reads onto the change |
| `held` | the leases, the probe, and what each project sharing a resource states about it | **computed** | reports what is held and by which project, where two projects differ, and what it could not establish |

Both hook arms answer nothing at all in a project that states no configuration, by
[schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-hook-in-a-project-that-states-no-configuration),
where `release` still gives back in silence a place the session took on a shared resource elsewhere.
A project whose configuration does not *resolve* gets a different answer: there the call proceeds
and the guard reports that it held nothing, the reversible direction of the fail rule beside it.
The suite plants both — an absent file, and a file that is there and is not a block of keys.
An answer taken from no configuration costs next to nothing beyond the interpreter's own start; one
that reads a configuration also pays for parsing the file and the surface. A hook that answers
nothing is not a hook that does not run.

**PyYAML's C parser reads the configuration wherever it is installed.** The Python parser reads
whatever the C one refuses, and everything where the C one is missing, so its answer and its message
are the ones a refusal carries. Which spellings therefore load only where the C parser is, and what
the guards do where such a file is refused, is
[schema § The file itself](../../plugins/mjolnir/config/schema/02-the-file-itself.md#the-file-itself)'s.

**The guard makes every refusal before any place is taken.** A call refused before it runs reaches
no completion event, so a place it took is a place nothing releases: one denied build leaves its
lease behind, and enough of them pin the cap with nothing running. The suite asserts the ordering: a
merge call that also matches a `claimed_by` is refused and leaves no lease behind. The already-run
refusal is an arm here and not a sibling script on the same event, for the same reason, and its
ordering is asserted the same way, on a call that is at once a guarded command and a `claimed_by`
match.

The arm cannot see a command a script runs. It sits on the event that precedes a shell call, so it
matches a mirrored command written *as* that call and nothing else: a script that walks
`host.checks` and runs each `mirrors` through a subprocess passes this guard unread. The one this
toolkit ships is `local_checks.py`, which holds itself to the same record: it repeats no check
already green on exactly this content, and runs nothing where the setting is off ([schema § 18](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it)).

**A check run or a wait made in the foreground is refused by its own arm**, after the already-run
one and before any place is taken. Its rule and its two lists are [schema § 2 → A check run and a
wait for one are started in the background](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-check-run-and-a-wait-for-one-are-started-in-the-background).
The toolkit's own commands are recognised by `_background.py`, from the parsed words of the call,
and the project's by the entries of `host.checks`, less what `already_run.never_guard` names. The
same module's self-test, the check `Background runs`, reads every role's text, every agent's and
every part of the schema, and fails where one shows such a command and does not say beside it that
it goes in the background. It reads only the commands shown in a block of code, so a sentence that
names one is held by the review.

Nor can it order a sibling guard in another script — [the spend
guard](29-the-spend-half-a-call-put-to-somebody-and.md#the-spend-half-a-call-put-to-somebody-and-the-one-price-stated-beforehand),
or [the guard on a live
machine](30-the-live-half-a-session-put-to-somebody.md#the-live-half-a-session-put-to-somebody-and-the-names-that-clear-one):
a place taken here can be left behind by one of those denying the call. The same session's next
claiming call gives it back where the transcript already answers the denied one, the end-of-turn
sweep does otherwise, and the lease's `ttl` bounds what neither reaches, which is why a short
lifetime is the safe direction.

**The already-run arm reads the network.** Its rule is [schema §
18](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)
and the facet it reads is § 2's, through the same reader every consumer loads it with; it carries no
workflow name, no trigger and no path filter of its own. One read lists the commit's runs, one more
reads a run's jobs per entry mirroring the command, and one more asks whether the change is
conflicted where nothing has run — each bounded at five seconds inside the carrier's own timeout.
None is made until the call has matched a mirrored command in command position, a comparison over
the parsed words. The client's exit status is read as the answer nowhere: the client exits non-zero
while runs are pending and also when one has failed.

A command that is a step of a shared job is answered by its own step, by name, and the refusal
gives that check's result where another check turned the job red. The suite plants a check that
passed in a red run, one that failed, one still to run, and, on the side that lets the call go on,
one skipped, one cancelled and one the run has no step for, the first two also while the run is
still going. A name two steps carry, and a listing of a hundred runs without the workflow, are
planted as not established.

An ordinary `Bash` call pays for the interpreter's start and the configuration read, which the arm
does not add to, the facet already being walked by that read. A call that matches a mirrored command
also costs the host round trip, and only the calls this guard exists for pay it.

**A commit in a hand-made worktree is held on two files.** The rule is [schema § 7 → A commit in a
worktree made by
hand](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-commit-in-a-worktree-made-by-hand-with-no-claim-recorded-for-it).
Its plants are real worktrees of a real clone. On the red side: a commit from inside the worktree,
by its path, after a `cd` into it, on a detached HEAD, in the very call that makes the worktree, and
each of the first three again once the branch is pushed, with the edits read before and after. On
the green side: a worktree claimed for an issue, one claimed for none, one claimed with no session
identity, a held branch, the exempt destination, a helper's worktree, an attempt's, another
repository, another branch model, and a record that does not parse or cannot be looked at. A call
that makes a worktree on a held branch, elsewhere, or through the claim is green too. The commands
the refusal prints are run as printed, once under git's defaults and once under settings that change
a diff's form, and the new worktree is read for an edit, an untracked file, a binary file and an
earlier commit. The refusal is planted away on every run, which lets the commit through. The
processor time it adds to a call with no commit in it, or to a commit in a claimed worktree, is too
small to tell apart from the call without it; a commit it refuses costs about twice as much.

**The base-reading arm also reaches the network, and refuses nothing.** Its rule is [schema § 7 → A
branch that has fallen behind its
base](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at),
and it derives nothing of its own: which branch this project integrates into, and what the remote
says that branch's head is, are the claim carrier's derivation, imported — a second one here would
be free to disagree with the one every start and every landing already takes. The arm adds the
comparison, by patch and never by ancestry or by a count of commits, both of which call a branch
whose base was rewritten behind by as many commits as were rewritten, so a finished tree would read
as carrying unpushed commits.

It runs at [schema §
7's](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at)
two points, one of them the end of every turn, and its cost is the largest of any arm in this
carrier. A turn ending in a tree with a remote pays for one remote read. A turn ending in a
directory that is no work tree does not, and neither does a session ending or an ordinary call
finishing in the same tree, neither being one of the two points. The dominant term is somebody
else's network. This tree's own tracking ref would cost nothing, but it reports *level* immediately
after a merge has moved the base, which is the point the second of the two exists for.

The arm cannot see a base that moves between the read and whatever its reader does next, which
nothing bounds from inside a hook; the answer is about the moment it was taken. A branch whose own
change has just landed as a squash reads as behind by that one commit, the squash matching no single
commit of the branch; that is stated at
[schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-reported-at)
and held by a run.

Its plants are real repositories with a bare remote on disk, since what is in question is what git
itself says about a base whose hashes changed. On the red side: a base that gained two commits, a
base whose head this tree does not hold, a remote that does not answer, a remote carrying no branch
of that name, a claim carrier that would not load, a squash of the branch's own work, a base that
gained a merge commit, and each of the arm's three local reads made unable to run. On the green
side: a level branch, a base whose whole history was rewritten with its content unchanged, a code
root with no remote, a directory that is no work tree, and the lease sweep's own message beside an
answer this arm could not establish. The rewritten-base plant computes the two readings the surface
forbids beside the one it ships, so a plant that had stopped being one fails on a figure: both call
that branch behind.

Eleven breaks each redden the assertions written for them: the patch reading reduced to a line
count, the base read from the tracking ref, a head this tree does not hold read as level, an
unreachable remote read as level, a project with no remote reported as unestablished every turn,
the arm widened to every release event, a finished call no longer narrowed to one that merged, the
sweep's answer replacing this one instead of joining it, the tree left out of the words, a read
that cannot run left to escape the arm, and a read that could not run conflated with an object that
is absent. The arm reads the list of the two points, so widening the list reddens the points it
would add. Every read goes through one bound and one failure path, with a non-zero exit still each
caller's to interpret, since `cat-file` exiting non-zero is the object being absent and that is
this arm's *behind* answer. The plants catch an escaping read and report it as the failure, so it
reddens an assertion instead of killing the suite.

**Six exit paths, one of which never fires.** A release can be registered on tool completion, tool
failure, permission denial, stop, session end and subagent stop. On `claude-code`, permission denial
fires no event of any kind — not for a guard's own deny decision, not for a configured deny rule,
not for a person answering *no* at the prompt; another harness, or a later build of this one, can
answer otherwise. The suite asserts that a lease whose call never reached a completion is given back
by the end-of-turn sweep, and the carrier registers nothing for a denial; [schema §
7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it)
states the path's status.

A backgrounded call is the path no event can close. The suite asserts the full sequence: the place
is taken, every one of the release events leaves it alone, and it is gone once its work is read as
ended or its lifetime is up. The process half is run against a process the suite starts; which
process the harness starts for a call is read off its own arguments. Where none carries the command,
because the work has ended already or the harness stopped putting it there, the place waits for all
that began since it was taken, and the suite plants both.

**The arithmetic is a sum.** With a cap of two, a probe reporting one, and one lease too young for
that probe to see, the sum is two and the next call is refused, while the maximum of the two is one
— a reading that would let a third build through. The assertion computes both.

**Room is a second answer and never a second count.** For a resource stating `room` the suite
asserts that `no room` refuses within the cap and that `room` admits nobody over it. Two calls told
of the same room at one moment, one running whole inside the other and two held at a barrier, are
never both admitted, and the room stays kept after the first call has finished. A command that hangs
is a real one, whose own background process is read as gone afterwards. The wait half runs on a
clock of its own: room comes back with no lease ending, the first in line is handed the place, and a
later caller is refused although the cap has places.

It plants both sides. On the red side: a cap reached, a merge with no record, a merge under a
configuration that does not resolve, a record that could not be read,
a change nothing could resolve, a merge naming no repository, a mirrored command run while a run of
it exists for this commit — in command position, after a separator and after a leading assignment —
a run still queued, one still in progress, one whose job is still in progress, one that concluded
red, one cancelled after executing steps, either entry of a command two entries mirror, and an
escape variable set to nothing. On the green side: a project stating `exclusive_resources: []`,
a read of the same change, a local merge of branches, the raw host arm reading the merge path rather
than writing it, a count that could not be established, a second session in the same tree sharing
one place, a project mirroring nothing at all, a call whose prose merely carries a mirrored command,
a dirty tree, a commit with no run, a run of another workflow, a run cancelled in the queue, one
skipped, one concluding neutral having started nothing, one listing no job at all, a job the run
never executed, a job that executed no step, a conflicted change, a `never_guard` command, an escape
set to a reason, and a probe answering anything but the stated word.

A resource several projects share is planted over two real repositories. On the red side: a call and
a wait in the second while the first holds the only place, a later wait and a call that never waited
behind an earlier one, one session running one command in both, the smaller of two stated caps, and
two processes with different `TMPDIR` and `HOME`. On the green side: the same two without
`shared_as`, a lease past its own project's grace, and a process its project recorded and that has
ended. Every exit event is driven from the other project, from a directory stating no configuration
and from one whose configuration does not load. The shared directory is planted as a link, a file,
open to others and of another user, and a damaged record is put in a store of somebody else's.

**Identical commands of one session are run on a resource counted per repository and on a shared
one**, with the harness's identifier on each call and with none: started together, one ending by
each exit event, two alike in all a lease shows of them, beside `room`, through several waits, under
`subject: tree`, put in the background, made by subagents that outlive the turn, and tried again
after a refusal the transcript does or does not show. Seven breaks are then planted on every run and
each reddens the cases written for it: identical calls sharing one place, a finished call matched by
the start of its command, a handed place named by the moment, one taken without its removal deciding
whose it is, a tree's calls told apart, a background launch giving a place back, and every end
sweeping the whole session.

Each green plant naming an exclusion reddens when that exclusion is switched off, on the assertion
written for it: the sum, the backgrounded skip, the expiry, the subject, the record's marker, the
refusal ordering and the unestablished-count arm, and the already-run arm's eleven — the
command-position match reduced to a substring, the workflow-name keying reduced to any run of the
commit, the blank escape read as an escape, the conflict folded into the absence, the job read as
its workflow, a green conclusion made a precondition, the arm ordered after the lease rather than
before it, the run's steps left unread, a run still in flight read as having answered nothing, one
record read where the command is mirrored twice, and an answer name taken off the surface. Ordering
the arm after the lease reddens only the ordering assertion while the refusal itself stays green. An
in-flight run is answered one level up before a job is ever read, so the in-flight break is caught
only by the job-level plant beside it.

On this repository, where one thing is exclusive, the full pass of the local checks, the guard
answers an ordinary `Bash` call slower than the boundary hook beside it. The difference is the
configuration read, which parses the surface, and the three times that entry makes the guard start
git. No cache stands between the guard and the reader: a stamp saying that nothing is held would be
a guard that a stale file can silently disable.
