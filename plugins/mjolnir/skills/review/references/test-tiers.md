# Review: the project's test tiers, step 8

Launching this project's test tiers is this step's, and the tiers are read, not remembered.
[`§ The loop`](../../../config/schema/03-the-loop.md#what-carries-the-item-forward-and-where-it-stops-to-ask) names
this role as what launches one and the deploy role as what launches none, and
[`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) states
what each tier needs before it can run at all. One reading, taken through the reader:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --tier <each tier § 31 states> \
  --against-target <the target this change is verified on, where the project states one>
```

- ⛔ **An `end_to_end` suite is not launched here, whole or in part, except for what is out of
  date.** The item's scenarios ran before the change was opened, and their results are read at the
  head, by
  [`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened):

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scenarios.py" --skills-root <skills-root> read --item <the item> --root <work-root>
  ```

  On 0 and 3 nothing runs. On 1 the same command with `run` in place of `read` runs what has no
  result at this commit, its exits read as [the opening role's
  table](../../finish/references/open-the-change.md#the-items-end-to-end-scenarios-before-the-change-is-opened)
  reads them; a failure is step 5's to fix, in the code. On 6 every scenario is owed and the
  scenarios of a suite cannot be listed: a stop, with the key it names. The lines under `reply` go
  in the report as printed. The record's scenarios, counts and places are the report. The rest of
  this list is about the other tiers.
- **Which other suites this is owed for is read off the verdict source, never off a tier's name.** A
  suite whose verdict is a `workflow` was answered by that workflow's own triggers
  ([`§ 2`](../../../config/schema/05-s2-code-host.md#2-code-host)) and read at the head of this step, so nothing here
  starts it; a suite whose verdict is a `command` is a `checks_local` entry, and whether that
  command runs here was already decided in step 8 — by the mirrored-or-not division and the
  `done:` carve-out, which this reading does not re-decide. What this reading decides is whether the tier
  may run at all, which
  [`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#31-test-tiers--what-each-one-needs-before-it-can-run-at-all) holds
  and § 17 does not — so a suite the division above sends elsewhere is reported with its tier's own
  answer and launched by nobody twice. A project whose whole suite the host runs configures nothing
  here.
- **Every suite so identified whose preconditions hold is launched, and this step runs whole**:
  one that fails does not stop the ones after it. The order is the project's own list order.
- **The preconditions are the suite's own `needs`, and each is established before the suite is
  started — and before § 19's ask.** One reading establishes them, and the refusal below is read
  inside it first:

  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/needs.py" establish --tier <the tier> --head <the change's head> \
    [--against-target <the target this change is verified on>]
  ```

  [`§ 31 → How a need is established`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-a-need-is-established-before-a-suite-is-launched)
  states what establishes each need. A suite the reading reports short of a need is reported
  unestablished, naming the need and what the reading said, and is not launched on the guess
  ([`§ 11`](../../../config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)) — a suite launched
  without what it needs produces a number that measured nothing. An exit of 3 is nothing to
  establish, and never needs met.
- ⛔ **A suite the reading comes back `refused` on is stopped before any case runs**, and reported
  refused with that rule — never run and then discounted, since a suite run first has already spent
  whatever the refusal was protecting.
- ⛔ **A suite reported `started: asked` is never started unasked**, and what performs the asking is
  [`§ 19`](../../../config/schema/22-s19-a-command-that-spends-and-the.md#19-a-command-that-spends-and-the-supervision-it-is-refused-without)'s
  guard rather than a question composed here. A pass without it names the suite and what that leaves
  unmeasured.
- **A suite whose `verdict` comes back `null` is reported as the reading reports it, and this step
  folds it into no green** (§ 31's no-answer arm). The person-judged tier is not that shape: it is
  answered by
  [`§ 13`](../../../config/schema/16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
  own person-answered check, the reader says which of the two a sourceless suite is, and this step
  never decides it from the absence of a source
  ([`§ 31`](../../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#where-a-tiers-verdict-comes-from-and-the-tier-that-has-none)).
- **A case the run deselected is reported as deselected with the criterion it was dropped by** —
  `selects`, off the same reading — and the cases asserting only that the target came up still run
  and still fail. Where the reading reports the criterion `unheld`, say so: nothing compares it
  against the suite in either direction, so a healthy count can be a count over a shrinking set.
- **A pass produced where a stated invalidation was not applied is not reported as proof**, which
  is [`§ 17`](../../../config/schema/20-s17-the-local-verdict-and-the-conditions.md#what-a-pass-does-not-prove-and-the-command-that-defeats-a-stale-one)'s
  form. An exit status cannot show a vacuous pass: a case whose whole subject is new behaviour
  passing against a build that predates it has proved nothing.
- **A project stating the facet absent has nothing here to launch**, and the reading says so as
  **unavailable** rather than as nothing to run — not a project whose suites passed.

⛔ **The report is per suite and names which of three happened: it ran and what it proved, it was
refused and by which rule, or it could not run and what was lacking. A suite that did not run is
never folded into a verdict.**

A tier that could not run at all is not a tier that passed. A missing credential, a service that
never came up, material a run needed and did not have, a case set silently narrowed: each reports
less than it looks like. A skip is reported as a skip and never folded into the count, and a tier
reporting several numbers is reported by all of them, since one of them cannot say whether a fluent
answer is hiding a failed retrieval. Report by name which checks ran, and say plainly when one did
not and why.

A tier with a real per-run cost is run on a stated test over the diff, and a skip taken for cost is
reported with its reason — a quiet omission is indistinguishable from a pass. Asking for it is the
person's call where the cost is theirs, and the ask is recorded with the answer.
