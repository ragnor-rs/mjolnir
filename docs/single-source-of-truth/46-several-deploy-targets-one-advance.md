## Several deploy targets, one advance

`plugins/mjolnir/scripts/deploy_targets.py --self-test` holds
[schema § 33 → Several targets in one run](../../plugins/mjolnir/config/schema/36-s33-the-deploy-targets-and-what-reaching-one.md#several-targets-in-one-run-and-the-one-advance-they-share)
and runs in the `Deploy targets carrier` workflow, with no credential and no network. Its
configurations are stated in memory and resolved by the one reader, so every refusal a run of one
makes — an unknown name, a target `not_implemented`, a choice the target does not declare or a value
it does not allow — reaches the plan through `Config.deploy_target` rather than a copy.

**What the suite holds.** The order is the one named. `plan` refuses a run of one, a name given
twice, a bare choice no target of the run declares, a scoped choice naming a target outside the run,
a grouping value no target of the run takes, and a target placing the grouping when the run handed
no value; a bare choice reaches every target declaring it and a scoped one reaches one. `verdict`
releases only where every target is `verified`: target A stating `advances: deployed` verified while
target B stating `advances: none` is still running holds and names B, each other outcome holds, a
target handed none holds as `unread`, a run where no target advances answers 3, and an outcome
outside the vocabulary is refused. The carrier holds the words alone, and the suite holds them to
the first column of the surface's table, so a word added or dropped there reddens here.

No target in this repository states several, so a deploy against a project naming two is the first
exercise of the role's half.
