## 56. The runs a release takes at the head it releases

Every run § The loop launches is taken at one change's head, before that change merges. A release
combines several merges, so its head is one no run was taken at, and a release resting on runs
taken at other heads is resting on runs of code it does not hold. ⛔ **So no release is cut until the
project's full test suite has passed on exactly the commit being released**, or the project states
in writing that it has no tests.

### What a project states

```yaml
test_tiers:
  at_release:                # exactly one of the first two; stating neither refuses every release
    full_suite:              # every suite the project has, each entry exactly one of the four
      - workflow: "<a host.checks workflow that runs a suite>"
      - check: "<a check that is a step of a shared job, by its name>"
      - command: "<a checks_local command that runs a suite>"
      - tier: "<a § 31 tier, for every suite classified under it>"
    no_tests: "<why this project has no tests>"
    smoke: "<optional; the § 31 tier run before the rest>"
    item_tests: true         # optional; name the item a failing test belongs to (§ 55)
```

⛔ **A project that cuts releases (§ 34) and states neither key loads, and every role but a release
goes on.** The release is refused, naming `test_tiers.at_release` and both ways to answer it. No
setting turns that off, and setup writes no configuration that cuts releases and states neither. A
project stating `release.carrier: none` and none of these keys owes nothing.

The list is every suite the project has, wherever it runs, and `full_suite` and `no_tests` may both
be stated beside `test_tiers.carrier: none`, which a project writes where no suite of its own needs
anything. ⛔ Refused at the load:

- both keys, an empty list, a blank reason, or an entry that is not exactly one of the four;
- a workflow, check, command or tier the configuration states nowhere, the person-judged tier, and a
  suite listed twice;
- a `workflow` entry naming a workflow whose job several checks share: its green says nothing of a
  check that was skipped, so each is listed by its own `check`;
- a list leaving out a machine-run § 31 suite, and `no_tests` beside one;
- `no_tests` beside `item_tests: true`, and `smoke` or `item_tests` beside
  `test_tiers.carrier: none`.

⚠️ A suite no § 31 entry states cannot be missed mechanically: `host.checks` holds gates beside
suites, and nothing tells the two apart. Setup names the entries it left out of the list it
proposes, so the person sees them.

A project of several code roots (§ 1) states one list, and a release is of one root. It runs the
suites of its own root, and `says` names the others as not run there. Each root's own release runs
its own.

`smoke` and `item_tests` keep one use each, and neither stands for the full suite. The suites of the
smoke tier run first, so a broken build stops before a long or a paid suite starts. ⚠️ A smoke suite
that costs money waits with the paid ones instead. The named tests say which carried item a failure
belongs to. ⛔ `smoke` names tiers a release runs first; the scenarios a medium change runs are
another list, a suite's own `smoke_scenarios` ([§
31](34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break)).
Neither is the smoke test run on a deployed target, `verify.smoke`
([§ 63](70-s63-the-check-and-fix-of-a-deploy.md#the-smoke-test-on-a-deployed-target)).

### The runs, and the launch they go through

Before anything is written, the release takes its runs at the head of the tree being released. ⛔
A tree carrying changes beyond its head is refused, since a run there is not of that head.

| The suite | Where it runs | What is read |
|---|---|---|
| a local command | here, in its command root, after its `invalidate` | its exit status and the count it printed (§ 16) |
| a host workflow | on the host | the newest run of it at exactly this commit that no pull request started, waited for while it goes, green by [§ 2](05-s2-code-host.md#2-code-host), and the count in its log |
| a check that is a [step of a shared job](05-s2-code-host.md#several-checks-in-one-job-each-a-named-step) | on the host | the same run as the row above, read once for all its checks: this check's own reading, and the count in the log lines of its own step. One that did not run is not run, and refuses the release by its name. Lines the log gives to no step leave the count unread, and `executed 0` among them leaves the result not established |
| an `end_to_end` suite | here, against a copy of this commit; on the host where `test_tiers.remote_end_to_end` is true and it states a workflow ([§ 31](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)) | the same as its kind above, a count and no skip required, and the target serving exactly this commit |

- **The needs of a suite run here are established first**, by
  [§ 31 → How a need is established](34-s31-test-tiers--what-each-one-needs-before.md#how-a-need-is-established-before-a-suite-is-launched).
  `money` with no `establish` entry is met by the person's go. A host run establishes its own needs,
  and `deploy` alone is read for it here. Whichever side a suite runs on, a target it is run against
  is never a live or a refused one and serves exactly this commit.
- **A workflow with no run at the commit** is waited for where a push starts it. One a person
  starts by hand is started on the person's go, which names the workflow and the branch (§ 29). One
  neither starts, its stated `paths` read against this commit, is not run, and the refusal names the
  trigger to add.
- **The order is the free smoke suites, then every other suite that costs nothing, then the paid
  ones.**
  A failure in one group leaves the next unstarted.
- ⛔ **A paid suite waits for one answer.** A suite is paid where it needs `money`, is opt-in, or
  runs a command § 19 says spends. Once every other suite has passed and every paid suite owed can
  start, one question names each of them and its cost, and nothing paid starts without a yes to
  exactly that set. Where one cannot start, the release is refused and nobody is asked. A paid
  workflow started by hand needs the go above too, given beside the yes. A no is kept as the reason
  and refuses the release. Where the project states `spend_guard.approval: denied` no question is
  put: a person starts a host workflow themselves at this commit, and a suite that runs only here
  has no way on until a workflow is listed for it or that key changes.
- **A finished local result is not taken twice.** One at the same commit, tree and configuration is
  read again whether it passed or failed. One that could not run, was declined or never finished is
  no result and is taken again. A host run is read afresh every time.
- **Each carried item's named tests run** where `item_tests` is true, through
  [§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them)'s own run,
  the end-to-end ones answered by the whole suite's result. Which items a release carries is the
  batch
  [§ 34](37-s34-the-files-that-carry-a-version-and-what.md#what-a-release-publishes-and-what-this-section-does-not-carry) reads. An item keeping no
  ledger, or naming no test, contributes no run and refuses nothing.

Each result is kept with its command or run, the count, the tail of its output and the commit it is
of. The record is kept per version in § 11's record store under `releases/`, bound to § 44's
binding, and is what a later reader of the release's evidence reads.

### What refuses the release

⛔ **Any suite that did not pass at this commit refuses the release before anything is bumped,
tagged or marked released.** Each refusal names the suite, what was read, and what to do about it:

| The result | What it means |
|---|---|
| `failed` | it exited other than zero, the host's run is not green, or a skip does not say what it wanted (§ 48) |
| `not_run` | it was refused, short of a need, declined, waiting for an answer, or left unstarted by an earlier failure |
| `executed_nothing` | its readable count is zero, or one job of its host run printed `executed 0` |
| `not_established` | the result could not be read, a local run printed no count, or the tree moved while it ran |

A green host run whose log prints no readable count passes and is kept as uncounted, except for an
end-to-end suite.

⛔ **Results of another commit, tree or configuration refuse it too**, whichever suite they are of,
and so does a version with no record. A record whose verdict disagrees with its own runs is
unreadable, which is a stop. The one move admitted is the release's own: a head the runs' head is an
ancestor of, whose commits since touch only the files `release.files` lists, is that head with its
version written, and the runs stand for it. That is how the deploying role reads them at the commit
a target serves.

One gate is read in three places. The cutting role's plan and its write read it before any file is
written, so a refused version writes nothing. That role reads it again at the commit the tag belongs
on, before it publishes or tags, since another change can land between the runs and the version. ⛔
Where `item_tests` is true the plan is handed the batch it cuts, and a record whose items are not
that batch is refused. The deploying role reads it at the commit the target serves before it marks a
grouping released.

**What a reader of the release is told comes from the carrier.** `says` names the commit and every
suite that passed there, with any of another code root that did not run, or states `This project has
no tests:` and the reason. On a refusal it says that the suite did not pass, or that it passed and a
test a carried item names did not. The changelog entry and the reply carry it as printed, and
nothing else about the suite.

### What the release runs carrier holds

`plugins/mjolnir/scripts/release_runs.py` is the one carrier:

| Operation | What it does | Exits |
|---|---|---|
| `run` | takes every run at the head and keeps the record | 0 every suite passed, 1 refused, 5 the person is asked, the question printed |
| `read` | reports whether the kept record holds at the head now, or at the commit `--at` names | 0 it holds, 1 not |
| `path` | names where the record is kept | — |

`run` and `read` exit 0 where the project states `no_tests`, running nothing, and 3 where it cuts
no release and states no `at_release`. Every operation exits 2 where something could not be read. A
yes to the paid question is `--spends`, once for each suite it named, a go for a workflow started by
hand is `--go`, and a no to either is `--refused`. A version is kept under a file name derived from
it, so any value a grouping carries can be one. Which tests an item names, and whether they exercise
it, are § 55's.
