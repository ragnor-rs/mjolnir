## The tests a session runs on its own machine, and the one reading three carriers share

`plugins/mjolnir/scripts/local_tests.py`, whose suite runs as the `Local tests carrier` workflow,
holding
[schema § 31](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine)'s
local runs. Which command a suite runs is `Config.local_tests`, held by `_config_suite.py
--self-test`: the guard admits by it, the carrier runs it and the adoption check reports it. The
guard's half, both sides of the exception, is held by `_enforce_suite.py --self-test`, with every
combination of `host.run_checks_locally`, `full_suite_locally` and an affected command: nothing asks
for a run the guard refuses. How a command is launched, and what it is not told of the session, is
`local_checks.py`'s for both carriers, and so is what `host.local_environment` prepares for it.

### What this check deliberately does not hold

- **Whether a project's command finds the tests a change affects.** The selection is the command's
  own; what is held is what it is told and what it reported.
- **Whether a command root reached through a form passes the variables on.** The carrier runs no
  such root and reports it as not established.
- **That a role ran it.** The record says what was run at a commit. What refuses a change opened
  without one is `proof.py`, by
  [schema § 7](../../plugins/mjolnir/config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened).
