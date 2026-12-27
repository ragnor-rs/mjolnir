## The end-to-end scenarios a change runs before it is opened, and the readers of their record

`plugins/mjolnir/scripts/scenarios.py --self-test`, whose cases are in `_scenarios_suite.py`, runs
as the `Scenarios carrier` workflow and holds
[schema § 31](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened)'s
rule. The settings are `Config.end_to_end`, held by `_config_suite.py --self-test`. The record's
shape, its path and what puts a result out of date are `ties.py`'s, so the evidence and the merge
policy read it with no reading of their own. The question over a paid suite is `spend.py`'s, and the
resources a run claims are `enforce.py`'s.

**How many scenarios a change's radius asks for** is
[the same section's](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#how-many-scenarios-run-by-how-much-the-change-can-break). The radius
itself is `radius.py`'s, which `levels.py` and `scenarios.py` both read, and its cases run in
`levels.py --self-test`. The suite changes the rule in a copy five ways, and fails where a change
goes unreported: the medium row without the smoke set, the large row with a scenario left out, an
unread radius taken as small, an uncovered file dropped, and a declined scenario read as passed.

### What this check deliberately does not hold

- **That a role ran it before opening the change.** The exits are the opening role's to follow, and
  what refuses a change opened without a run is
  [the reading of what its tests showed](34-what-a-changes-tests-showed-and-the-four.md#what-a-changes-tests-showed-and-the-four-readers-of-one-answer).
- **That a suite stating `starts_copy` starts its copy from the tree.** The command is run in the
  tree; what it starts is its own.
- **That a smoke set is a good one.** The key's form is held, and that its scenarios are in the
  commit. Which journeys belong in it is the project's.
- **That a live host behaves as the planted one does.** Its answers have the runs port's form.
