## 55. An item's criteria tied to the tests that exercise them

§ 15 judges coverage per change and per file, and § 48 reads a criterion locally. Neither says
which end-to-end scenario exercises which criterion of an item, so a change can merge with every
unit test green and no scenario exercising what the item asked for. This section ties each
criterion to the tests that exercise it and runs exactly those for the change. ⛔ **The rule is
§ 15's, carried to the criterion: an uncovered criterion is allowed; an uncovered criterion nobody
wrote down is not.**

The criteria are the item's ledger's
([§ 44](47-s44-the-criteria-ledger-and-the-evidence.md#44-the-criteria-ledger-and-the-evidence-each-criterion-is-read-from)), by id. An item
keeping no ledger has no criteria here, and a project whose `contract.scope` is `none` behaves as
it did before this section.

### What a suite states to run the tests an item names

```yaml
test_tiers:
  tiers:
    - tier: end_to_end
      named:                     # optional; § 31's entry, absent where no item may name its tests
        cases: "<the glob, from the repository's top, a file this suite's cases live in matches>"
        command: "<runs exactly the node ids appended to it, and prints § 16's report>"
```

A suite stating `named` is one whose tests an item may name. ⛔ Both keys are required, neither
may be blank, and no other key is read. `named` is refused on the person-judged tier, which
nothing launches. The glob's `*` crosses a directory separator, as § 15's `cases` does. The command
is handed each node id as one shell-quoted word after it, sorted, and prints § 16's `executed`
line, so a runner printing something else states a command ending in whatever turns its output
into that form.

### What a criterion names, and what refuses it

A criterion is tied to **node ids** in § 15's form: `path` for a whole case and `path::name` for one
scenario of it, the path read from the repository's top. It may carry a written **reason** too,
which says why no scenario covers it. A tie replaces whatever the criterion was tied to before.

A named test is held by the suites only where all of these hold:

- the path is one the repository tracks, and exactly one suite's `named.cases` matches it;
- a `path::name` names a scenario the case's source states, read as § 15 reads one: from the
  source, never from the runner's collection. A case whose scenarios are out of that reading's
  sight can be named whole and nothing else;
- in an `end_to_end` suite, where § 15's register is carried, a row of the register names the
  scenario or its case whole.

⛔ **A test the suites do not hold is refused**, when it is tied and at every reading after. A tie is
not trusted from when it was made: a case deleted or a row dropped since leaves a tie naming a test
nothing runs. A criterion reworded in the ledger since it was tied is refused too, so it is tied
again. A tie naming no test and no reason, and a reason written blank, are refused. So is a tie that
disagrees with [the item's test
plan](50-s47-an-items-research-and-the-read-only.md#the-test-plan-and-the-scenarios-written-before-the-first-edit),
where one is kept: a planned scenario or unit test tied to none, and an end-to-end test nobody
planned.

⛔ **On a change § 15 judges, a criterion naming neither a scenario nor a reason is refused.** A
change is judged where § 15's register is carried, some suite states `named`, and the change touches
a tree its `judged` lists, read from its merge base with the branch it is against. A project whose
suites state no `named` has stated nothing this section reads, so nothing is required of it. A
scenario here is a test an `end_to_end` suite holds, so a criterion naming only tests from other
tiers needs the reason beside them. Where no register is carried, or the change touches no judged
tree, a criterion may name nothing.

### The run of exactly the named tests

Before the merge, the reviewing leg runs exactly the tests the item names, through each suite's
`named.command`, once per suite, at the tree's state. Launching a change's test tiers is that leg's
([§ The loop](03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask)), and this run is an arm
of that launch.

⛔ **A test an `end_to_end` suite holds is not launched by it.** It already ran [before the change
was
opened](34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened),
and its result, with where it was made, is read from that record. One with none at this commit reads
`not run`, or `stale`, until that carrier runs it. A release runs the whole suite instead, and its
result answers for them, by [§
56](59-s56-the-runs-a-release-takes-at-the-head-it.md#56-the-runs-a-release-takes-at-the-head-it-releases).

For the other suites:

- ⛔ No run is taken over ties that do not hold.
- Each suite's needs are established first, by
  [§ 31 → How a need is established](34-s31-test-tiers--what-each-one-needs-before.md#how-a-need-is-established-before-a-suite-is-launched). A
  suite refused on the target asked about, or short of a need, is not run and is reported with
  the reason.
- A suite stating `started: asked`, and a command
  [§ 19](22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without) says spends, are not
  run by the carrier, for the reason § 31's preflights are not: a command the carrier runs is one
  the spend guard never sees, so nothing would ask. ⚠️ So such a suite has no run here, and every
  test it holds reads `not run`.
- Each run is kept with § 44's binding (head, tree and configuration) read before and after it,
  the command, its exit status, the tail of its output, the count it printed and where it was made.
  A run over a tree that changed while it ran is not kept.
- ⛔ **A run passes only where it exited zero, executed one case or more, and every skip says what
  it wanted** — § 48's rule for a reading, and § 16's count is the only evidence a run ran. A run
  that executed nothing reads failing, never passing.

A test reads the latest run that held it: `passing` or `failing` where that run is at the tree's
state now, ⛔ **`stale` where it was taken at another head, tree or configuration, never
passing**, and `not run` where no run held it.

### What the person deciding the merge is shown

§ 48's `Evidence` section shows, per criterion, each test it is tied to with that test's latest
run (its state, executed count and head), or the reason it stands uncovered. A line above the table
says whether every tie holds, and names each refusal where one does not. What the change touches
that could not be read is such a refusal, never nothing required. ⛔ The column and the line are
rendered only where the item ties something or a refusal stands, so a project that states nothing
renders the section exactly as before.

⛔ **The merge ask is withdrawn while a tie does not hold, or while a test's latest run is stale**,
for § 48's reason that the evidence then predates the change's head. A test not run, or failing,
withdraws nothing by this section: it is shown there, and the person reads it. One the change owes
withdraws by [§ 7](10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).

### The record, and what the ties carrier holds

The record is kept beside the item's ledger, in § 11's record store under `ties/` and the same
repository name, and is never committed, for § 44's reason.

`plugins/mjolnir/scripts/ties.py` is the one carrier:

| Operation | What it does |
|---|---|
| `tie` | names what exercises one criterion, refusing a test the suites do not hold |
| `check` | holds every tie to the tree now, and the requirement over a judged change |
| `plan` | prints the command each suite runs |
| `run` | runs those commands and keeps each run. An end-to-end test's result is read from the scenarios' record |
| `read` | reports every criterion's tests and latest runs |

Whether a test exercises the behaviour its criterion names is the tying role's judgement and the
reviewer's after it. The carrier holds that the test exists where a suite runs it, the requirement,
the exact command, the count and the binding.
