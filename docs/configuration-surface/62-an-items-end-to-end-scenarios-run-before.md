## An item's end-to-end scenarios, run before its change is opened

**A scenario that first runs in the review runs on a change that is already open**, so a broken
feature reaches a pull request before anyone has exercised it. The rule is [`schema.md § 31 → The
end-to-end scenarios a change runs before it is
opened`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened).

- **`test_tiers.remote_end_to_end` is one setting, `false` where unset.** The scenarios run locally
  and block the pull request where one fails, and may run remotely only where a project turns that
  on.
- **`starts_copy` is a second key, on the suite.** `try_it.target` already names what starts a copy
  from a tree. A suite whose own command starts the system has no such target, and without a key
  saying so it reads the same as a suite nobody can run.
- **A change is held to *equals*.** A target serving a later commit can hold another change's repair
  of what this one broke, so its pass says nothing about this commit alone.
- **What starts a workflow is read before the push.** One that only a pull request starts cannot
  answer before the change is opened, so it is a stop with two ways on, not a wait.
- **How many run follows the change's radius, where a project reads one**, so a change that can
  break everything runs every scenario and a small one keeps the planned, tied and reached ones.
- **`smoke_scenarios` is a key on the suite, and optional.** A release's `smoke` names tiers, which
  cannot name some of one suite's scenarios. A medium change with none stated says so instead of
  running everything, so a project can state the key later without being stopped.
- **An uncovered file widens the run one row.** The register is the only record of what a scenario
  covers, so a file outside it can break any of them. Where the smoke set adds nothing, one row up
  would run nothing more, so every scenario runs.
- **A no to the wider run opens the change and never merges it by itself.** The person can decline a
  cost, and what they declined was not tested, so the merge stays theirs.
- **What is not established** is a run over a project's own end-to-end suite: the carrier's suite
  works in repositories it builds and against a planted host, and this repository has no end-to-end
  suite.
