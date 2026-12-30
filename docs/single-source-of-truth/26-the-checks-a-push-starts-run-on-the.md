## The checks a push starts, run on the session's machine first

`plugins/mjolnir/scripts/local_checks.py --self-test` runs in the `Local checks` workflow, with no
credential and no network. The rule is
[schema § 18 → The checks a push starts, run here before it](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it).

**It states no check of its own.** Which checks a push starts is `host.checks`, read through
`host_checks.py`; which of them spend money, need an exclusive resource or are an end-to-end tier is
read through the readers those rules already have. What it adds is the run, and the record of it.

**A result is keyed on what produced it**: the commit, a digest of what the tree holds uncommitted,
and a digest of the configuration, the same three a criterion's reading is bound to. A record is
written whole and then replaced, under a lock, and says *started* before a command is launched, so
a killed pass is read as unfinished and never as passed.

**A failure is named by its check.** Several checks may share one job, so the pass keeps the check's
own name beside its workflow, and the report, `--check` and `excuse` speak of the check. The suite
plants two failures in one job and reads two names back, and has `excuse` read a check's own step at
the base commit, or its own workflow where the base is from before it shared a job.

**Which checks a change leaves out is one module's answer.** `_selection.py` takes the lists, the
change's paths and its radius, and answers for each check, reading no host. The pass before a push,
the affected-tests command and the change's own table take the answer from it. What the host leaves
out is read from the lists by `host_checks.py`, which the merge readings and the setup of a
shared job ask. `_selection_suite.py --self-test` runs in the `Check selection` check. Over planted
repositories it plants a change of each radius, one with a signal that was not read, a file in no
list, a base with no full run, and the setting off, where every check runs and the reply is as
without it.

**Which files a check read is recorded by the Python that ran it**, so that
[a passed result stands at a later commit](../../plugins/mjolnir/config/schema/21-s18-the-guard-on-a-command-the-host-has.md#a-passed-result-that-stands-at-a-later-commit).
`_reads.py` is loaded as that Python starts, and writes down each file it opens and each program it
starts. `_reuse.py` alone decides from it whether the run was recorded whole, and whether a kept
result stands at a later commit; `local_checks.py` asks it and derives nothing. The same suite runs
planted checks in a Python built for it. A changed script, imported module, document, configuration
file, command or package runs a check again, and a commit that touches none of them does not. A
check that starts a program the recorder cannot follow, one that fails, and one with the setting off
are run each time. One that opens a file its list lacks fails, with the file named.

**Whether a branch still merges into its base is read by one module, `_base_conflict.py`**, by
[schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-branch-in-conflict-with-its-base-and-what-its-session-does).
It holds the four answers and the one message, and its context manager ends the caller by an
exception, which each caller already cleans up after. A caller that starts a process or takes a
place does it under `_undisturbed.py`, which holds the end back until the caller knows what it has
to stop, and again while the caller stops it. The pass, the affected tests, a scenario suite and the
wait in line for the pass are run inside it, and derive nothing. `_base_conflict_suite.py
--self-test` runs in the `Base conflict` check, over planted repositories with a remote on disk. It
holds that a conflict in committed work, in an edit and in a new file is read with the tree, the
index, the objects and the refs left as they were; that a branch only behind, one that landed and
one in the middle of a merge end nothing; that a remote which does not answer is unread and never
clean; and that two sessions share one reading. Each caller's own suite lands a conflicting commit
while a command runs, and reads the exit, the process gone, and nothing kept or counted.

**What is red on the base is read once, by `base_runs.py`**, for the start, the merge ask and
`land.py`, by
[schema § 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-check-red-on-the-base-and-the-merges-it-holds).
The suite plants a red run there: the merge call is never made for a change that lacks the red
commit, it is for the one that contains it and passes the check, and a later green ends the hold.

**One reader, two callers, asserted.** The push guard in `enforce.py` asks this module what the
record says and derives nothing itself, and the suite of that guard asserts that nothing
admitting a merge on the host's answer names the module. `proof.py` reads the record for the opening,
the merge ask and the merge policy, and only to withhold them: a green pass here admits nothing.

The suite's cases are real repositories with a bare remote on disk. A check is shown to be not
started by a marker file it would have written, and checks sharing one place to be apart by the
times they wrote. In this repository the suite also reads the project's own configuration, and
asserts that every command block of the roles that starts the full pass takes a place in the line
kept for it, whatever the block starts it with, and that a single check and a search for the text
take none.

The register and documents checks an install writes are run through the pass too, with no base
stated: green on a sound change, red on one nobody wrote down, and compared with the base the claim
recorded in the tree and in a clean tree alike.

`tools/local_python.py --self-test` runs in the `Local Python` check. It is this repository's
own `host.local_environment`: it reads the interpreter's version out of `.python-version` and the
packages out of the workflows' own install lines, so a version stays stated where the host reads
it, and keeps one built environment per set of them. It asserts, over planted repositories, that
two builders install once, that a half-built environment is built again, and that a changed pin or
a changed `_reads.py`, which it puts into that environment, gives another one.

`tools/check_lists.py --self-test` runs in the `Check lists` check. It is this repository's own
writer and holder of
[what each check watches](../../plugins/mjolnir/config/schema/05-s2-code-host.md#what-a-check-watches-and-the-change-that-starts-only-some-of-them).
A list is made of what the check's script imports, read as `tools/affected_tests.py` reads it, and
of what the check was seen to open, read by `_reads.py`, with the workflow file that runs it. Once a
check states a list it holds that:

- each list has what its script reaches;
- every tracked file is in a list, under `watched_by_all` or under `read_by_none`;
- `watched_by_all` has each file that makes a change large;
- a test the change touched opens nothing outside its list. On the host the check runs those tests
  itself, and before a push `local_checks.py` reads it of every check it runs;
- it states no list itself, so a new file in no list starts it.

While no check states a list it says so and passes. Over a planted repository the suite has a test
edited to open another file and a new file in no list each turn it red and be named, a second
`write` change nothing, and an entry a person added stay.

`tools/affected_tests.py --self-test` runs in the `Affected tests` workflow. It is this
repository's own `affected.command`. The self-tests it chooses from are the ones `host.checks`
mirrors, so it carries no list of them, and which script imports which is read from the source,
imports inside a function included. A script's test files, `_<name>_suite.py` and its parts, count as
its self-test, so an edit to one of them alone selects that one, and each test file that imports it.
It asserts, over planted trees, which self-tests a change reaches, that a planted defect turns the
run red, and that another Python version, or a Python lacking a package the scripts need, stops the
run with nothing reported as failed. Its `--one` runs a single self-test for a QA reading and prints
how many cases it printed, and the suite holds its answers to the reader that judges such a reading:
a green self-test passes, and a red one, or one that printed no case, fails.

### What these checks deliberately do not hold

- **That the affected run finds every break a change makes.** It stops at the first importer with a
  self-test of its own, because followed further nearly every script reaches every other. It reads
  imports, so a script that starts another one, or reads its text, is not found, and a document
  counts as reaching nothing. A module name computed at the call is matched only against the strings
  of the script making it. The pass before the push runs every self-test and finds these, and where
  the change's radius leaves some out, the run after the merge does.
- **That a check's lists are complete.** Only what a run opened is known: not a file it only asks
  about, not one a program that is no Python reads, and not what an importer past the first one with
  a self-test reaches. The run after the merge finds what that lets through.
- **That a check passing here passes on the host.** Another operating system, a base that moved, or
  a tool of another version than the workflow installs, wherever a project's `local_environment`
  does not prepare it, each end in a red the pass could not show.
- **A push the guard cannot read**: one a script makes, `--all`, `--mirror`, or one made outside the
  session.
- **That a pin was installed.** The suite plants the installer; that the real one gives the versions
  the workflows state is read when a pass runs.
