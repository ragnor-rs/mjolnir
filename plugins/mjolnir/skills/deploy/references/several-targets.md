# Deploy: several targets in one run, steps 2 to 10

The run is
[`§ 33 → Several targets in one run`](../../../config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#several-targets-in-one-run-and-the-one-advance-they-share)'s,
cited and not restated: each target taken as a run of one takes it, in the order named, and the
batch advanced once, after the last.

## Before anything is asked or run

⛔ **The plan is read first, and anything but exit 0 is a stop before any go**, nothing invoked
and what it printed named as it came back: exit 1 a refusal, exit 2 a configuration that could
not be read or a call the carrier could not parse:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_targets.py" plan \
  --target "<the first name>" --target "<the next name>" \
  --choose "<a choice>=<a value>" --choose "<a target>.<a choice>=<a value>" \
  [--grouping-value "<the grouping's own value>"]
```

Every name goes over in the order the invocation named it, and every choice as the invocation
wrote it. What comes back is, for each target in order, the `--choose` list and the
`--grouping-value` its carriers are handed below — the routing is the plan's, never redone here.

## Each target, in the order named

⛔ **Steps 3 to 7 of the role, for each target, exactly as a run of one takes them**, every
carrier handed that target's `--choose` list and `--grouping-value` from the plan and nothing
else. Its own preflight runs immediately before its own go, and step 5's go shows what
[`the-go.md`](the-go.md) states for a run of several. **Step 8 and step 9 are not run per
target.**

A target that fails, is declined or stops does not end the run: the next target is still taken.

What happened to each target is handed to the verdict as one outcome:

| what happened | the outcome |
|---|---|
| the delivery was read and step 7's `--advance-for` verdict holds nothing, and no tree condition holds the advance | `verified` |
| step 7's `--advance-for` verdict holds, or a tree condition holding the advance is unmet | `held` |
| a check, or the background run, is still running | `running` |
| no log was read, or the run was lost | `unverified` |
| the invocation failed | `failed` |
| the go was declined | `declined` |
| the go went unanswered | `unanswered` |
| it stopped before its go | `stopped` |
| it is reached `by_hand` | `handed_over` |

## The one advance

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deploy_targets.py" verdict \
  --target "<the first name>" --target "<the next name>" \
  --outcome "<a name>=<its outcome>" --outcome "<a name>=<its outcome>"
```

- **It exits 0** ⇒ step 8 runs once, now, by [`advance.md`](advance.md), for each advancing target
  in the order named. An item an `after` step of any target of the run is holding is not moved.
- **It exits 4** ⇒ nothing moves. Every holding target is named with its outcome.
- **It exits 3** ⇒ no target of the run advances anything, and step 8 does not run.
- **It exits 1** ⇒ an outcome this pass handed is refused; named as it came back, and nothing
  moves.
- **It exits 2** ⇒ the configuration could not be read, or the call could not be parsed; named as
  it printed, and nothing moves.

Step 9 then runs for each target that publishes, under
[`release-mark.md`](release-mark.md)'s rules, after the one advance.

## The reply

Step 10's fields, **one block per target in the order named**, each with its outcome; **then the
one advance**: the verdict, every holding target and what held it, the items advanced and every
item not advanced with what held it. A target the run never reached is reported with its
outcome, never left out.
