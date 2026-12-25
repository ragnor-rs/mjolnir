## 56. The runs a release takes at the head it releases

Every run § The loop launches is taken at one change's head, before that change merges. A release
combines several merges, so its head is one no run was taken at, and a release resting on runs
taken at other heads is resting on runs of code it does not hold. This section states the runs a
release takes at the head it releases, and the refusal a run that does not pass is.

### What a project states

```yaml
test_tiers:
  at_release:                # optional; absent, a release runs nothing at its head
    smoke: "<the § 31 tier a release runs whole>"
    item_tests: true         # whether each carried item's named tests (§ 55) run too
```

⛔ The block is refused empty, beside `test_tiers.carrier: none`, or carrying another key, and
`item_tests` is true or false. `smoke` names a tier some § 31 suite is classified under, never the
person-judged one, and no suite of it is opt-in, which the carrier never starts. Every suite of it
states a `command`: the release launches the tier itself, and a
suite whose verdict is a host workflow is one it cannot launch at the head, whose run carries no
§ 16 count, so it would read as not run at every release. A project stating neither key releases
as it did before this section.

### The runs, and the launch they go through

Before anything is written, the release takes its runs at the head of the tree being released. ⛔
A tree carrying changes beyond its head is refused, since a run there is not of that head.

- **The smoke tier is launched whole**, suite by suite, through the reviewing leg's launch: each
  suite's needs are established by
  [§ 31 → How a need is established](34-s31-test-tiers--what-each-one-needs-before.md#how-a-need-is-established-before-a-suite-is-launched), and
  then its own command runs in its own command root.
- **Each carried item's named tests run** where `item_tests` is true, through
  [§ 55](58-s55-an-items-criteria-tied-to-the-tests-that.md#55-an-items-criteria-tied-to-the-tests-that-exercise-them)'s own run. The end-to-end ones are launched
  here, whatever a change recorded for them, and a target establishes `deploy` for them where the
  commit it serves contains the head. Which items a release
  carries is the batch
  [§ 34](37-s34-the-files-that-carry-a-version-and-what.md#what-a-release-publishes-and-what-this-section-does-not-carry) reads. An item keeping no
  ledger, or naming no test, contributes no run and refuses nothing.
- A suite refused on the target asked about, short of a need, opt-in, or whose command § 19 says
  spends is **not run**, for § 55's reason that a command a carrier runs is one the spend guard
  never sees. ⛔ Not run is not passing.

Each run is kept with its command, exit status, the count it printed (§ 16), the tail of its output
and the head it ran at. The record is kept per version in § 11's record store under `releases/`,
bound to § 44's binding, and is what a later reader of the release's evidence reads.

### What refuses the release

⛔ **A run that failed, could not run, or executed nothing refuses the release before anything is
bumped, tagged or marked released.** A run passes only where it exited zero, executed one case or
more, and every skip says what it wanted — § 48's rule. The refusal names each smoke suite by its
command, and each item with each of its tests.

⛔ **Runs taken at another head, tree or configuration refuse it too**, and so does a version with
no runs kept. A record whose verdict disagrees with its own runs is unreadable, which is a stop. The
one move admitted is the release's own: a head the runs' head is an ancestor of, whose commits since
touch only the files `release.files` lists, is that head with its version written, and the runs
stand for it. That is how the deploying role reads them at the commit a target serves.

The gate is read in two places. The cutting role's plan reads it before any file is written, so a
refused version writes nothing. ⛔ Where `item_tests` is true the plan is handed the batch it cuts,
and a record whose items are not that batch is refused: runs taken for fewer items are not runs of
the release. The deploying role reads it at the commit the target serves before
it marks a grouping released.

### What the release runs carrier holds

`plugins/mjolnir/scripts/release_runs.py` is the one carrier:

| Operation | What it does | Exits |
|---|---|---|
| `run` | takes every run at the head and keeps the record | 0 every run passed, 1 refused |
| `read` | reports whether the kept record holds at the head now | 0 it holds, 1 not |
| `path` | names where the record is kept | — |

Every operation exits 2 where something could not be read, and `run` and `read` exit 3 where
the project states no `at_release`. A version is kept under a file name derived from it, so any
value a grouping carries can be one. Which tests an item names, and whether they exercise it, are
§ 55's.
