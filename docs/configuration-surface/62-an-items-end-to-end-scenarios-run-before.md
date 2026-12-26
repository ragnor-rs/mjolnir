## An item's end-to-end scenarios, run before its change is opened

**A scenario first ran in the review, on a change that was already open** (#870), so a broken
feature reached a pull request before anyone exercised it. The rule is
[`schema.md § 31 → The end-to-end scenarios a change runs before it is opened`](../../plugins/mjolnir/config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened).

- **`test_tiers.remote_end_to_end` is one setting, `false` where unset.** The person ruled it on
  2026-12-22: the scenarios run locally and block the pull request where one fails, and may run
  remotely only where a project turns that on.
- **`starts_copy` is a second key, on the suite.** `try_it.target` already names what starts a copy
  from a tree. A suite whose own command starts the system has no such target, and without a key
  saying so it reads the same as a suite nobody can run.
- **A change is held to *equals*.** A target serving a later commit can hold another change's repair
  of what this one broke, so its pass says nothing about this commit alone.
- **What starts a workflow is read before the push.** One that only a pull request starts cannot
  answer before the change is opened, so it is a stop with two ways on, not a wait.

**Measured** on the carrier's own suite only, in repositories it builds and against a planted host.
This repository has no end-to-end suite, so no live run was taken.
